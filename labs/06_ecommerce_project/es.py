"""6장 실습: Elasticsearch 접속을 확인하고 샘플 주문을 검색한다.

교재 저장소 폴더에서 실행:
    uv run labs/06_ecommerce_project/es.py

아래 query 값을 바꾸면 다른 검색 조건을 실행할 수 있습니다.
"""

import json
import os
import sys
from urllib.parse import urlparse

from dotenv import load_dotenv
from elasticsearch import AuthenticationException, Elasticsearch
from elasticsearch import ConnectionError as ESConnectionError

INDEX = "kibana_sample_data_ecommerce"

load_dotenv()  # .env 파일의 값을 환경 변수로 읽어 온다 (비밀번호를 코드에 적지 않는다)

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

# 1. 접속 확인
try:
    info = es.info()
except AuthenticationException:
    sys.exit("인증 실패: .env의 ES_USERNAME, ES_PASSWORD를 확인하세요.")
except ESConnectionError:
    sys.exit(f"연결 실패: Elasticsearch가 켜져 있는지, 주소({os.environ['ES_URL']})가 맞는지 확인하세요.")
print("클러스터:", info["cluster_name"])
print("서버 버전:", info["version"]["number"])

# 2. 검색: query를 바꾸면서 연습문제를 풉니다.
query = {"match_all": {}}
response = es.search(
    index=INDEX,
    query=query,
    size=10,                 # 이번 요청으로 가져올 최대 문서 수
    track_total_hits=True,   # 10,000건이 넘어도 전체 건수를 정확히 센다
)

print("조건에 맞는 전체 주문 수:", response["hits"]["total"]["value"])
print("이번에 가져온 주문 수:", len(response["hits"]["hits"]))

# 3. 검색 결과 출력: 한 줄 요약, 그리고 첫 문서는 전체 내용
for hit in response["hits"]["hits"]:
    src = hit["_source"]
    print(
        f"  {src['order_id']}  {src['order_date']}  {src['geoip']['country_iso_code']}"
        f"  {src['taxful_total_price']:>8}  상품 {len(src['products'])}개"
    )

if response["hits"]["hits"]:
    first = response["hits"]["hits"][0]
    print("\n첫 문서 ID:", first["_id"])
    print(json.dumps(first["_source"], ensure_ascii=False, indent=2))

es.close()
