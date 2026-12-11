"""6장 연습문제 6-1: 조건에 맞는 주문 전체를 100건씩 나눠 가져와 orders.jsonl로 저장하고 검증한다.

교재 저장소 폴더에서 실행:
    uv run labs/06_ecommerce_project/ex6_export_orders.py

결과 파일: labs/06_ecommerce_project/output/orders.jsonl (한 줄에 주문 하나, 원본 _source 그대로)
"""

import json
import os
import sys
from collections import Counter
from datetime import date, timedelta
from pathlib import Path
from urllib.parse import urlparse

from dotenv import load_dotenv
from elasticsearch import AuthenticationException, Elasticsearch
from elasticsearch import ConnectionError as ESConnectionError

INDEX = "kibana_sample_data_ecommerce"
OUTPUT = Path(__file__).with_name("output") / "orders.jsonl"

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
query = {
    "bool": {
        "filter": [
            {"range": {"order_date": {"gte": start, "lt": end, "time_zone": "UTC"}}},
            {"term": {"geoip.country_iso_code": "US"}},
        ]
    }
}
print(f"조건: {start} 00:00 ~ {end} 00:00 (UTC, 끝 제외), 국가 US")

# ---- 1) Elasticsearch 집계: 비교할 기준값 ----
runtime = {  # _source(원본 JSON)의 금액을 double로 읽는 런타임 필드: 색인된 half_float 값과 비교용
    "price_exact": {"type": "double", "script": "emit(((Number) params._source.taxful_total_price).doubleValue())"}
}
check = es.search(
    index=INDEX,
    size=0,
    query=query,
    runtime_mappings=runtime,
    track_total_hits=True,
    aggs={
        "sum_indexed": {"sum": {"field": "taxful_total_price"}},  # 색인된 값(half_float)으로 합계
        "sum_exact": {"sum": {"field": "price_exact"}},           # 원본 값(double)으로 합계
    },
)
es_count = check["hits"]["total"]["value"]
es_sum_indexed = check["aggregations"]["sum_indexed"]["value"]
es_sum_exact = check["aggregations"]["sum_exact"]["value"]

# ---- 2) PIT + search_after로 페이지를 나눠 모두 가져와 파일에 쓰기 ----
page_size = 100 if es_count > 100 else 10  # 100건 이하면 10건씩 나눠 여러 페이지를 연습
pit = es.open_point_in_time(index=INDEX, keep_alive="1m")  # 지금 시점의 데이터를 고정
pit_id = pit["id"]
OUTPUT.parent.mkdir(exist_ok=True)
pages = 0
search_after = None
try:
    with OUTPUT.open("w", encoding="utf-8") as f:
        while True:
            resp = es.search(
                pit={"id": pit_id, "keep_alive": "1m"},  # PIT를 쓰면 index를 따로 주지 않는다
                query=query,
                size=page_size,
                sort=[{"order_id": "asc"}],              # 겹치지 않는 값으로 정렬해야 다음 페이지가 정확하다
                search_after=search_after,
            )
            hits = resp["hits"]["hits"]
            if not hits:
                break
            pages += 1
            for hit in hits:
                f.write(json.dumps(hit["_source"], ensure_ascii=False) + "\n")
            search_after = hits[-1]["sort"]  # 마지막 문서의 정렬 값 = 다음 페이지의 시작점
            pit_id = resp.get("pit_id", pit_id)  # 응답이 새 PIT ID를 줄 수 있다
            print(f"  페이지 {pages}: {len(hits)}건, 다음 시작점 {search_after}")
finally:
    es.close_point_in_time(id=pit_id)  # 다 쓴 PIT는 닫아 서버 자원을 돌려준다

# ---- 3) 파일을 다시 읽어 검증 ----
with OUTPUT.open(encoding="utf-8") as f:
    orders = [json.loads(line) for line in f]

ids = Counter(str(o["order_id"]) for o in orders)
dups = [i for i, n in ids.items() if n > 1]
file_sum = sum(o["taxful_total_price"] for o in orders)

print(f"\n파일: output/{OUTPUT.name}, {pages}페이지, {len(orders)}줄")
print(f"고유 주문번호 {len(ids)}개, 중복 주문번호 {len(dups)}개 {dups[:5]}")
print("\n검증 항목      " + "Elasticsearch 집계".rjust(20) + "파일에서 계산".rjust(10) + "차이".rjust(5))
print(f"주문 건수       {es_count:>18} {len(orders):>15} {len(orders) - es_count:>6}")
print(f"금액 (색인 값)  {es_sum_indexed:>18,.2f} {file_sum:>15,.2f} {file_sum - es_sum_indexed:>+6.2f}")
print(f"금액 (원본 값)  {es_sum_exact:>18,.2f} {file_sum:>15,.2f} {file_sum - es_sum_exact:>+6.2f}")
print(f"\n원본 값 기준 금액 차이가 0.01 이하인가: {abs(file_sum - es_sum_exact) <= 0.01}")
print(f"색인 값 기준 금액 차이가 0.01 이하인가: {abs(file_sum - es_sum_indexed) <= 0.01}  (half_float 반올림 때문)")

es.close()
