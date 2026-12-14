"""17장 실습: BM25와 kNN으로 따로 검색하고, 두 순위를 RRF로 합친다. 리랭커로 다시 정렬할 수도 있다.

교재 저장소 폴더에서 실행:
    uv run labs/17_rrf_rerank/rrf.py
    uv run labs/17_rrf_rerank/rrf.py --question "세상에서 가장 많은 희생자가 발생된 전쟁은 무엇인가?"
    uv run labs/17_rrf_rerank/rrf.py --bm25-weight 0.2 --knn-weight 0.8
    kNN에 최소 코사인 유사도를 둔다:
        uv run labs/17_rrf_rerank/rrf.py --knn-similarity 0.5
    분류로 검색 대상을 좁힌다:
        uv run labs/17_rrf_rerank/rrf.py --topic "문화·스포츠"
    RRF 상위 10개를 리랭커로 다시 정렬한다:
        uv run labs/17_rrf_rerank/rrf.py --rerank
    질문 벡터를 미리 계산한 파일에서 찾기 (평가 질문 50개만):
        uv run labs/17_rrf_rerank/rrf.py --precomputed
"""

import argparse
import math
import os
import sys
from pathlib import Path
from urllib.parse import urlparse

import numpy as np
from dotenv import load_dotenv
from elasticsearch import AuthenticationException, Elasticsearch, NotFoundError
from elasticsearch import ConnectionError as ESConnectionError

DATA = Path(__file__).resolve().parents[2] / "data" / "miracl-ko-small"
MODEL_NAME = "BAAI/bge-m3"
MODEL_REVISION = "5617a9f61b028005a4858fdac845db406aefb181"  # 교재 출력과 같은 모델 버전
RERANKER_NAME = "BAAI/bge-reranker-v2-m3"
RERANKER_REVISION = "953dc6f6f85a1b2dbfca4c34a2796e7dde08d41e"  # 교재 출력과 같은 모델 버전
INDEX = "rag-miracl-ko-bge-m3-title-body"   # 16장 인덱스 하나에 Nori 텍스트와 벡터가 함께 있다
QUESTION = "혼다 미나코의 출생 병원은 어디인가요?"
TOP_K = 10           # 각 검색에서 가져올 개수, RRF 결과에서 보여 줄 개수
RANK_CONSTANT = 60   # RRF 식의 k


def connect():
    """.env의 접속 정보로 Elasticsearch에 접속한다 (1장 check_es.py와 같은 방법)."""
    load_dotenv()
    if not os.environ.get("ES_PASSWORD"):
        sys.exit(".env 파일이 없거나 ES_PASSWORD가 비어 있습니다. 교재 1장 11절을 보고 .env를 만드세요.")
    if urlparse(os.environ["ES_URL"]).hostname not in ("localhost", "127.0.0.1"):
        sys.exit("이 실습 코드는 인증서 검증을 끄므로 내 컴퓨터(localhost)에만 접속합니다. .env의 ES_URL을 확인하세요.")
    es = Elasticsearch(
        os.environ["ES_URL"],
        basic_auth=(os.environ["ES_USERNAME"], os.environ["ES_PASSWORD"]),
        verify_certs=False,   # 실습용: 내 컴퓨터의 자체 서명 인증서라 검증을 끈다
        ssl_show_warn=False,  # 그에 따른 경고도 숨긴다
    )
    try:
        es.info()
    except AuthenticationException:
        sys.exit("인증 실패: .env의 ES_USERNAME, ES_PASSWORD를 확인하세요.")
    except ESConnectionError:
        sys.exit(f"연결 실패: Elasticsearch가 켜져 있는지, 주소({os.environ['ES_URL']})가 맞는지 확인하세요.")
    return es


def facet_filters(topic, article_type):
    """주어진 분류 조건만 term 필터로 만든다. 둘 다 주면 둘 다 맞는 문단만 남는다."""
    return [
        {"term": {field: value}}
        for field, value in (("topic", topic), ("article_type", article_type))
        if value is not None
    ]


def search_bm25(es, question, filters):
    query = {"multi_match": {"query": question, "fields": ["title", "text"]}}
    if filters:
        query = {"bool": {"must": query, "filter": filters}}   # 필터는 점수에 영향을 주지 않는다
    response = es.search(index=INDEX, query=query, size=TOP_K, source=["title", "text"])
    return response["hits"]["hits"]


def embed_question(question, precomputed):
    """질문 벡터를 만든다 (16장 vector_search.py와 같다)."""
    if precomputed:
        saved = np.load(DATA / "embeddings" / "bge-m3-queries.npz")
        for text, vector in zip(saved["texts"], saved["vectors"]):
            if text == question:
                return vector.tolist()
        sys.exit("미리 계산한 벡터는 queries.jsonl의 질문 50개에만 있습니다. --precomputed를 빼고 실행하세요.")

    os.environ.setdefault("DISABLE_SAFETENSORS_CONVERSION", "1")   # 15장: safetensors 사본을 또 받지 않게
    from sentence_transformers import SentenceTransformer

    model = SentenceTransformer(MODEL_NAME, revision=MODEL_REVISION)
    return model.encode(question, normalize_embeddings=True).tolist()


def search_knn(es, question_vector, similarity, filters):
    knn = {"field": "embedding", "query_vector": question_vector, "k": TOP_K, "num_candidates": 50}
    if similarity is not None:
        knn["similarity"] = similarity   # 코사인 유사도가 이 값보다 낮은 문단은 버린다
    if filters:
        knn["filter"] = filters          # 조건에 맞는 문단 안에서 가까운 것을 찾는다
    response = es.search(index=INDEX, knn=knn, size=TOP_K, source=["title", "text"])
    return response["hits"]["hits"]


def reciprocal_rank_fusion(bm25_hits, knn_hits, bm25_weight, knn_weight):
    """각 목록의 순위를 가중치 / (60 + 순위)로 바꿔 문단별로 더하고, 큰 순서로 정렬한다."""
    fused = {}   # 문단 ID → 합친 정보
    for name, hits, weight in (("BM25", bm25_hits, bm25_weight), ("kNN", knn_hits, knn_weight)):
        if weight == 0:
            continue
        for rank, hit in enumerate(hits, start=1):
            item = fused.setdefault(hit["_id"], {"_id": hit["_id"], "_source": hit["_source"],
                                                 "_score": 0.0, "ranks": {}})
            item["_score"] += weight / (RANK_CONSTANT + rank)
            item["ranks"][name] = rank
    return sorted(fused.values(), key=lambda item: item["_score"], reverse=True)


def rerank(question, hits):
    """질문과 후보(제목 + 본문)를 한 쌍씩 리랭커에 넣어 관련도 원점수를 받는다."""
    os.environ.setdefault("DISABLE_SAFETENSORS_CONVERSION", "1")
    import torch
    from sentence_transformers import CrossEncoder

    # activation_fn을 Identity로 두면 sigmoid를 씌우기 전의 원점수를 돌려준다
    reranker = CrossEncoder(RERANKER_NAME, revision=RERANKER_REVISION, activation_fn=torch.nn.Identity())
    pairs = [(question, f"{hit['_source']['title']}\n{hit['_source']['text']}") for hit in hits]
    scores = reranker.predict(pairs)
    return sorted(zip(hits, scores), key=lambda pair: pair[1], reverse=True)


def sigmoid(score):
    return 1 / (1 + math.exp(-score))


def preview(hit, width=24):
    text = hit["_source"]["text"].replace("\n", " ")
    return text if len(text) <= width else text[:width] + "…"


def print_hits(label, hits):
    print(f"\n{label}")
    for rank, hit in enumerate(hits[:TOP_K], start=1):
        print(f"{rank:>2}위 {hit['_id']:<10} {hit['_score']:9.6f}  {hit['_source']['title']} | {preview(hit)}")


def print_fused(label, fused):
    print(f"\n{label}")
    for rank, item in enumerate(fused[:TOP_K], start=1):
        ranks = " · ".join(f"{name} {item['ranks'][name]}위" if name in item["ranks"] else f"{name} -"
                           for name in ("BM25", "kNN"))
        print(f"{rank:>2}위 {item['_id']:<10} {item['_score']:.6f}  ({ranks})  {item['_source']['title']}")


def parse_args():
    parser = argparse.ArgumentParser(description="BM25와 kNN 결과를 RRF로 합친다")
    parser.add_argument("--question", default=QUESTION)
    parser.add_argument("--topic", help="주제 분류 (예: 문화·스포츠)")
    parser.add_argument("--article-type", help="문서 유형 분류 (예: 인물)")
    parser.add_argument("--knn-similarity", type=float, help="kNN 최소 코사인 유사도 (-1~1)")
    parser.add_argument("--bm25-weight", type=float, default=1.0)
    parser.add_argument("--knn-weight", type=float, default=1.0)
    parser.add_argument("--rerank", action="store_true", help="RRF 상위 10개를 리랭커로 다시 정렬한다")
    parser.add_argument("--precomputed", action="store_true", help="질문 벡터를 미리 계산한 파일에서 찾는다")
    args = parser.parse_args()
    if args.knn_similarity is not None and not -1 <= args.knn_similarity <= 1:
        parser.error("kNN 코사인 유사도 기준은 -1 이상 1 이하여야 합니다.")
    weights = (args.bm25_weight, args.knn_weight)
    if any(not math.isfinite(w) or w < 0 for w in weights) or not any(weights):
        parser.error("가중치는 0 이상의 수여야 하고, 하나 이상은 0보다 커야 합니다.")
    return args


def main():
    args = parse_args()
    filters = facet_filters(args.topic, args.article_type)
    es = connect()   # 모델을 불러오기 전에 접속부터 확인한다
    question_vector = embed_question(args.question, args.precomputed)

    try:
        bm25_hits = search_bm25(es, args.question, filters)
        knn_hits = search_knn(es, question_vector, args.knn_similarity, filters)
    except NotFoundError:
        sys.exit(f"인덱스 {INDEX}가 없습니다. 16장의 index_bge_m3.py --title로 먼저 색인하세요.")
    es.close()

    print(f"질문: {args.question}")
    if filters:
        print(f"필터: {filters}")
    print_hits(f"BM25 ({len(bm25_hits)}개)", bm25_hits)
    print_hits(f"kNN ({len(knn_hits)}개)", knn_hits)
    fused = reciprocal_rank_fusion(bm25_hits, knn_hits, args.bm25_weight, args.knn_weight)
    print_fused(f"RRF (BM25 가중치 {args.bm25_weight} · kNN 가중치 {args.knn_weight})", fused)

    if args.rerank and fused:
        candidates = fused[:TOP_K]
        rrf_rank = {item["_id"]: rank for rank, item in enumerate(candidates, start=1)}
        print("\n리랭킹 (RRF 상위 10개를 bge-reranker-v2-m3로 다시 정렬)")
        for rank, (item, score) in enumerate(rerank(args.question, candidates), start=1):
            print(f"{rank:>2}위 {item['_id']:<10} 원점수 {score:7.3f} · sigmoid {sigmoid(score):.4f}"
                  f"  (RRF {rrf_rank[item['_id']]}위)  {item['_source']['title']}")


if __name__ == "__main__":
    main()
