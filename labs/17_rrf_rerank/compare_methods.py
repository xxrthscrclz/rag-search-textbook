"""17장 실습: BM25 · kNN · RRF · RRF+리랭킹을 같은 정답지로 채점해 비교한다.

교재 저장소 폴더에서 실행:
    질문 50개 전체의 평균:
        uv run labs/17_rrf_rerank/compare_methods.py
    질문 하나만 자세히:
        uv run labs/17_rrf_rerank/compare_methods.py --question "혼다 미나코의 출생 병원은 어디인가요?"
    리랭커 없이 세 방식만:
        uv run labs/17_rrf_rerank/compare_methods.py --no-rerank

질문 벡터는 미리 계산한 파일(bge-m3-queries.npz)을 쓴다. 임베딩 모델을 띄우지 않아
리랭커 모델 하나만 메모리에 올라간다.
"""

import argparse
import json
import os
import sys
from math import log2
from pathlib import Path
from urllib.parse import urlparse

import numpy as np
from dotenv import load_dotenv
from elasticsearch import AuthenticationException, Elasticsearch, NotFoundError
from elasticsearch import ConnectionError as ESConnectionError

DATA = Path(__file__).resolve().parents[2] / "data" / "miracl-ko-small"
RERANKER_NAME = "BAAI/bge-reranker-v2-m3"
RERANKER_REVISION = "953dc6f6f85a1b2dbfca4c34a2796e7dde08d41e"  # 교재 출력과 같은 모델 버전
INDEX = "rag-miracl-ko-bge-m3-title-body"
TOP_K = 10
RANK_CONSTANT = 60


def read_jsonl(path):
    with path.open(encoding="utf-8") as file:
        return [json.loads(line) for line in file if line.strip()]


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


def load_reranker():
    os.environ.setdefault("DISABLE_SAFETENSORS_CONVERSION", "1")   # 15장: safetensors 사본을 또 받지 않게
    from sentence_transformers import CrossEncoder

    # 순서만 보므로 기본값(sigmoid) 그대로 쓴다
    return CrossEncoder(RERANKER_NAME, revision=RERANKER_REVISION)


def rank_lists(es, reranker, question, question_vector):
    """한 질문에 대해 방식별 상위 10개 문단 ID 목록을 만든다 (rrf.py와 같은 설정)."""
    bm25 = es.search(index=INDEX, size=TOP_K, source=["title", "text"],
                     query={"multi_match": {"query": question, "fields": ["title", "text"]}})["hits"]["hits"]
    knn = es.search(index=INDEX, size=TOP_K, source=["title", "text"],
                    knn={"field": "embedding", "query_vector": question_vector,
                         "k": TOP_K, "num_candidates": 50})["hits"]["hits"]

    scores, sources = {}, {}
    for hits in (bm25, knn):
        for rank, hit in enumerate(hits, start=1):
            scores[hit["_id"]] = scores.get(hit["_id"], 0.0) + 1 / (RANK_CONSTANT + rank)
            sources[hit["_id"]] = hit["_source"]
    fused = sorted(scores, key=scores.get, reverse=True)[:TOP_K]

    lists = {"BM25": [h["_id"] for h in bm25], "kNN": [h["_id"] for h in knn], "RRF": fused}
    if reranker:
        pairs = [(question, f"{sources[d]['title']}\n{sources[d]['text']}") for d in fused]
        rerank_scores = reranker.predict(pairs)
        lists["RRF+리랭킹"] = [d for d, _ in sorted(zip(fused, rerank_scores), key=lambda p: p[1], reverse=True)]
    return lists


def dcg(grades):
    return sum(grade / log2(rank + 1) for rank, grade in enumerate(grades, start=1))


def score(ranked_ids, judgments):
    """질문 하나의 Recall@10, RR@10, nDCG@10 (14장 evaluate_all.py와 같은 계산)."""
    grades = [judgments.get(docid, 0) for docid in ranked_ids[:TOP_K]]
    relevant_ranks = [rank for rank, grade in enumerate(grades, start=1) if grade >= 1]
    relevant_total = sum(grade >= 1 for grade in judgments.values())
    recall = len(relevant_ranks) / relevant_total
    rr = 1 / relevant_ranks[0] if relevant_ranks else 0.0
    ndcg = dcg(grades) / dcg(sorted(judgments.values(), reverse=True)[:TOP_K])
    return recall, rr, ndcg


def main():
    parser = argparse.ArgumentParser(description="검색 방식 네 가지를 정답지로 채점한다")
    parser.add_argument("--question", help="평가 질문 50개 중 하나만 자세히 본다")
    parser.add_argument("--no-rerank", action="store_true", help="리랭커 없이 BM25·kNN·RRF만 비교한다")
    args = parser.parse_args()

    queries = read_jsonl(DATA / "queries.jsonl")
    qrels = {}   # {질문 ID: {문단 ID: 관련도}}
    for row in read_jsonl(DATA / "qrels.jsonl"):
        qrels.setdefault(row["query_id"], {})[row["docid"]] = row["relevance"]
    saved = np.load(DATA / "embeddings" / "bge-m3-queries.npz")
    vectors = {qid: vector.tolist() for qid, vector in zip(saved["ids"], saved["vectors"])}

    if args.question:
        queries = [q for q in queries if q["text"] == args.question]
        if not queries:
            sys.exit("queries.jsonl에 없는 질문입니다. 정답지가 있는 평가 질문 50개 중에서 고르세요.")

    es = connect()   # 모델을 불러오기 전에 접속부터 확인한다
    reranker = None if args.no_rerank else load_reranker()
    results = {}   # {방식: [(질문 ID, recall, rr, ndcg), …]}
    try:
        for q in queries:
            lists = rank_lists(es, reranker, q["text"], vectors[q["query_id"]])
            judgments = qrels[q["query_id"]]
            for method, ranked_ids in lists.items():
                results.setdefault(method, []).append((q["query_id"], *score(ranked_ids, judgments)))
            if args.question:   # 한 질문만 볼 때는 정답 문단이 방식별로 몇 위인지도 보여 준다
                relevant = {d: g for d, g in judgments.items() if g >= 1}
                print(f"질문 {q['query_id']} · {q['text']}")
                print("정답지의 관련 문단: " + ", ".join(f"{d}(관련도 {g})" for d, g in relevant.items()) + "\n")
                for method, ranked_ids in lists.items():
                    found = [f"{d} {ranked_ids.index(d) + 1}위" for d in relevant if d in ranked_ids]
                    print(f"  {method}: {', '.join(found) if found else '상위 10건에 없음'}")
                print()
    except NotFoundError:
        sys.exit(f"인덱스 {INDEX}가 없습니다. 16장의 index_bge_m3.py --title로 먼저 색인하세요.")
    es.close()

    if not args.question:
        print(f"질문 {len(queries)}개 · 정답지 qrels.jsonl · 상위 {TOP_K}건 · 질문별 값의 평균\n")
    print(f"Recall@{TOP_K}  MRR@{TOP_K}  nDCG@{TOP_K}  놓친 질문  검색 방식")
    for method, rows in results.items():
        n = len(rows)
        recall, mrr, ndcg = (sum(row[i] for row in rows) / n for i in (1, 2, 3))
        misses = sum(1 for row in rows if row[2] == 0)   # 상위 10건에 정답이 하나도 없는 질문 수
        print(f"{recall:>9.4f}  {mrr:>6.4f}  {ndcg:>7.4f}  {misses:>9}  {method}")


if __name__ == "__main__":
    main()
