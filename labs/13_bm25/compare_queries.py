"""13장 실습: 같은 질문을 네 가지 BM25 검색으로 보내, 근거 문단의 순위를 비교한다.

교재 저장소 폴더에서 실행:
    uv run labs/13_bm25/compare_queries.py
다른 질문은 위 명령 뒤에 옵션을 한 줄로 이어 붙인다 (13장 실습 8절):
    --question "불교는 누가 창건했나요?" --target "426#4" --boost-word 창건
"""

import argparse
import os
import sys
from urllib.parse import urlparse

from dotenv import load_dotenv
from elasticsearch import AuthenticationException, BadRequestError, Elasticsearch, NotFoundError
from elasticsearch import ConnectionError as ESConnectionError

INDEX = "rag-miracl-ko-bm25"
TOP_K = 10

parser = argparse.ArgumentParser(description="BM25 검색 방식별로 근거 문단의 순위를 비교한다")
parser.add_argument("--question", default="혼다 미나코의 출생 병원은 어디인가요?", help="검색할 질문")
parser.add_argument("--target", default="64649#3", help="순위를 확인할 근거 문단 ID")
parser.add_argument("--boost-word", default="병원", help="bool.should로 가산점을 줄 낱말")
args = parser.parse_args()


def multi_match(analyzer, match_type="best_fields"):
    """제목과 본문을 함께 찾는 multi_match 쿼리 (13장 2·5·6절의 요청 본문)"""
    return {
        "multi_match": {
            "query": args.question,
            "type": match_type,
            "fields": ["title", "text"],
            "analyzer": analyzer,
        }
    }


# 검색 방식 이름 → 쿼리
QUERIES = {
    "multi_match, korean_text": multi_match("korean_text"),
    "multi_match, 동의어": multi_match("korean_search_synonyms"),
    "bool.should 가산점, 동의어": {
        "bool": {
            "must": multi_match("korean_search_synonyms"),
            "should": {
                "match": {"text": {"query": args.boost_word, "analyzer": "korean_search_synonyms"}},
            },
        }
    },
    "cross_fields, 동의어": multi_match("korean_search_synonyms", "cross_fields"),
}

load_dotenv()  # .env 파일의 값을 환경 변수로 읽어 온다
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

print(f"질문 | {args.question}")
print(f"근거 문단 {args.target} · bool.should 낱말 「{args.boost_word}」 · 상위 {TOP_K}건\n")
print("순위    _score  1위 문단     검색 방식")   # 글자 폭이 제각각인 이름은 맨 뒤에 둔다
for name, query in QUERIES.items():
    try:
        response = es.search(index=INDEX, body={"size": TOP_K, "_source": False, "query": query})
    except NotFoundError:
        sys.exit(f"인덱스 {INDEX}가 없습니다. 12장 실습으로 먼저 색인하세요.")
    except BadRequestError as e:
        if e.error == "index_closed_exception":   # e.error: 응답의 오류 종류(error.type)
            sys.exit(f"인덱스 {INDEX}가 닫혀 있습니다. Kibana에서 POST /{INDEX}/_open을 실행하세요.")
        sys.exit("검색 분석기 korean_search_synonyms가 없습니다. 13장 실습 4절에서 먼저 추가하세요.")
    hits = response["hits"]["hits"]
    found = [(rank, hit["_score"]) for rank, hit in enumerate(hits, start=1) if hit["_id"] == args.target]
    rank, score = found[0] if found else (None, None)
    rank_text = f"{rank:>2}위" if rank else "없음"   # 없음: 상위 10건 안에 없다
    score_text = f"{score:.4f}" if score else "-"
    top_id = hits[0]["_id"] if hits else "-"
    print(f"{rank_text}  {score_text:>8}  {top_id:<11}  {name}")

es.close()
