"""6장 연습문제 4-1, 4-2: 국가별 주문 건수·금액 합계·평균을 구하고, 두 가지 순위를 비교한다.

교재 저장소 폴더에서 실행:
    uv run labs/06_ecommerce_project/ex4_country_rank.py
"""

import os
import sys
import unicodedata
from datetime import date, timedelta
from urllib.parse import urlparse

from dotenv import load_dotenv
from elasticsearch import AuthenticationException, Elasticsearch
from elasticsearch import ConnectionError as ESConnectionError

INDEX = "kibana_sample_data_ecommerce"
TOP = 5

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


def rpad(text, width):
    """오른쪽 정렬. 한글은 화면에서 두 칸을 차지하므로 화면 너비로 센다."""
    shown = sum(2 if unicodedata.east_asian_width(ch) in "WF" else 1 for ch in text)
    return " " * max(width - shown, 0) + text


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

# 국가 버킷을 모두 받는다 (size를 국가 수보다 넉넉히). 정렬: 평균 큰 순, 같으면 국가 코드 순
resp = es.search(
    index=INDEX,
    size=0,
    query=period,
    aggs={
        "by_country": {
            "terms": {
                "field": "geoip.country_iso_code",
                "size": 100,
                "order": [{"avg_price": "desc"}, {"_key": "asc"}],
            },
            "aggs": {
                "sum_price": {"sum": {"field": "taxful_total_price"}},
                "avg_price": {"avg": {"field": "taxful_total_price"}},
            },
        }
    },
)
agg = resp["aggregations"]["by_country"]
print(f"국가 버킷 {len(agg['buckets'])}개, "
      f"빠진 문서(sum_other_doc_count) {agg['sum_other_doc_count']}건 → "
      f"모든 국가를 받았는가: {agg['sum_other_doc_count'] == 0}")

rows = [
    {"country": b["key"], "count": b["doc_count"], "sum": b["sum_price"]["value"], "avg": b["avg_price"]["value"]}
    for b in agg["buckets"]
]

# ---- 4-1: 평균 주문금액 상위 5개 (Elasticsearch가 이미 정렬해 줌) ----
print("\n[4-1] 평균 주문금액 상위 국가")
print("  국가" + rpad("주문 건수", 10) + rpad("주문금액 합계", 15) + rpad("평균 주문금액", 15))
for r in rows[:TOP]:
    print(f"  {r['country']:<4} {r['count']:>9} {r['sum']:>14,.2f} {r['avg']:>14.2f}")

# ---- 4-2: 건수 순위와 금액 순위 (Python으로 정렬·비교) ----
by_count = sorted(rows, key=lambda r: (-r["count"], r["country"]))[:TOP]  # 건수 큰 순, 같으면 국가 코드 순
by_sum = sorted(rows, key=lambda r: (-r["sum"], r["country"]))[:TOP]      # 금액 큰 순, 같으면 국가 코드 순
rank_count = {r["country"]: i for i, r in enumerate(by_count, 1)}
rank_sum = {r["country"]: i for i, r in enumerate(by_sum, 1)}

print("\n[4-2] 국가" + rpad("주문 건수", 10) + rpad("주문금액 합계", 15) + rpad("건수 순위", 10) + rpad("금액 순위", 10) + rpad("평균 주문금액", 15))
listed = sorted(set(rank_count) | set(rank_sum), key=lambda c: (rank_count.get(c, 99), rank_sum.get(c, 99), c))
info = {r["country"]: r for r in rows}
for c in listed:
    r = info[c]
    print(
        f"      {c:<4} {r['count']:>9} {r['sum']:>14,.2f} {str(rank_count.get(c, '')):>9}"
        f" {str(rank_sum.get(c, '')):>9} {r['avg']:>14.2f}"
    )

both = set(rank_count) & set(rank_sum)
print(f"\n  공통 국가: {sorted(both)}")
print(f"  건수 상위에만: {sorted(set(rank_count) - both)}")
print(f"  금액 상위에만: {sorted(set(rank_sum) - both)}")
if set(rank_count) == set(rank_sum):
    same_order = [r["country"] for r in by_count] == [r["country"] for r in by_sum]
    print(f"  두 목록의 국가가 같습니다. 순서도 같은가: {same_order}")
moved = [c for c in both if rank_count[c] != rank_sum[c]]
print(f"  순위가 다른 국가: {sorted(moved, key=lambda c: rank_count[c])}")

es.close()
