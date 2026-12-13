"""6장 연습문제 3-1, 3-2: 조건을 하나씩 더하며 건수를 세고, 최종 대상을 CSV로 저장한다.
두 조건의 교집합·합집합·차집합 건수도 한 번의 요청(filters 집계)으로 구한다.

교재 저장소 폴더에서 실행:
    uv run labs/06_ecommerce_project/ex3_condition_counts.py

결과 파일: labs/06_ecommerce_project/output/targets_3_1.csv
"""

import csv
import os
import sys
import unicodedata
from datetime import date, timedelta
from pathlib import Path
from urllib.parse import urlparse

from dotenv import load_dotenv
from elasticsearch import AuthenticationException, Elasticsearch
from elasticsearch import ConnectionError as ESConnectionError

INDEX = "kibana_sample_data_ecommerce"
OUTPUT = Path(__file__).with_name("output") / "targets_3_1.csv"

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


def pad(text, width):
    """한글은 화면에서 두 칸을 차지하므로, 화면 너비를 세어 오른쪽을 공백으로 채운다."""
    shown = sum(2 if unicodedata.east_asian_width(ch) in "WF" else 1 for ch in text)
    return text + " " * max(width - shown, 0)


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

# ---- 3-1: 조건을 하나씩 누적 ----
country = {"terms": {"geoip.country_iso_code": ["US", "GB", "DE"]}}
amount = {"range": {"taxful_total_price": {"gte": 100}}}
customer_22 = {"term": {"customer_id": "22"}}

steps = [
    ("공통 분석 기간", {"bool": {"filter": [period]}}),
    ("+ 국가 US, GB, DE", {"bool": {"filter": [period, country]}}),
    ("+ 주문금액 100 이상", {"bool": {"filter": [period, country, amount]}}),
    ("+ 고객 22 제외", {"bool": {"filter": [period, country, amount], "must_not": [customer_22]}}),
]

print("[3-1] 단계 " + pad("조건", 22) + "주문 수")
counts = []
for i, (label, query) in enumerate(steps, 1):
    n = es.count(index=INDEX, query=query)["count"]
    counts.append(n)
    print(f"      {i}   {pad(label, 22)}{n:>6}")
print(f"      단계가 진행될수록 건수가 늘지 않는가: {all(a >= b for a, b in zip(counts, counts[1:]))}")

# 최종 대상 전체를 CSV로 (10,000건 이하이므로 한 번에 가져온다)
final_query = steps[-1][1]
resp = es.search(
    index=INDEX,
    query=final_query,
    size=10000,
    sort=[{"order_id": "asc"}],
    source=["order_id", "customer_id", "geoip.country_iso_code", "taxful_total_price"],
)
OUTPUT.parent.mkdir(exist_ok=True)
with OUTPUT.open("w", newline="", encoding="utf-8-sig") as f:  # utf-8-sig: 엑셀에서 한글이 깨지지 않게
    writer = csv.writer(f)
    writer.writerow(["주문번호", "고객 ID", "국가", "금액"])
    for hit in resp["hits"]["hits"]:
        s = hit["_source"]
        writer.writerow(
            [s["order_id"], s["customer_id"], s["geoip"]["country_iso_code"], s["taxful_total_price"]]
        )

with OUTPUT.open(encoding="utf-8-sig") as f:
    rows = sum(1 for _ in csv.reader(f)) - 1  # 머리글 한 줄 제외
print(
    f"      CSV 저장: output/{OUTPUT.name}, {rows}행"
    f" (마지막 단계 {counts[-1]}건과 같은가: {rows == counts[-1]})\n"
)

# ---- 3-2: 여섯 가지 대상을 filters 집계 한 번으로 ----
big = {"range": {"taxful_total_price": {"gte": 100}}}
many = {"range": {"total_quantity": {"gte": 3}}}
targets = {
    "1 금액 100 이상": big,
    "2 수량 3 이상": many,
    "3 금액 100 이상 그리고 수량 3 이상": {"bool": {"filter": [big, many]}},
    "4 금액 100 이상 또는 수량 3 이상": {"bool": {"should": [big, many], "minimum_should_match": 1}},
    "5 금액 100 이상, 수량 3 미만": {"bool": {"filter": [big], "must_not": [many]}},
    "6 수량 3 이상, 금액 100 미만": {"bool": {"filter": [many], "must_not": [big]}},
}
resp = es.search(
    index=INDEX,
    size=0,
    query=period,
    aggs={"targets": {"filters": {"filters": targets}}},
)
buckets = resp["aggregations"]["targets"]["buckets"]
print("[3-2] " + pad("대상", 36) + "주문 수")
for name in targets:
    print(f"      {pad(name, 36)}{buckets[name]['doc_count']:>6}")

n = {name[0]: b["doc_count"] for name, b in buckets.items()}
print(
    f"      4번 = 3번 + 5번 + 6번: {n['4']} = {n['3']} + {n['5']} + {n['6']}"
    f" → {n['4'] == n['3'] + n['5'] + n['6']}"
)

es.close()
