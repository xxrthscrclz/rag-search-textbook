"""2장 실습: 같은 문서에 match 쿼리와 term 쿼리를 보내 검색 건수를 비교한다.

교재 저장소 폴더에서 실행:
    uv run labs/02_index_search/term_vs_match.py
"""

import os
import sys
from urllib.parse import urlparse

from dotenv import load_dotenv
from elasticsearch import AuthenticationException, Elasticsearch
from elasticsearch import ConnectionError as ESConnectionError

INDEX = "term_match_index"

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

try:
    # Dev Tools의 DELETE term_match_index?ignore_unavailable=true 와 같다
    es.indices.delete(index=INDEX, ignore_unavailable=True)
except AuthenticationException:
    sys.exit("인증 실패: .env의 ES_USERNAME, ES_PASSWORD를 확인하세요.")
except ESConnectionError:
    sys.exit(f"연결 실패: Elasticsearch가 켜져 있는지, 주소({os.environ['ES_URL']})가 맞는지 확인하세요.")

# 문서를 넣고 바로 검색할 수 있도록 refresh=True 로 저장한다
es.index(index=INDEX, id="1", document={"contents": "beautiful day"}, refresh=True)
print(f"{INDEX}에 문서 1건 저장: contents = \"beautiful day\"\n")

# (쿼리 종류, 필드, 검색어)
tests = [
    ("match", "contents", "beautiful day"),
    ("match", "contents", "Day"),
    ("term", "contents", "day"),
    ("term", "contents", "Day"),
    ("term", "contents", "beautiful day"),
    ("term", "contents.keyword", "beautiful day"),
    ("term", "contents.keyword", "day"),
]

print("쿼리   필드              검색어           건수")  # 한글은 두 칸 너비라 직접 맞춘다
for kind, field, text in tests:
    resp = es.search(index=INDEX, query={kind: {field: text}})
    hits = resp["hits"]["total"]["value"]
    print(f"{kind:<6} {field:<17} {text!r:<16} {hits}")

es.close()
