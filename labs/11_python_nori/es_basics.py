"""11장 실습: Kibana Dev Tools에서 보낸 검색 요청을 Python으로 똑같이 보낸다.

교재 저장소 폴더에서 실행:
    uv run labs/11_python_nori/es_basics.py
"""

import os
import sys
from pprint import pprint
from urllib.parse import urlparse

from dotenv import load_dotenv
from elasticsearch import AuthenticationException, Elasticsearch, NotFoundError
from elasticsearch import ConnectionError as ESConnectionError

INDEX = "kibana_sample_data_ecommerce"   # Kibana 샘플 데이터의 주문 인덱스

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
    total = es.count(index=INDEX)["count"]   # GET /kibana_sample_data_ecommerce/_count
except AuthenticationException:
    sys.exit("인증 실패: .env의 ES_USERNAME, ES_PASSWORD를 확인하세요.")
except ESConnectionError:
    sys.exit(f"연결 실패: Elasticsearch가 켜져 있는지, 주소({os.environ['ES_URL']})가 맞는지 확인하세요.")
except NotFoundError:
    sys.exit(f"{INDEX} 인덱스가 없습니다. 11장 실습 1절을 보고 Kibana 샘플 데이터를 넣으세요.")
print(f"{INDEX}의 문서 수: {total}건\n")

# Kibana에서 보낸 GET /kibana_sample_data_ecommerce/_search 의 본문을 그대로 옮긴 딕셔너리
body = {
    "size": 3,
    "_source": ["order_id", "category"],
    "query": {
        "match": {"category": "Clothing"},
    },
}
response = es.search(index=INDEX, body=body)

print("검색된 문서 수:", response["hits"]["total"]["value"])
hits = response["hits"]["hits"]
for hit in hits:
    pprint(hit)

# 첫 번째 결과의 _id로 문서 하나를 다시 읽는다 (GET /kibana_sample_data_ecommerce/_doc/문서ID)
if hits:
    first_id = hits[0]["_id"]
    doc = es.get(index=INDEX, id=first_id, source_includes=["order_id", "category"])
    print(f"\n조회 대상 _id: {first_id}")
    pprint(doc["_source"])

es.close()
