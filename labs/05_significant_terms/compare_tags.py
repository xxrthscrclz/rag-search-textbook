"""5장 실습: 한 그룹의 태그를 terms와 significant_terms로 비교하고, JLH 점수를 손으로 다시 계산한다.

교재 저장소 폴더에서 실행 (먼저 load_idol_data.py로 데이터를 넣는다):
    전경 CORTIS, 배경 전체:
        uv run labs/05_significant_terms/compare_tags.py
    전경 BTS, 배경 전체:
        uv run labs/05_significant_terms/compare_tags.py BTS
    전경 CORTIS, 배경을 CORTIS·BTS 두 그룹으로:
        uv run labs/05_significant_terms/compare_tags.py CORTIS CORTIS BTS

첫 번째 값은 전경(관심 대상) 그룹, 그 뒤의 값들은 배경으로 쓸 그룹입니다.
배경 그룹을 주지 않으면 인덱스 전체가 배경입니다.
"""

import os
import sys
import unicodedata
from urllib.parse import urlparse

from dotenv import load_dotenv
from elasticsearch import AuthenticationException, Elasticsearch, NotFoundError
from elasticsearch import ConnectionError as ESConnectionError

INDEX = "idol_meme_demo_v1"

fg_group = sys.argv[1] if len(sys.argv) > 1 else "CORTIS"
bg_groups = sys.argv[2:]  # 비어 있으면 인덱스 전체가 배경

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


def shown_width(text):
    """한글은 화면에서 두 칸을 차지한다. 화면에 보이는 너비를 센다."""
    return sum(2 if unicodedata.east_asian_width(ch) in "WF" else 1 for ch in text)


def pad(text, width):
    """왼쪽 정렬: 오른쪽을 공백으로 채운다."""
    return text + " " * max(width - shown_width(text), 0)


def rpad(text, width):
    """오른쪽 정렬: 왼쪽을 공백으로 채운다."""
    return " " * max(width - shown_width(text), 0) + text


def jlh(fg_pct, bg_pct):
    """Elasticsearch의 JLH 점수: (전경 비율 - 배경 비율) x (전경 비율 / 배경 비율). 늘지 않았으면 0."""
    if fg_pct == 0 or bg_pct == 0 or fg_pct <= bg_pct:
        return 0.0
    return (fg_pct - bg_pct) * (fg_pct / bg_pct)


fg_query = {"term": {"group": fg_group}}
bg_query = {"terms": {"group": bg_groups}} if bg_groups else {"match_all": {}}

sig = {"field": "tags", "size": 100, "min_doc_count": 1, "jlh": {}}
if bg_groups:
    sig["background_filter"] = bg_query

try:
    # 1) 전경 문서에서 terms와 significant_terms를 함께 구한다
    fg = es.search(
        index=INDEX,
        size=0,
        query=fg_query,
        aggs={"popular": {"terms": {"field": "tags", "size": 100}}, "distinctive": {"significant_terms": sig}},
    )
    # 2) 배경 문서에서 태그마다 문서 수를 센다 (손으로 계산할 재료)
    bg = es.search(index=INDEX, size=0, query=bg_query, aggs={"tags": {"terms": {"field": "tags", "size": 100}}})
except AuthenticationException:
    sys.exit("인증 실패: .env의 ES_USERNAME, ES_PASSWORD를 확인하세요.")
except ESConnectionError:
    sys.exit(f"연결 실패: Elasticsearch가 켜져 있는지, 주소({os.environ['ES_URL']})가 맞는지 확인하세요.")
except NotFoundError:
    sys.exit(f"{INDEX} 인덱스가 없습니다. 먼저 uv run labs/05_significant_terms/load_idol_data.py 를 실행하세요.")

fg_total = fg["hits"]["total"]["value"]
bg_total = bg["hits"]["total"]["value"]
if fg_total == 0:
    sys.exit(f"group이 {fg_group}인 문서가 없습니다. 그룹 이름의 대소문자를 확인하세요 (예: CORTIS, aespa).")

fg_counts = {b["key"]: b["doc_count"] for b in fg["aggregations"]["popular"]["buckets"]}
bg_counts = {b["key"]: b["doc_count"] for b in bg["aggregations"]["tags"]["buckets"]}
es_scores = {b["key"]: b["score"] for b in fg["aggregations"]["distinctive"]["buckets"]}

bg_name = ", ".join(bg_groups) if bg_groups else "인덱스 전체"
print(f"전경: {fg_group} 문서 {fg_total}개 / 배경: {bg_name} 문서 {bg_total}개\n")
print(pad("태그", 8) + rpad("전경", 13) + rpad("배경", 13) + rpad("배수", 8) + rpad("JLH(계산)", 11) + rpad("score(ES)", 11))

for tag, count in fg_counts.items():  # terms 순서 = 전경 문서 수가 많은 순서
    fg_pct = count / fg_total
    bg_pct = bg_counts.get(tag, 0) / bg_total
    ratio = fg_pct / bg_pct if bg_pct else 0
    es_score = f"{es_scores[tag]:.3f}" if tag in es_scores else "-"
    print(
        f"{pad(tag, 8)} {count:>3} ({fg_pct:>6.1%}) {bg_counts.get(tag, 0):>3} ({bg_pct:>6.1%})"
        f" {ratio:>5.2f}배 {jlh(fg_pct, bg_pct):>10.3f} {es_score:>10}"
    )

print("\n'-'는 significant_terms가 돌려주지 않은 태그입니다\n(점수 0: 전경 비율이 배경보다 높지 않음).")
es.close()
