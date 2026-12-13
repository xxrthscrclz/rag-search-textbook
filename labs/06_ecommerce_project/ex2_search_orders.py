"""6장 연습문제 2-1, 2-2: 여러 조건으로 주문을 찾고, 두 검색의 결과 집합을 비교한다.

교재 저장소 폴더에서 실행:
    uv run labs/06_ecommerce_project/ex2_search_orders.py
"""

import os
import sys
from datetime import date, timedelta
from urllib.parse import urlparse

from dotenv import load_dotenv
from elasticsearch import AuthenticationException, Elasticsearch
from elasticsearch import ConnectionError as ESConnectionError

INDEX = "kibana_sample_data_ecommerce"

load_dotenv()  # .env 파일의 값을 환경 변수로 읽어 온다

if not os.environ.get("ES_PASSWORD"):
    sys.exit(".env 파일이 없거나 ES_PASSWORD가 비어 있습니다. 교재 1장 11절을 보고 .env를 만드세요.")

# 아래에서 인증서 검증을 끄므로, 내 컴퓨터(localhost)의 Elasticsearch에만 접속한다
if urlparse(os.environ["ES_URL"]).hostname not in ("localhost", "127.0.0.1"):
    sys.exit("이 실습 코드는 인증서 검증을 끄므로 내 컴퓨터(localhost)에만 접속합니다. .env의 ES_URL을 확인하세요.")

es = Elasticsearch(
    os.environ["ES_URL"],
    basic_auth=(os.environ["ES_USERNAME"], os.environ["ES_PASSWORD"]),
    verify_certs=False,   # 실습용: 내 컴퓨터의 자체 서명 인증서라 검증을 끈다
    ssl_show_warn=False,  # 그에 따른 경고도 숨긴다
)

# 공통 분석 기간: 가장 이른 주문일(기준일) 00:00부터 14일 뒤 00:00까지 (UTC, 끝은 제외)
try:
    first = es.search(index=INDEX, size=0, aggs={"first": {"min": {"field": "order_date", "format": "yyyy-MM-dd"}}})
except AuthenticationException:
    sys.exit("인증 실패: .env의 ES_USERNAME, ES_PASSWORD를 확인하세요.")
except ESConnectionError:
    sys.exit(f"연결 실패: Elasticsearch가 켜져 있는지, 주소({os.environ['ES_URL']})가 맞는지 확인하세요.")
base = date.fromisoformat(first["aggregations"]["first"]["value_as_string"])
start, end = base.isoformat(), (base + timedelta(days=14)).isoformat()
period = {"range": {"order_date": {"gte": start, "lt": end, "time_zone": "UTC"}}}
print(f"공통 분석 기간: {start} 00:00 ~ {end} 00:00 (UTC, 끝 제외)\n")

# 2-1과 2-2가 함께 쓰는 거르기 조건 (점수와 상관없으므로 filter에 둔다)
common_filters = [
    period,
    {"term": {"geoip.country_iso_code": "US"}},
    {"range": {"taxful_total_price": {"gte": 50, "lt": 200}}},
]

# 2-1: 상품명에 basic과 shirt가 모두 있는 주문
query_and = {
    "bool": {
        "filter": common_filters,
        "must": [{"match": {"products.product_name": {"query": "basic shirt", "operator": "and"}}}],
    }
}

# 2-2: basic 또는 shirt. 맞는 should 조건이 많을수록 점수가 더해진다. _name으로 어느 조건이 맞았는지 표시
query_or = {
    "bool": {
        "filter": common_filters,
        "should": [
            {"match": {"products.product_name": {"query": "basic", "_name": "basic"}}},
            {"match": {"products.product_name": {"query": "shirt", "_name": "shirt"}}},
        ],
        "minimum_should_match": 1,
    }
}


def names(src):
    """상품명 목록을 한 줄로 줄인다."""
    return " / ".join(p["product_name"].strip() for p in src["products"])


def all_order_ids(query):
    """조건에 맞는 주문번호 전체를 집합으로 돌려준다 (상위 10건이 아니라 전부)."""
    resp = es.search(index=INDEX, query=query, size=10000, source=["order_id"], track_total_hits=True)
    if resp["hits"]["total"]["value"] > 10000:
        sys.exit("10,000건이 넘어 한 번에 가져올 수 없습니다. 6-1의 search_after를 쓰세요.")
    return {str(hit["_source"]["order_id"]) for hit in resp["hits"]["hits"]}


# ---- 2-1 ----
resp = es.search(
    index=INDEX,
    query=query_and,
    size=10,
    sort=[{"taxful_total_price": "desc"}, {"order_id": "asc"}],  # 금액 큰 순, 같으면 주문번호 순
    source=["order_id", "geoip.country_iso_code", "order_date", "taxful_total_price", "products.product_name"],
    track_total_hits=True,
)
print(f"[2-1] basic과 shirt 모두: 전체 {resp['hits']['total']['value']}건 중 상위 {len(resp['hits']['hits'])}건")
for hit in resp["hits"]["hits"]:
    s = hit["_source"]
    print(f"  {s['order_id']}  {s['geoip']['country_iso_code']}  {s['order_date'][:19]}  {s['taxful_total_price']:>7}  {names(s)}")

# ---- 2-2 ----
resp = es.search(index=INDEX, query=query_or, size=10, source=["order_id", "products.product_name"], track_total_hits=True)
print(f"\n[2-2] basic 또는 shirt: 전체 {resp['hits']['total']['value']}건 중 점수 상위 {len(resp['hits']['hits'])}건")
for hit in resp["hits"]["hits"]:
    s = hit["_source"]
    matched = hit.get("matched_queries", [])
    print(f"  {s['order_id']}  점수 {hit['_score']:.4f}  일치 {len(matched)}개 {sorted(matched)}  {names(s)}")

# ---- 두 결과 집합 비교 ----
set_and = all_order_ids(query_and)
set_or = all_order_ids(query_or)
print(f"\n2-1 전체 {len(set_and)}건, 2-2 전체 {len(set_or)}건")
print(f"공통 주문 {len(set_and & set_or)}건, 2-2에서 새로 추가된 주문 {len(set_or - set_and)}건")
print(f"2-1에만 있는 주문 {len(set_and - set_or)}건 (0이어야 한다: 2-1의 주문은 모두 2-2 조건에도 맞으므로)")

es.close()
