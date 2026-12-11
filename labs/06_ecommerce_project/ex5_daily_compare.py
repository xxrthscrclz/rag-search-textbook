"""6장 연습문제 5-1, 5-2: 일별 주문 건수·금액을 기간 A와 B로 비교하고, 미국 주문의 금액과 비중 변화를 본다.

교재 저장소 폴더에서 실행:
    uv run labs/06_ecommerce_project/ex5_daily_compare.py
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

# 기준일 = 가장 이른 주문일 (UTC)
try:
    first = es.search(index=INDEX, size=0, aggs={"first": {"min": {"field": "order_date", "format": "yyyy-MM-dd"}}})
except AuthenticationException:
    sys.exit("인증 실패: .env의 ES_USERNAME, ES_PASSWORD를 확인하세요.")
except ESConnectionError:
    sys.exit(f"연결 실패: Elasticsearch가 켜져 있는지, 주소({os.environ['ES_URL']})가 맞는지 확인하세요.")
base = date.fromisoformat(first["aggregations"]["first"]["value_as_string"])


def daily(start, days, extra_aggs=None):
    """start부터 days일 동안의 일별 버킷과 기간 전체 합계를 돌려준다. 주문이 없는 날도 0으로 나온다."""
    end = start + timedelta(days=days)
    sub = {"amount": {"sum": {"field": "taxful_total_price"}}}
    sub.update(extra_aggs or {})
    resp = es.search(
        index=INDEX,
        size=0,
        query={"range": {"order_date": {"gte": start.isoformat(), "lt": end.isoformat(), "time_zone": "UTC"}}},
        aggs={
            "per_day": {
                "date_histogram": {
                    "field": "order_date",
                    "calendar_interval": "day",
                    "time_zone": "UTC",
                    "format": "yyyy-MM-dd",
                    "min_doc_count": 0,  # 주문이 없는 날도 버킷을 만든다
                    "extended_bounds": {  # 처음·끝 날짜에 주문이 없어도 그날까지 버킷을 만든다
                        "min": start.isoformat(),
                        "max": (end - timedelta(days=1)).isoformat(),
                    },
                },
                "aggs": sub,
            },
            "total_amount": {"sum": {"field": "taxful_total_price"}},
        },
    )
    return resp["hits"]["total"]["value"], resp["aggregations"]


# ---- 5-1: 기간 A(기준일부터 7일)와 기간 B(그다음 7일) ----
summary = {}
for name, start in [("A", base), ("B", base + timedelta(days=7))]:
    total_orders, agg = daily(start, 7)
    buckets = agg["per_day"]["buckets"]
    total_amount = agg["total_amount"]["value"]
    print(f"[5-1] 기간 {name}: {start} ~ {start + timedelta(days=7)} (끝 제외)")
    print("  날짜         주문 수    주문금액")
    for b in buckets:
        print(f"  {b['key_as_string']}  {b['doc_count']:>8} {b['amount']['value']:>11,.2f}")
    day_sum = sum(b["amount"]["value"] for b in buckets)
    print(f"  총주문 {total_orders}건, 총주문금액 {total_amount:,.2f}, 일평균 {total_amount / 7:,.2f} (7일로 나눔)")
    print(f"  검증: 버킷 {len(buckets)}개, 일별 합 {day_sum:,.2f} = 기간 합 {total_amount:,.2f} → {abs(day_sum - total_amount) < 0.01}\n")
    summary[name] = total_amount

diff = summary["B"] - summary["A"]
rate = f"{diff / summary['A'] * 100:+.2f}%" if summary["A"] else "계산할 수 없음 (A의 금액이 0)"
print(f"  A 대비 B 금액 증감: {diff:+,.2f}, 증감률: {rate}\n")

# ---- 5-2: 14일 동안 전체 금액과 미국 금액, 미국 비중 ----
us_aggs = {"us": {"filter": {"term": {"geoip.country_iso_code": "US"}}, "aggs": {"amount": {"sum": {"field": "taxful_total_price"}}}}}
_, agg = daily(base, 14, us_aggs)

print("[5-2] 날짜         전체 금액   미국 금액   미국 비중  미국 증감액   비중 증감")
prev = None
found = []
for b in agg["per_day"]["buckets"]:
    total = b["amount"]["value"]
    us = b["us"]["amount"]["value"]
    share = us / total * 100 if total else None  # 전체가 0이면 비중은 빈칸
    us_change = share_change = None
    if prev is not None:  # 첫날은 전일 비교 값을 비운다
        us_change = us - prev["us"]
        if share is not None and prev["share"] is not None:
            share_change = share - prev["share"]
    if us_change is not None and share_change is not None and us_change < 0 and share_change > 0:
        found.append(b["key_as_string"])

    def show(value, fmt, unit, width):
        """값이 없으면 빈칸, 있으면 단위를 붙여 오른쪽 정렬한다."""
        return " " * width if value is None else f"{format(value, fmt)}{unit}".rjust(width)

    print(
        f"      {b['key_as_string']} {total:>11,.2f} {us:>11,.2f} {show(share, '.2f', '%', 10)}"
        f" {show(us_change, '+,.2f', '', 12)} {show(share_change, '+.2f', '%p', 10)}"
    )
    prev = {"us": us, "share": share}

print(f"\n  미국 금액은 줄었는데 비중은 늘어난 날: {len(found)}건 {found}")

es.close()
