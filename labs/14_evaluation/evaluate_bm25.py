"""14장 실습: 질문 하나를 BM25로 검색하고, 정답지로 순위와 평가 지표를 계산한다.

교재 저장소 폴더에서 실행:
    원본 판정(qrels.tsv)으로 채점:
        uv run labs/14_evaluation/evaluate_bm25.py --qrels data/miracl-ko-small/qrels.tsv
    교재 정답지(qrels.jsonl)로 채점:
        uv run labs/14_evaluation/evaluate_bm25.py
    동의어 검색을 교재 정답지로 채점:
        uv run labs/14_evaluation/evaluate_bm25.py --analyzer korean_search_synonyms
"""

import argparse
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


def read_question(query_id):
    """queries.jsonl에서 질문 문장을 찾는다."""
    with (DATA / "queries.jsonl").open(encoding="utf-8") as file:
        for line in file:
            row = json.loads(line)
            if row["query_id"] == query_id:
                return row["text"]
    sys.exit(f"queries.jsonl에 질문 {query_id}가 없습니다.")


def read_judgments(path, query_id):
    """정답지에서 이 질문의 판정만 {문단 ID: 관련도}로 모은다. JSONL과 TREC 형식(.tsv)을 읽는다."""
    judgments = {}
    with path.open(encoding="utf-8") as file:
        for line in file:
            if not line.strip():
                continue
            if path.suffix == ".tsv":   # TREC 형식: 질문ID  Q0  문단ID  관련도
                qid, _, docid, relevance = line.split()
            else:                       # JSONL 형식: {"query_id": …, "docid": …, "relevance": …}
                row = json.loads(line)
                qid, docid, relevance = row["query_id"], row["docid"], row["relevance"]
            if qid == query_id:
                judgments[docid] = int(relevance)
    return judgments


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


def search(es, question, analyzer):
    """13장 실습 2절의 제목·본문 검색과 같은 요청을 보내 상위 10건을 받는다."""
    body = {
        "size": TOP_K,
        "_source": ["title"],
        "query": {
            "multi_match": {
                "query": question,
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
    return response["hits"]["hits"]


def dcg(grades):
    """순위 r의 관련도를 log2(r + 1)로 나눠 더한다."""
    return sum(grade / log2(rank + 1) for rank, grade in enumerate(grades, start=1))


def dcg_formula(grades):
    """DCG 계산식을 글자로 보여 준다. 관련도가 0인 자리는 더해도 0이므로 뺀다."""
    terms = [f"{grade}/log2({rank + 1})" for rank, grade in enumerate(grades, start=1) if grade]
    return " + ".join(terms) or "0"


def main():
    parser = argparse.ArgumentParser(description="질문 하나의 BM25 검색 결과를 정답지로 채점한다")
    parser.add_argument("--query-id", default="1192", help="queries.jsonl의 질문 ID (기본 1192)")
    parser.add_argument("--analyzer", default="korean_text",
                        choices=["korean_text", "korean_search_synonyms"], help="검색 분석기")
    parser.add_argument("--qrels", type=Path, default=DATA / "qrels.jsonl", help="정답지 파일 (.jsonl 또는 .tsv)")
    args = parser.parse_args()

    question = read_question(args.query_id)
    judgments = read_judgments(args.qrels, args.query_id)
    es = connect()
    hits = search(es, question, args.analyzer)
    es.close()

    print(f"질문 {args.query_id} | {question}")
    print(f"정답지 {args.qrels.name} · 분석기 {args.analyzer} · 상위 {TOP_K}건\n")
    print("순위  문단 ID       점수   판정  제목")
    for rank, hit in enumerate(hits, start=1):
        label = judgments.get(hit["_id"], "-")   # 정답지에 없는 문단은 미판정(-)
        print(f"{rank:>4}  {hit['_id']:<11} {hit['_score']:>7.4f}  {label:>3}   {hit['_source']['title']}")
    print("판정: 1 관련 · 0 관련 없음 · - 정답지에 없음(미판정)\n")

    # 평가: 미판정 문단은 관련 없음(0)으로 친다
    ranked_ids = [hit["_id"] for hit in hits]
    grades = [judgments.get(docid, 0) for docid in ranked_ids]
    relevant_ranks = [rank for rank, grade in enumerate(grades, start=1) if grade >= 1]
    relevant_total = sum(grade >= 1 for grade in judgments.values())
    if not relevant_total:
        sys.exit("정답지에 이 질문의 관련 문단(관련도 1 이상)이 없어 지표를 계산할 수 없습니다.")

    first = relevant_ranks[0] if relevant_ranks else None
    recall = len(relevant_ranks) / relevant_total
    rr = 1 / first if first else 0.0
    ideal = sorted(judgments.values(), reverse=True)[:TOP_K]   # 정답지 기준으로 가장 좋은 순서
    dcg_value, idcg_value = dcg(grades), dcg(ideal)
    ndcg = dcg_value / idcg_value

    print(f"첫 정답 순위 | {f'{first}위 ({ranked_ids[first - 1]})' if first else f'상위 {TOP_K}건에 없음'}")
    print(f"Recall@{TOP_K}    | {len(relevant_ranks)}/{relevant_total} = {recall:.4f}")
    print(f"RR@{TOP_K}        | {f'1/{first}' if first else '0'} = {rr:.4f}")
    print(f"DCG@{TOP_K}       | {dcg_formula(grades)} = {dcg_value:.4f}")
    print(f"IDCG@{TOP_K}      | {dcg_formula(ideal)} = {idcg_value:.4f}")
    print(f"nDCG@{TOP_K}      | {dcg_value:.4f} / {idcg_value:.4f} = {ndcg:.4f}")


if __name__ == "__main__":
    main()
