"""14장 실습: 질문 50개 전체를 BM25로 검색하고, 검색 방식별 평균 지표를 비교한다.

교재 저장소 폴더에서 실행:
    uv run labs/14_evaluation/evaluate_all.py
"""

import json
import os
import sys
from math import log2
from pathlib import Path
from urllib.parse import urlparse

from dotenv import load_dotenv
from elasticsearch import AuthenticationException, BadRequestError, Elasticsearch, NotFoundError
from elasticsearch import ConnectionError as ESConnectionError

INDEX = "rag-miracl-ko-bm25"
DATA = Path(__file__).resolve().parents[2] / "data" / "miracl-ko-small"
TOP_K = 10

# 비교할 검색 방식: 이름 → (multi_match 방식, 검색 분석기)
METHODS = {
    "best_fields, korean_text": ("best_fields", "korean_text"),
    "best_fields, 동의어": ("best_fields", "korean_search_synonyms"),
    "cross_fields, korean_text": ("cross_fields", "korean_text"),
}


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


def search(es, question, match_type, analyzer):
    body = {
        "size": TOP_K,
        "_source": False,   # 채점에는 문단 ID만 있으면 된다
        "query": {
            "multi_match": {
                "query": question,
                "type": match_type,
                "fields": ["title", "text"],
                "analyzer": analyzer,
            }
        },
    }
    try:
        response = es.search(index=INDEX, body=body)
    except NotFoundError:
        sys.exit(f"인덱스 {INDEX}가 없습니다. 12장 실습으로 먼저 색인하세요.")
    except BadRequestError as e:
        if e.error == "index_closed_exception":   # e.error: 응답의 오류 종류(error.type)
            sys.exit(f"인덱스 {INDEX}가 닫혀 있습니다. Kibana에서 POST /{INDEX}/_open을 실행하세요.")
        sys.exit(f"분석기 {analyzer}를 찾지 못했습니다. 동의어 분석기는 13장 실습 4절에서 추가합니다.")
    return [hit["_id"] for hit in response["hits"]["hits"]]


def dcg(grades):
    return sum(grade / log2(rank + 1) for rank, grade in enumerate(grades, start=1))


def score(ranked_ids, judgments):
    """질문 하나의 Recall@10, RR@10, nDCG@10을 계산한다. 미판정 문단은 0으로 친다."""
    grades = [judgments.get(docid, 0) for docid in ranked_ids[:TOP_K]]
    relevant_ranks = [rank for rank, grade in enumerate(grades, start=1) if grade >= 1]
    relevant_total = sum(grade >= 1 for grade in judgments.values())
    recall = len(relevant_ranks) / relevant_total
    rr = 1 / relevant_ranks[0] if relevant_ranks else 0.0
    ndcg = dcg(grades) / dcg(sorted(judgments.values(), reverse=True)[:TOP_K])
    return recall, rr, ndcg


def main():
    queries = read_jsonl(DATA / "queries.jsonl")
    qrels = {}   # {질문 ID: {문단 ID: 관련도}}
    for row in read_jsonl(DATA / "qrels.jsonl"):
        qrels.setdefault(row["query_id"], {})[row["docid"]] = row["relevance"]

    es = connect()
    results = {}   # {방식 이름: [(질문 ID, 질문, recall, rr, ndcg), …]}
    for name, (match_type, analyzer) in METHODS.items():
        results[name] = [
            (q["query_id"], q["text"], *score(search(es, q["text"], match_type, analyzer), qrels[q["query_id"]]))
            for q in queries
        ]
    es.close()

    print(f"질문 {len(queries)}개 · 정답지 qrels.jsonl · 상위 {TOP_K}건 · 질문별 값의 평균\n")
    print(f"Recall@{TOP_K}  MRR@{TOP_K}  nDCG@{TOP_K}  검색 방식")   # 글자 폭이 다른 한글은 맨 뒤에 둔다
    for name, rows in results.items():
        n = len(rows)
        recall, mrr, ndcg = (sum(row[i] for row in rows) / n for i in (2, 3, 4))
        print(f"{recall:>9.4f}  {mrr:>6.4f}  {ndcg:>7.4f}  {name}")

    # 첫 번째 방식에서 정답을 상위 10건에 하나도 못 가져온 질문 — 실패 원인을 살펴볼 후보
    first = next(iter(results))
    misses = [(qid, text) for qid, text, _, rr, _ in results[first] if rr == 0]
    print(f"\n{first}에서 상위 {TOP_K}건에 정답이 없는 질문: {len(misses)}개")
    for qid, text in misses:
        print(f"  {qid:>4}  {text}")


if __name__ == "__main__":
    main()
