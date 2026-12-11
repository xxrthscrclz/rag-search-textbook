"""4장 실습: 샘플 주문 데이터를 요일별로 집계해 표로 출력한다.

교재 저장소 폴더에서 실행:
    uv run labs/04_aggregations/weekday_report.py
"""

import os
import sys
from urllib.parse import urlparse

from dotenv import load_dotenv
from elasticsearch import AuthenticationException, Elasticsearch, NotFoundError
from elasticsearch import ConnectionError as ESConnectionError

INDEX = "kibana_sample_data_ecommerce"
WEEKDAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]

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

# Dev Tools의 GET kibana_sample_data_ecommerce/_search 본문과 같은 모양
aggs = {
    "by_day": {
        "terms": {"field": "day_of_week", "size": 7},       # 버킷 집계: 요일별로 나누기
        "aggs": {                                            # 버킷마다 메트릭 집계
            "sales": {"sum": {"field": "taxful_total_price"}},
            "avg_order": {"avg": {"field": "taxful_total_price"}},
            "items": {"sum": {"field": "total_quantity"}},
        },
    },
    "all_sales": {"sum": {"field": "taxful_total_price"}},   # 전체 합계 (버킷 밖)
}

try:
    resp = es.search(index=INDEX, size=0, aggs=aggs)
except AuthenticationException:
    sys.exit("인증 실패: .env의 ES_USERNAME, ES_PASSWORD를 확인하세요.")
except ESConnectionError:
    sys.exit(f"연결 실패: Elasticsearch가 켜져 있는지, 주소({os.environ['ES_URL']})가 맞는지 확인하세요.")
except NotFoundError:
    sys.exit(f"{INDEX} 인덱스가 없습니다. 교재 4장 1절을 보고 샘플 데이터를 넣으세요.")

total_orders = resp["hits"]["total"]["value"]
result = resp["aggregations"]
# 응답의 버킷은 주문 수 순서이므로, 요일 이름으로 찾아 월~일 순서로 출력한다
buckets = {b["key"]: b for b in result["by_day"]["buckets"]}

print(f"전체 주문 {total_orders}건, 주문 금액 합계 {result['all_sales']['value']:,.2f}\n")
print("요일        주문 수   금액 합계   평균 금액  판매 수량")
for day in WEEKDAYS:
    b = buckets.get(day)
    if b is None:
        print(f"{day:<10} {0:>7}")
        continue
    print(
        f"{day:<10} {b['doc_count']:>7} {b['sales']['value']:>11,.2f}"
        f" {b['avg_order']['value']:>10.2f} {b['items']['value']:>8.0f}"
    )

check = sum(b["doc_count"] for b in buckets.values())
print(f"\n요일별 주문 수의 합 {check}건 = 전체 주문 {total_orders}건: {check == total_orders}")

es.close()
