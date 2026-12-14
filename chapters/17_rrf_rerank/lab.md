# 17장 실습 · RRF로 합치고 리랭커로 다듬기

16장의 제목+본문 인덱스 `rag-miracl-ko-bge-m3-title-body` 하나로 BM25 검색과 kNN 검색을 함께 하고, 두 순위를 **RRF**로 합친 뒤 **리랭커**로 다시 정렬합니다. 마지막에는 네 방식을 정답지로 채점해 비교합니다.

| 파일 | 하는 일 |
| --- | --- |
| [`rrf.py`](../../labs/17_rrf_rerank/rrf.py) | BM25·kNN 검색, RRF 계산, 필터·가중치·최소 유사도, `--rerank` 리랭킹 |
| [`rerank.py`](../../labs/17_rrf_rerank/rerank.py) | 리랭커 점수 맛보기 (원점수와 sigmoid) |
| [`compare_methods.py`](../../labs/17_rrf_rerank/compare_methods.py) | BM25·kNN·RRF·RRF+리랭킹을 질문 50개로 채점 |
| [`es_rrf.py`](../../labs/17_rrf_rerank/es_rrf.py) | (선택) Elasticsearch 내장 RRF — 체험판 라이선스일 때만 |
| [`knn_topic_filter.http`](../../labs/17_rrf_rerank/knn_topic_filter.http) | Kibana에 붙여 넣는 kNN 필터 요청 (질문 벡터 포함) |

> [!NOTE]
> 원본 강의 자료는 학교 서버의 임베딩·리랭킹 API를 썼습니다. 이 교재는 두 모델을 내 컴퓨터에서 돌립니다. 리랭커 `BAAI/bge-reranker-v2-m3`는 **처음 실행할 때 약 2.3GB**를 내려받습니다(15장 1절의 디스크 확인). `rrf.py`와 `es_rrf.py`는 `--precomputed`를 붙이면 질문 벡터를 미리 계산한 파일에서 읽어 bge-m3를 띄우지 않습니다(`compare_methods.py`는 처음부터 파일을 씁니다). 메모리가 8GB인 컴퓨터는 `--rerank`와 함께 `--precomputed`를 붙입니다.
>
> 모델을 돌릴 수 없는 컴퓨터(torch가 설치되지 않는 Intel 맥·macOS 13 이하, 모델 계산이 매우 느리거나 실패할 수 있는 Windows ARM)는 `--precomputed`로 BM25·kNN·RRF 실습을 모두 할 수 있지만, 리랭커를 쓰는 10·11절과 12절의 RRF+리랭킹 줄은 실행할 수 없습니다. 출력 예시로 읽고, 12절은 `compare_methods.py --no-rerank`로 세 방식만 비교합니다(15장 1절의 표).
>
> 16장 1절의 `knn-lecture-demo`와 6절의 `rag-miracl-ko-bge-m3-title-body` 인덱스가 있어야 합니다. Elasticsearch와 Kibana를 켜 두고, 명령은 교재 저장소 폴더의 터미널에서 실행합니다. 표시 없는 명령 상자는 Windows와 macOS에서 같습니다.

## 1. Kibana에서 BM25로 검색하기

> 📘 개념 [C1. BM25와 kNN — 서로 다른 것을 잘 찾는다](concept.md#c1-bm25와-knn--서로-다른-것을-잘-찾는다)

16장 인덱스의 제목·본문은 12장과 같은 Nori 분석기로 색인되어 있어, 같은 인덱스에서 BM25 검색을 할 수 있습니다.

```http Kibana
POST /rag-miracl-ko-bge-m3-title-body/_search
{
  "size": 10,
  "_source": ["title"],
  "query": {
    "multi_match": {
      "query": "혼다 미나코의 출생 병원은 어디인가요?",
      "fields": ["title", "text"]
    }
  }
}
```

응답의 `_id`와 `_score`만 옮기면 다음과 같습니다. 12장 인덱스 `rag-miracl-ko-bm25`(12장 7절처럼 삭제 표시 없이 다시 색인한 상태)에서 검색한 결과와 점수·순서가 같습니다. 이 장은 12장 인덱스를 쓰지 않고, 이 인덱스 하나로 BM25와 kNN을 모두 검색합니다.

```text
64649#0 13.818518 · 64649#24 12.017927 · 64649#5 11.475567 · 64649#2 9.276079 · 64649#3 9.276079
64649#7 9.276079 · 64649#19 9.276079 · 64649#23 9.276079 · 64649#28 9.276079 · 64649#32 9.276079
```

근거 문단 `64649#3`은 5위이고, 4위부터 10위까지 일곱 문단이 같은 점수입니다. 본문에는 「병원」 대신 「산원」이라 적혀 있어 「출생」 하나만 겹치고, 그보다 큰 제목 점수(「혼다」, 「미나코」)가 그대로 문단 점수가 되기 때문입니다(13장 C2의 `best_fields`).

## 2. 3차원 벡터로 최소 유사도 확인하기

> 📘 개념 [C2. kNN 최소 유사도 — 먼 문단 버리기](concept.md#c2-knn-최소-유사도--먼-문단-버리기)

16장에서 만든 `knn-lecture-demo`에 `similarity: 0.5`를 주어 검색합니다. 질문 `[1, 0, 0]`과의 코사인 유사도는 A가 1, B가 0입니다.

```http Kibana
POST /knn-lecture-demo/_search
{
  "size": 2,
  "_source": ["text"],
  "knn": {
    "field": "embedding",
    "query_vector": [1.0, 0.0, 0.0],
    "k": 2,
    "num_candidates": 10,
    "similarity": 0.5
  }
}
```

```text
"hits": {
  "total": {
    "value": 1,
    "relation": "eq"
  },
  "max_score": 1,
  "hits": [
    {
      "_index": "knn-lecture-demo",
      "_id": "A",
      "_score": 1,
```

문서 A만 나옵니다. B의 `_score`는 0.5지만 기준은 코사인 유사도(0)에 적용되기 때문입니다. `"similarity": 0.0`으로 바꾸면 A(1)와 B(0.5)가 모두 나옵니다.

## 3. Python으로 RRF 계산하기

> 📘 개념 [C3. RRF — 순위로 합치기](concept.md#c3-rrf--순위로-합치기)

[`labs/17_rrf_rerank/rrf.py`](../../labs/17_rrf_rerank/rrf.py)는 BM25와 kNN으로 상위 10개씩 검색하고, `reciprocal_rank_fusion()`에서 두 순위를 합칩니다. 리랭킹(`--rerank`)과 필터·가중치 옵션도 이 파일 하나에 있습니다. 접속 부분은 11장 2절과 같습니다. 인증서 검증을 끄므로(`verify_certs=False`) `ES_URL`이 `localhost`가 아니면 접속하지 않고 멈춥니다. 다른 컴퓨터의 서버에 접속할 때는 `ca_certs`로 인증서를 확인합니다(1장 C13).

```python file=labs/17_rrf_rerank/rrf.py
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
```

```bat
uv run labs/17_rrf_rerank/rrf.py
```

출력은 질문, BM25 상위 10개, kNN 상위 10개, 두 목록을 합친 RRF 상위 10개 순서로 나옵니다. 길어서 세 부분으로 나눠 봅니다. BM25·kNN 줄에는 순위, 문단 ID, 점수, 제목, 본문 앞부분(`|` 뒤)이 있습니다. BM25 점수는 13장의 `_score`이고, kNN 점수는 `(1 + 코사인) ÷ 2`입니다(16장 C3).

```text
질문: 혼다 미나코의 출생 병원은 어디인가요?

BM25 (10개)
 1위 64649#0    13.818518  혼다 미나코 | 혼다 미나코.(, 본명: 구도 미나코(), …
 2위 64649#24   12.017927  혼다 미나코 | 인기가 높아짐에 따라, 같은 해 7월 23일…
 3위 64649#5    11.475567  혼다 미나코 | 1983년 4월 도쿄 도 기타 구의 도쿄 세…
 4위 64649#2     9.276079  혼다 미나코 | 1980년대 후반을 대표하는 아이돌 가수이며…
 5위 64649#3     9.276079  혼다 미나코 | 1967년 7월 31일 오전 11시 17분 …
 6위 64649#7     9.276079  혼다 미나코 | 1985년 4월 20일 도시바 EMI부터《살…
 7위 64649#19    9.276079  혼다 미나코 | 2004년 말 무렵부터 감기와 비슷한 증상이…
 8위 64649#23    9.276079  혼다 미나코 | 1985년 4월 20일 첫 싱글《살의의 바캉…
 9위 64649#28    9.276079  혼다 미나코 | 혼다는 여성만으로 구성된 록밴드를 구상해 도…
10위 64649#32    9.276079  혼다 미나코 | 아이돌출신인 그녀의 역량으로는 위태롭다는 우…
```

이어서 kNN 결과입니다.

```text
kNN (10개)
 1위 64649#3     0.845293  혼다 미나코 | 1967년 7월 31일 오전 11시 17분 …
 2위 64649#0     0.789499  혼다 미나코 | 혼다 미나코.(, 본명: 구도 미나코(), …
 3위 64649#19    0.788269  혼다 미나코 | 2004년 말 무렵부터 감기와 비슷한 증상이…
 4위 64649#5     0.782152  혼다 미나코 | 1983년 4월 도쿄 도 기타 구의 도쿄 세…
 5위 64649#7     0.755278  혼다 미나코 | 1985년 4월 20일 도시바 EMI부터《살…
 6위 64649#28    0.739834  혼다 미나코 | 혼다는 여성만으로 구성된 록밴드를 구상해 도…
 7위 64649#2     0.736986  혼다 미나코 | 1980년대 후반을 대표하는 아이돌 가수이며…
 8위 193997#2    0.728640  미나모토노 요리이에 | 1182년(주에이 원년) 음력 8월 12일,…
 9위 64649#23    0.726588  혼다 미나코 | 1985년 4월 20일 첫 싱글《살의의 바캉…
10위 64649#32    0.720767  혼다 미나코 | 아이돌출신인 그녀의 역량으로는 위태롭다는 우…
```

이어서 두 목록을 RRF로 합친 결과가 나옵니다.

```text
RRF (BM25 가중치 1.0 · kNN 가중치 1.0)
 1위 64649#0    0.032522  (BM25 1위 · kNN 2위)  혼다 미나코
 2위 64649#3    0.031778  (BM25 5위 · kNN 1위)  혼다 미나코
 3위 64649#5    0.031498  (BM25 3위 · kNN 4위)  혼다 미나코
 4위 64649#19   0.030798  (BM25 7위 · kNN 3위)  혼다 미나코
 5위 64649#2    0.030550  (BM25 4위 · kNN 7위)  혼다 미나코
 6위 64649#7    0.030536  (BM25 6위 · kNN 5위)  혼다 미나코
 7위 64649#28   0.029644  (BM25 9위 · kNN 6위)  혼다 미나코
 8위 64649#23   0.029199  (BM25 8위 · kNN 9위)  혼다 미나코
 9위 64649#32   0.028571  (BM25 10위 · kNN 10위)  혼다 미나코
10위 64649#24   0.016129  (BM25 2위 · kNN -)  혼다 미나코
```

RRF 줄의 괄호에는 각 목록에서의 순위가 있습니다. `-`는 그 목록 상위 10개에 없다는 뜻입니다. BM25 2위였던 `64649#24`는 kNN 상위 10개에 없어 RRF 10위로 내려갔습니다.

## 4. RRF 점수 손으로 검산하기

> 📘 개념 [C3. RRF — 순위로 합치기](concept.md#c3-rrf--순위로-합치기)

출력의 1위와 2위를 식 `1 / (60 + 순위)`로 계산합니다.

| 문단 | BM25 | kNN | 계산 | RRF 점수 |
| --- | ---: | ---: | --- | ---: |
| `64649#0` | 1위 | 2위 | `1/61 + 1/62 = 0.016393 + 0.016129` | 0.032522 |
| `64649#3` | 5위 | 1위 | `1/65 + 1/61 = 0.015385 + 0.016393` | 0.031778 |
| `64649#24` | 2위 | - | `1/62 + 0` | 0.016129 |

근거 문단 `64649#3`은 kNN 1위지만 BM25 5위라서, 두 목록 모두 높은 `64649#0`에 밀려 2위입니다.

## 5. kNN 최소 유사도 주기

> 📘 개념 [C2. kNN 최소 유사도 — 먼 문단 버리기](concept.md#c2-knn-최소-유사도--먼-문단-버리기)

```bat
uv run labs/17_rrf_rerank/rrf.py --knn-similarity 0.5
```

출력의 kNN 부분입니다.

```text
kNN (5개)
 1위 64649#3     0.845293  혼다 미나코 | 1967년 7월 31일 오전 11시 17분 …
 2위 64649#0     0.789499  혼다 미나코 | 혼다 미나코.(, 본명: 구도 미나코(), …
 3위 64649#19    0.788269  혼다 미나코 | 2004년 말 무렵부터 감기와 비슷한 증상이…
 4위 64649#5     0.782152  혼다 미나코 | 1983년 4월 도쿄 도 기타 구의 도쿄 세…
 5위 64649#7     0.755278  혼다 미나코 | 1985년 4월 20일 도시바 EMI부터《살…
```

코사인 유사도 0.5 이상(`_score` 0.75 이상)인 5개만 남았습니다. 근거 문단은 그대로 kNN 1위입니다. 그 대신 RRF 6위부터는 kNN 몫이 없는 문단이 차지합니다.

## 6. 분류 필터로 범위 좁히기

> 📘 개념 [C5. 필터로 검색 범위 좁히기](concept.md#c5-필터로-검색-범위-좁히기)

### Kibana에서 kNN 필터

kNN 요청에는 질문 벡터(숫자 1,024개)가 필요합니다. [`labs/17_rrf_rerank/knn_topic_filter.http`](../../labs/17_rrf_rerank/knn_topic_filter.http)에 혼다 미나코 질문의 벡터를 미리 넣어 두었습니다. VS Code 탐색기에서 이 파일을 열고 `Ctrl`+`A`, `Ctrl`+`C`(macOS는 `Cmd`+`A`, `Cmd`+`C`)로 **전체**를 복사해 Kibana Dev Tools에 붙여 넣은 뒤, `POST` 줄에 커서를 두고 실행합니다. 앞부분과 끝부분은 다음과 같습니다.

```http Kibana
POST /rag-miracl-ko-bge-m3-title-body/_search
{
  "size": 10,
  "_source": ["title", "topic", "article_type"],
  "knn": {
    "field": "embedding",
    "query_vector": [
      …숫자 1,024개…
    ],
    "k": 10,
    "num_candidates": 50,
    "filter": {
      "term": { "topic": "문화·스포츠" }
    }
  }
}
```

응답 10건이 모두 `"topic": "문화·스포츠"`이고, 1위는 `64649#3`(`_score` 0.84529334), 10위는 `64649#44`(0.7147467)입니다.

### Python에서 BM25와 kNN 모두에 필터

```bat
uv run labs/17_rrf_rerank/rrf.py --topic "문화·스포츠"
```

분류 값은 색인된 값과 글자 하나까지 같아야 합니다. 가운뎃점(`·`)을 비슷한 다른 글자로 치면 오류 없이 BM25와 kNN이 모두 `(0개)`가 되므로, 값은 교재에서 복사해 붙여 넣습니다. BM25 부분은 3절과 같으므로 빼고 옮깁니다.

```text
질문: 혼다 미나코의 출생 병원은 어디인가요?
필터: [{'term': {'topic': '문화·스포츠'}}]

kNN (10개)
 1위 64649#3     0.845293  혼다 미나코 | 1967년 7월 31일 오전 11시 17분 …
 2위 64649#0     0.789499  혼다 미나코 | 혼다 미나코.(, 본명: 구도 미나코(), …
 3위 64649#19    0.788269  혼다 미나코 | 2004년 말 무렵부터 감기와 비슷한 증상이…
 4위 64649#5     0.782152  혼다 미나코 | 1983년 4월 도쿄 도 기타 구의 도쿄 세…
 5위 64649#7     0.755278  혼다 미나코 | 1985년 4월 20일 도시바 EMI부터《살…
 6위 64649#28    0.739834  혼다 미나코 | 혼다는 여성만으로 구성된 록밴드를 구상해 도…
 7위 64649#2     0.736986  혼다 미나코 | 1980년대 후반을 대표하는 아이돌 가수이며…
 8위 64649#23    0.726588  혼다 미나코 | 1985년 4월 20일 첫 싱글《살의의 바캉…
 9위 64649#32    0.720767  혼다 미나코 | 아이돌출신인 그녀의 역량으로는 위태롭다는 우…
10위 64649#44    0.714747  혼다 미나코 | 2004년 11월 25일 2번째 앨범《도키(…
```

이어서 RRF 결과입니다.

```text
RRF (BM25 가중치 1.0 · kNN 가중치 1.0)
 1위 64649#0    0.032522  (BM25 1위 · kNN 2위)  혼다 미나코
 2위 64649#3    0.031778  (BM25 5위 · kNN 1위)  혼다 미나코
 3위 64649#5    0.031498  (BM25 3위 · kNN 4위)  혼다 미나코
 4위 64649#19   0.030798  (BM25 7위 · kNN 3위)  혼다 미나코
 5위 64649#2    0.030550  (BM25 4위 · kNN 7위)  혼다 미나코
 6위 64649#7    0.030536  (BM25 6위 · kNN 5위)  혼다 미나코
 7위 64649#28   0.029644  (BM25 9위 · kNN 6위)  혼다 미나코
 8위 64649#23   0.029412  (BM25 8위 · kNN 8위)  혼다 미나코
 9위 64649#32   0.028778  (BM25 10위 · kNN 9위)  혼다 미나코
10위 64649#24   0.016129  (BM25 2위 · kNN -)  혼다 미나코
```

필터 없는 kNN의 8위 `193997#2`(미나모토노 요리이에, 역사·정치)가 빠지고 `64649#44`가 들어왔습니다. BM25 상위 10개는 모두 혼다 미나코 문단이라 그대로입니다. `--article-type 인물`을 함께 주면 두 조건이 모두 맞는 문단만 검색합니다.

## 7. 여섯 질문으로 RRF 효과 보기

> 📘 개념 [C1. BM25와 kNN — 서로 다른 것을 잘 찾는다](concept.md#c1-bm25와-knn--서로-다른-것을-잘-찾는다) · [C3. RRF — 순위로 합치기](concept.md#c3-rrf--순위로-합치기)

`--question`으로 질문을 바꿔 가며 비교 문단이 각 목록에서 몇 위인지 기록합니다. 앞 세 질문은 BM25에서 근거 문단 순위가 낮은 질문, 뒤 세 질문은 BM25 순위가 높은 질문입니다. 혼다 미나코 질문은 3절 결과를 그대로 씁니다.

```bat
uv run labs/17_rrf_rerank/rrf.py --question "최고차항의 차수가 2인 다항 방정식은 어떤 방정식인가요?"
uv run labs/17_rrf_rerank/rrf.py --question "세상에서 가장 많은 희생자가 발생된 전쟁은 무엇인가?"
uv run labs/17_rrf_rerank/rrf.py --question "일본에는 총 몇개의 성이 있나요?"
uv run labs/17_rrf_rerank/rrf.py --question "프랑스어는 로망스어군에 속하는 언어인가요?"
uv run labs/17_rrf_rerank/rrf.py --question "스칸디나비아에서는 동성결혼이 합법적인가?"
```

결과를 모은 아래 표를 보면 RRF 순위는 대개 두 순위 사이에 놓입니다. 한쪽에서 놓친 문단을 다른 쪽이 건져 올리지만(전쟁 질문: BM25 10위 밖 → RRF 6위), 한쪽 1위라고 늘 1위로 남지는 않습니다(왈롱어: BM25 1위 → RRF 3위). 반대로 두 목록 모두에서 꽤 높으면 두 순위보다 높은 1위가 되기도 합니다(일본의 성: 2위 · 4위 → 1위).

| 질문 | 비교 문단 | BM25 | kNN | RRF |
| --- | --- | ---: | ---: | ---: |
| 최고차항의 차수가 2인 다항 방정식은 어떤 방정식인가요? | `48345#0` 이차 방정식 | 7위 | 1위 | 3위 |
| 혼다 미나코의 출생 병원은 어디인가요? | `64649#3` 혼다 미나코 | 5위 | 1위 | 2위 |
| 세상에서 가장 많은 희생자가 발생된 전쟁은 무엇인가? | `10336#0` 제2차 세계 대전 | 10위 밖 | 1위 | 6위 |
| 일본에는 총 몇개의 성이 있나요? | `125635#8` 일본 이름 | 2위 | 4위 | 1위 |
| 프랑스어는 로망스어군에 속하는 언어인가요? | `54375#0` 왈롱어 | 1위 | 9위 | 3위 |
| 스칸디나비아에서는 동성결혼이 합법적인가? | `1481594#0` 노르웨이의 동성결혼 | 1위 | 5위 | 1위 |

## 8. 가중 RRF로 비중 바꾸기

> 📘 개념 [C4. 가중 RRF — 한쪽을 더 믿기](concept.md#c4-가중-rrf--한쪽을-더-믿기)

```bat
uv run labs/17_rrf_rerank/rrf.py --bm25-weight 0.2 --knn-weight 0.8
uv run labs/17_rrf_rerank/rrf.py --bm25-weight 0.25 --knn-weight 0.75
```

두 실행의 RRF 앞 세 줄입니다.

```text
RRF (BM25 가중치 0.2 · kNN 가중치 0.8)
 1위 64649#3    0.016192  (BM25 5위 · kNN 1위)  혼다 미나코
 2위 64649#0    0.016182  (BM25 1위 · kNN 2위)  혼다 미나코
 3위 64649#19   0.015683  (BM25 7위 · kNN 3위)  혼다 미나코

RRF (BM25 가중치 0.25 · kNN 가중치 0.75)
 1위 64649#0    0.016195  (BM25 1위 · kNN 2위)  혼다 미나코
 2위 64649#3    0.016141  (BM25 5위 · kNN 1위)  혼다 미나코
 3위 64649#5    0.015687  (BM25 3위 · kNN 4위)  혼다 미나코
```

| 문단 | 0.2 · 0.8 계산 | 점수 | 0.25 · 0.75 계산 | 점수 |
| --- | --- | ---: | --- | ---: |
| `64649#3` (5위 · 1위) | `0.2/65 + 0.8/61` | 0.016192 | `0.25/65 + 0.75/61` | 0.016141 |
| `64649#0` (1위 · 2위) | `0.2/61 + 0.8/62` | 0.016182 | `0.25/61 + 0.75/62` | 0.016195 |

kNN 가중치를 0.8로 올리면 근거 문단이 1위가 되지만, 0.75로 조금만 낮춰도 인물 소개 문단이 다시 1위입니다.

## 9. (선택) Elasticsearch 내장 RRF

> 📘 개념 [C6. Elasticsearch 내장 RRF와 라이선스](concept.md#c6-elasticsearch-내장-rrf와-라이선스)

이 절은 **체험판(Trial) 라이선스가 켜져 있을 때만** 끝까지 됩니다(9장 C6). 지금 라이선스는 Kibana에서 `GET _license`로 확인합니다. Basic이거나 Trial이 끝났으면(`expired`) 오류 메시지만 확인하고 넘어갑니다.

```python file=labs/17_rrf_rerank/es_rrf.py
"""17장 실습(선택): Elasticsearch에 내장된 RRF(retriever.rrf)로 BM25와 kNN을 합친다.

교재 저장소 폴더에서 실행:
    uv run labs/17_rrf_rerank/es_rrf.py
    질문 벡터를 미리 계산한 파일에서 찾기 (평가 질문 50개만):
        uv run labs/17_rrf_rerank/es_rrf.py --precomputed

retriever.rrf는 기본(basic) 라이선스에서는 막혀 있고, 체험판(trial) 라이선스가 켜져 있을 때만 된다.
"""

import argparse
import os
import sys
from pathlib import Path
from urllib.parse import urlparse

import numpy as np
from dotenv import load_dotenv
from elasticsearch import AuthenticationException, AuthorizationException, Elasticsearch
from elasticsearch import ConnectionError as ESConnectionError

DATA = Path(__file__).resolve().parents[2] / "data" / "miracl-ko-small"
MODEL_NAME = "BAAI/bge-m3"
MODEL_REVISION = "5617a9f61b028005a4858fdac845db406aefb181"  # 교재 출력과 같은 모델 버전
INDEX = "rag-miracl-ko-bge-m3-title-body"
QUESTION = "혼다 미나코의 출생 병원은 어디인가요?"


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


def main():
    parser = argparse.ArgumentParser(description="Elasticsearch 내장 RRF로 검색한다 (체험판 라이선스 필요)")
    parser.add_argument("--question", default=QUESTION)
    parser.add_argument("--precomputed", action="store_true", help="질문 벡터를 미리 계산한 파일에서 찾는다")
    args = parser.parse_args()

    es = connect()
    license_type = es.license.get()["license"]["type"]
    print(f"라이선스: {license_type}")
    question_vector = embed_question(args.question, args.precomputed)

    # rrf.py와 같은 설정: 각 검색에서 10개씩 받아(rank_window_size) 1 / (60 + 순위)로 합친다
    retriever = {
        "rrf": {
            "rank_constant": 60,
            "rank_window_size": 10,
            "retrievers": [
                {"standard": {"query": {"multi_match": {"query": args.question, "fields": ["title", "text"]}}}},
                {"knn": {"field": "embedding", "query_vector": question_vector, "k": 10, "num_candidates": 50}},
            ],
        }
    }
    try:
        response = es.search(index=INDEX, retriever=retriever, size=10, source=["title"])
    except AuthorizationException as error:
        print(f"\n요청이 거절되었습니다: {error.body['error']['reason']}")
        sys.exit("retriever.rrf는 체험판(trial) 라이선스에서만 됩니다. rrf.py로 Python에서 계산하세요.")
    es.close()

    print(f"질문: {args.question}\n")
    for rank, hit in enumerate(response["hits"]["hits"], start=1):
        print(f"{rank:>2}위 {hit['_id']:<10} {hit['_score']:.6f}  {hit['_source']['title']}")


if __name__ == "__main__":
    main()
```

```bat
uv run labs/17_rrf_rerank/es_rrf.py
```

Basic 라이선스일 때:

```text
라이선스: basic

요청이 거절되었습니다: current license is non-compliant for [Reciprocal Rank Fusion (RRF)]
retriever.rrf는 체험판(trial) 라이선스에서만 됩니다. rrf.py로 Python에서 계산하세요.
```

Basic이면 이 오류를 확인한 것으로 이 절을 마치고 10절로 넘어갑니다. 내장 RRF가 돌려줄 순위와 점수는 3절에서 `rrf.py`로 이미 계산했으므로 빠지는 내용은 없습니다.

체험판 라이선스일 때:

```text
라이선스: trial
질문: 혼다 미나코의 출생 병원은 어디인가요?

 1위 64649#0    0.032522  혼다 미나코
 2위 64649#3    0.031778  혼다 미나코
 3위 64649#5    0.031498  혼다 미나코
 4위 64649#19   0.030798  혼다 미나코
 5위 64649#2    0.030550  혼다 미나코
 6위 64649#7    0.030536  혼다 미나코
 7위 64649#28   0.029644  혼다 미나코
 8위 64649#23   0.029199  혼다 미나코
 9위 64649#32   0.028571  혼다 미나코
10위 64649#24   0.016129  혼다 미나코
```

3절 `rrf.py`의 RRF 결과와 순위·점수가 모두 같습니다.

## 10. 리랭커 맛보기

> 📘 개념 [C7. 리랭커 — 질문과 문단을 함께 읽는다](concept.md#c7-리랭커--질문과-문단을-함께-읽는다)

[`labs/17_rrf_rerank/rerank.py`](../../labs/17_rrf_rerank/rerank.py)는 질문 하나와 문장 세 개를 쌍으로 묶어 리랭커에 넣습니다.

```python file=labs/17_rrf_rerank/rerank.py
"""17장 실습: 리랭커(bge-reranker-v2-m3)가 질문과 문장 쌍마다 매기는 관련도 점수를 본다.

교재 저장소 폴더에서 실행:
    uv run labs/17_rrf_rerank/rerank.py

처음 실행하면 리랭커 모델(약 2.3GB)을 내려받습니다.
"""

import math
import os

# 모델을 불러오기 전에 둔다 (15장: safetensors 사본을 또 받지 않게 하는 설정)
os.environ.setdefault("DISABLE_SAFETENSORS_CONVERSION", "1")

import torch
from sentence_transformers import CrossEncoder

RERANKER_NAME = "BAAI/bge-reranker-v2-m3"
RERANKER_REVISION = "953dc6f6f85a1b2dbfca4c34a2796e7dde08d41e"  # 교재 출력과 같은 모델 버전


def sigmoid(score):
    """원점수(-∞~∞)를 0~1 사이 값으로 바꾼다. 원점수가 클수록 1에 가깝다."""
    return 1 / (1 + math.exp(-score))


query = "대한민국의 수도는 어디인가?"
documents = [
    "서울은 대한민국의 수도이다.",
    "파리는 프랑스의 수도이다.",
    "고양이는 포유류이다.",
]

# CrossEncoder는 기본으로 sigmoid를 씌운 0~1 값을 돌려준다.
# activation_fn=Identity()는 아무것도 씌우지 않게 해서 모델의 원점수를 그대로 받는다.
reranker = CrossEncoder(RERANKER_NAME, revision=RERANKER_REVISION, activation_fn=torch.nn.Identity())

pairs = [(query, document) for document in documents]   # (질문, 문장) 쌍을 함께 넣는다
scores = reranker.predict(pairs)

print(f"질문: {query}")
ranked = sorted(zip(documents, scores), key=lambda pair: pair[1], reverse=True)
for rank, (document, score) in enumerate(ranked, start=1):
    print(f"{rank}위 {document}")
    print(f"   원점수 {score:8.4f} · sigmoid {sigmoid(score):.6f}")
```

```bat
uv run labs/17_rrf_rerank/rerank.py
```

처음 실행하면 리랭커 모델을 내려받는 진행 막대가 나옵니다.

```text
질문: 대한민국의 수도는 어디인가?
1위 서울은 대한민국의 수도이다.
   원점수   8.5712 · sigmoid 0.999811
2위 파리는 프랑스의 수도이다.
   원점수  -7.6630 · sigmoid 0.000470
3위 고양이는 포유류이다.
   원점수 -11.0166 · sigmoid 0.000016
```

원점수는 8.57에서 -11.02까지 넓게 퍼지지만, sigmoid로 바꾸면 0과 1 사이로 모입니다. 순서는 같습니다. 「파리는 프랑스의 수도이다」는 질문과 「수도」가 겹치지만, 리랭커는 이 문장이 대한민국과 관계없다는 것을 알아봅니다.

## 11. RRF 결과 리랭킹하기

> 📘 개념 [C7. 리랭커 — 질문과 문단을 함께 읽는다](concept.md#c7-리랭커--질문과-문단을-함께-읽는다)

`--rerank`를 붙이면 RRF 상위 10개를 「제목 + 줄바꿈 + 본문」으로 리랭커에 넣어 다시 정렬합니다.

```bat
uv run labs/17_rrf_rerank/rrf.py --rerank
```

출력 끝부분입니다.

```text
리랭킹 (RRF 상위 10개를 bge-reranker-v2-m3로 다시 정렬)
 1위 64649#3    원점수   4.425 · sigmoid 0.9882  (RRF 2위)  혼다 미나코
 2위 64649#0    원점수   0.503 · sigmoid 0.6231  (RRF 1위)  혼다 미나코
 3위 64649#5    원점수  -1.554 · sigmoid 0.1745  (RRF 3위)  혼다 미나코
 4위 64649#19   원점수  -3.700 · sigmoid 0.0241  (RRF 4위)  혼다 미나코
 5위 64649#2    원점수  -5.139 · sigmoid 0.0058  (RRF 5위)  혼다 미나코
 6위 64649#23   원점수  -5.336 · sigmoid 0.0048  (RRF 8위)  혼다 미나코
 7위 64649#28   원점수  -5.687 · sigmoid 0.0034  (RRF 7위)  혼다 미나코
 8위 64649#7    원점수  -6.554 · sigmoid 0.0014  (RRF 6위)  혼다 미나코
 9위 64649#24   원점수  -6.883 · sigmoid 0.0010  (RRF 10위)  혼다 미나코
10위 64649#32   원점수  -6.993 · sigmoid 0.0009  (RRF 9위)  혼다 미나코
```

RRF 2위였던 근거 문단이 리랭킹 1위로 올라왔습니다. 7절의 여섯 질문에 `--rerank`를 붙여 다시 실행하면 다음과 같습니다.

| 질문 | 비교 문단 | BM25 | kNN | RRF | 리랭킹 | 리랭킹 1위 |
| --- | --- | ---: | ---: | ---: | ---: | --- |
| 이차 방정식 | `48345#0` | 7위 | 1위 | 3위 | 1위 | `48345#0` (원점수 8.335) |
| 혼다 미나코 출생 병원 | `64649#3` | 5위 | 1위 | 2위 | 1위 | `64649#3` (4.425) |
| 가장 많은 희생자 전쟁 | `10336#0` | 10위 밖 | 1위 | 6위 | 1위 | `10336#0` (6.804) |
| 일본의 성 개수 | `125635#8` | 2위 | 4위 | 1위 | 4위 | `209710#16` 일본의 성 (6.347) |
| 프랑스어와 로망스어군 | `54375#0` | 1위 | 9위 | 3위 | 7위 | `2914#0` 프랑스어 (9.806) |
| 스칸디나비아 동성결혼 | `1481594#0` | 1위 | 5위 | 1위 | 2위 | `114356#21` 동성결혼 (5.379) |

- 이차 방정식 질문은 관련 문단 두 개(`48345#0` 8.335, `83#12` 8.125)가 리랭킹 1·2위입니다. 원본 강의 자료(학교 서버로 실행)에서는 둘의 순서가 반대였습니다. 원점수 차이가 작아 계산 환경에 따라 바뀔 수 있습니다.
- 일본의 성 질문에서 리랭커는 성곽(城) 문단을 1위로 올렸습니다. 정답지는 성씨(姓) 문단만 관련 있다고 판정했습니다(개념 C7).
- 프랑스어 질문의 1위 `2914#0`은 「프랑스어는 로망스어군에 속하는 언어이다」로 시작하는 문단으로, 정답지에서도 관련 문단입니다.
- 스칸디나비아 질문의 1위 `114356#21`은 노르웨이·스웨덴·덴마크의 동성결혼 도입 연도를 나열한 문단입니다. 정답지에는 관련 없음(0)으로 판정되어 있습니다. 정답지도 완벽하지 않습니다(14장 C2).

## 12. 검색 방식 네 가지를 정답지로 비교하기

> 📘 개념 [C8. 검색 방식 비교 — 같은 정답지로 채점하기](concept.md#c8-검색-방식-비교--같은-정답지로-채점하기)

[`labs/17_rrf_rerank/compare_methods.py`](../../labs/17_rrf_rerank/compare_methods.py)는 질문 50개마다 BM25·kNN·RRF·RRF+리랭킹의 상위 10개를 만들고, 14장과 같은 계산으로 채점합니다. 질문 벡터는 미리 계산한 파일을 쓰므로 리랭커 하나만 메모리에 올립니다.

```python file=labs/17_rrf_rerank/compare_methods.py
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
```

```bat
uv run labs/17_rrf_rerank/compare_methods.py
```

Apple M4 맥에서 1분에서 2분쯤 걸렸습니다(실행마다 다름). 다른 프로그램이 컴퓨터를 많이 쓰고 있을 때는 3분 40초쯤 걸렸습니다. CPU만 쓰는 컴퓨터는 리랭킹 때문에 더 오래 걸릴 수 있습니다.

```text
질문 50개 · 정답지 qrels.jsonl · 상위 10건 · 질문별 값의 평균

Recall@10  MRR@10  nDCG@10  놓친 질문  검색 방식
   0.8544  0.6091   0.6618          5  BM25
   0.9659  0.8232   0.8263          0  kNN
   0.9471  0.7766   0.7936          1  RRF
   0.9471  0.8300   0.8294          1  RRF+리랭킹
```

BM25 줄은 14장 `evaluate_all.py`의 기본 BM25(`best_fields`, `korean_text`)와 같은 값입니다. `--question`으로 한 질문만 보면 관련 문단이 방식별로 몇 위인지도 나옵니다.

```bat
uv run labs/17_rrf_rerank/compare_methods.py --question "혼다 미나코의 출생 병원은 어디인가요?"
```

```text
질문 1192 · 혼다 미나코의 출생 병원은 어디인가요?
정답지의 관련 문단: 64649#3(관련도 1)

  BM25: 64649#3 5위
  kNN: 64649#3 1위
  RRF: 64649#3 2위
  RRF+리랭킹: 64649#3 1위

Recall@10  MRR@10  nDCG@10  놓친 질문  검색 방식
   1.0000  0.2000   0.3869          0  BM25
   1.0000  1.0000   1.0000          0  kNN
   1.0000  0.5000   0.6309          0  RRF
   1.0000  1.0000   1.0000          0  RRF+리랭킹
```

## 직접 해보기

> 📘 개념 [C4. 가중 RRF — 한쪽을 더 믿기](concept.md#c4-가중-rrf--한쪽을-더-믿기) · [C8. 검색 방식 비교 — 같은 정답지로 채점하기](concept.md#c8-검색-방식-비교--같은-정답지로-채점하기)

1. 개념 C3의 표에서 문단 A(BM25 1위, kNN 10위 밖)가 RRF 1위가 되려면 BM25 가중치를 얼마 이상으로 올려야 할까요? (kNN 가중치는 1, B·C의 순위는 그대로)
2. `compare_methods.py --question`으로 「세상에서 가장 많은 희생자가 발생된 전쟁은 무엇인가?」를 채점하고, 네 방식의 RR@10을 설명해 보세요.
3. 개념 C8에서 RRF가 kNN보다 낮았습니다. `rrf.py`의 가중치 옵션처럼 `compare_methods.py`의 RRF 계산에 kNN 가중치를 주면 어떻게 될지 예상해 보세요. (코드를 고친다면 `1 / (RANK_CONSTANT + rank)`에 목록별 가중치를 곱합니다.)

<details>
<summary>1번 풀이</summary>

A의 점수는 `w/61`, C의 점수는 `w/63 + 1/61`입니다. `w/61 > w/63 + 1/61`을 풀면 `w × (1/61 − 1/63) > 1/61`, 즉 `w > 31.5`입니다. B와도 비교하면(`w/61 > w/62 + 1/63`) `w > 60.0…`이 되어야 하므로, BM25 가중치를 약 60배 이상 주어야 A가 1위가 됩니다. 한 목록에만 있는 문단은 가중치가 아주 크지 않으면 두 목록에 다 있는 문단을 이기기 힘듭니다.

</details>

<details>
<summary>2번 풀이</summary>

```text
질문 263 · 세상에서 가장 많은 희생자가 발생된 전쟁은 무엇인가?
정답지의 관련 문단: 10336#0(관련도 1)

  BM25: 상위 10건에 없음
  kNN: 10336#0 1위
  RRF: 10336#0 6위
  RRF+리랭킹: 10336#0 1위

Recall@10  MRR@10  nDCG@10  놓친 질문  검색 방식
   0.0000  0.0000   0.0000          1  BM25
   1.0000  1.0000   1.0000          0  kNN
   1.0000  0.1667   0.3562          0  RRF
   1.0000  1.0000   1.0000          0  RRF+리랭킹
```

BM25는 관련 문단을 상위 10개에 넣지 못해 RR이 0입니다.

kNN은 1위(RR 1), RRF는 kNN 몫만 받아 6위(RR 1/6 ≈ 0.1667), 리랭킹은 그 문단을 다시 1위로 올렸습니다(RR 1).

</details>

<details>
<summary>3번 풀이</summary>

kNN 가중치를 키우면 RRF 순위가 kNN 순위에 가까워져 지표도 kNN 쪽(Recall 0.9659, MRR 0.8232)으로 다가갈 것으로 예상할 수 있습니다.

다만 개념 C4처럼 질문마다 효과가 다르므로, 실제로 고쳐 질문 50개 평균을 확인해야 합니다.

이렇게 평가로 정한 가중치도 이 50개 질문에 맞춘 값이라, 새 질문으로 다시 확인하는 습관이 필요합니다.

</details>

## 완료 확인

- [ ] Kibana에서 BM25 결과의 `64649#3`이 5위이고, 4~10위가 같은 점수인 것을 확인했다.
- [ ] `knn-lecture-demo`에서 `similarity: 0.5`이면 문서 A만 나오는 이유를 설명할 수 있다.
- [ ] `rrf.py`의 RRF 1·2위 점수를 손으로 검산했다.
- [ ] 최소 유사도, 주제 필터, 가중치를 바꿔 결과가 달라지는 것을 확인했다.
- [ ] (선택) `es_rrf.py`를 실행해 라이선스에 따른 결과를 확인했다.
- [ ] `rerank.py`와 `rrf.py --rerank`로 원점수와 sigmoid를 확인했다.
- [ ] `compare_methods.py`로 네 방식의 지표를 비교했다.

## 정리

- BM25와 kNN을 같은 인덱스에서 따로 검색하고, 순위를 `1 / (60 + 순위)`로 바꿔 더해 RRF로 합쳤습니다.
- 최소 유사도는 먼 문단을 버리고, 분류 필터는 검색 범위를 좁히며, 가중치는 한쪽 순위를 더 믿게 합니다.
- Elasticsearch 내장 RRF는 체험판에서만 되므로, Basic에서는 Python으로 계산합니다.
- 리랭커는 RRF 상위 10개를 질문과 함께 읽어 다시 정렬하며, 첫 정답을 앞으로 당겼습니다.
- 어떤 조합이 좋은지는 정답지로 채점해 정합니다. 이 자료에서는 kNN과 리랭킹이 강했습니다.

## 문제가 생겼을 때

> 📘 개념 [C6. Elasticsearch 내장 RRF와 라이선스](concept.md#c6-elasticsearch-내장-rrf와-라이선스)

| 증상 | 확인할 것 |
| --- | --- |
| `uv run`에서 `Failed to spawn: labs/…` | 교재 저장소 폴더 밖에서 실행했습니다. 터미널 줄 앞의 경로가 `rag-search-textbook`으로 끝나는지 보고, 아니면 15장 1절처럼 그 폴더로 옮긴 뒤 다시 실행합니다. |
| `연결 실패`·`인증 실패`·`내 컴퓨터(localhost)에만 접속합니다` | 1장 「문제가 생겼을 때」의 `check_es.py` 항목과 같습니다. Elasticsearch가 켜져 있는지, `.env`의 `ES_URL`이 `https://localhost:9200`이고 `ES_PASSWORD`가 맞는지 확인합니다. |
| `인덱스 rag-miracl-ko-bge-m3-title-body가 없습니다.` | 16장 `index_bge_m3.py --title`(또는 `--title --precomputed`)로 먼저 색인합니다. |
| `current license is non-compliant for [Reciprocal Rank Fusion (RRF)]` | Basic 라이선스에서는 정상인 오류입니다. `rrf.py`로 Python에서 계산합니다. |
| `unknown field [retriever]` | 9.2 이상의 가중 RRF 문법을 8.19에 보냈습니다. 가중 RRF는 `rrf.py --bm25-weight … --knn-weight …`로 계산합니다. |
| `가중치는 0 이상의 수여야 하고…` | 두 가중치를 모두 0으로 주었거나 음수를 주었습니다. |
| `zsh: no matches found: …?` 또는 `error: unrecognized arguments` | `--question` 뒤의 질문을 큰따옴표로 감싸지 않았습니다. 교재의 명령처럼 질문 전체를 큰따옴표(`"…"`)로 감쌉니다(16장 「문제가 생겼을 때」). |
| `--topic`을 주었더니 `BM25 (0개)`, `kNN (0개)` | 분류 값이 색인된 값과 다릅니다. 가운뎃점 `·`을 `ㆍ`(한글 자모)나 `.`으로 치지 않았는지 봅니다. 교재에서 복사해 붙여 넣고, 쓸 수 있는 값은 16장 3절의 집계로 확인합니다. |
| `--rerank`나 `compare_methods.py`에서 메모리 부족(Apple Silicon 맥은 `MPS backend out of memory`), 매우 느림 | `rrf.py --rerank`는 bge-m3로 질문 벡터를 만든 뒤 리랭커를 불러오며, Apple M4 맥에서 GPU로 최대 약 4.5GB, CPU로 약 2.6GB를 썼습니다. `--precomputed`를 붙이면 bge-m3를 띄우지 않아 메모리와 시간이 조금 줄어듭니다. `compare_methods.py`는 처음부터 리랭커 하나만 올립니다. 어느 쪽이든 다른 프로그램을 닫고 다시 실행합니다. |
| 리랭커를 처음 실행할 때 `model.safetensors`(약 2.3GB)를 내려받는다 | 정상입니다. 이 리랭커는 처음부터 safetensors 형식으로 올라와 있어 이 파일이 모델 본체입니다. 처음 한 번만 받습니다. `DISABLE_SAFETENSORS_CONVERSION` 줄은 `.bin`만 있는 bge-m3 때문에 둡니다(15장 C5). |
| `ModuleNotFoundError: No module named 'torch'` 또는 `'sentence_transformers'` (`--rerank`, `rerank.py`, `compare_methods.py`) | 모델 패키지가 없습니다. `uv sync --all-extras`를 실행합니다. 모델을 돌릴 수 없는 컴퓨터는 리랭킹 실습을 출력 예시로 읽고, `compare_methods.py --no-rerank`로 세 방식만 비교합니다(15장 1절). |
| Kibana에서 `knn_topic_filter.http`가 `failed to parse` | 파일 일부만 붙여 넣었습니다. 파일 **전체**(숫자 1,024개 포함)를 붙여 넣습니다. |
| 원점수가 교재와 소수 셋째 자리에서 조금 다르다 | 계산 장치에 따른 작은 차이입니다. 순서가 같으면 정상입니다. |
