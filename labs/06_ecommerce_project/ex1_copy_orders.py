"""6장 연습문제 1-1: 샘플 주문 10건을 orders-001, orders-002에 복사한다.

교재 저장소 폴더에서 실행 (먼저 Dev Tools에서 orders-template과 두 인덱스를 만든다):
    uv run labs/06_ecommerce_project/ex1_copy_orders.py

- 주문번호(order_id)가 작은 순서로 10건을 고른다 (누가 실행해도 같은 10건).
- 문서의 _id는 order_id로 정한다. 다시 실행해도 같은 _id를 덮어쓰므로 10건 그대로다.
"""

import os
import sys
from urllib.parse import urlparse

from dotenv import load_dotenv
from elasticsearch import AuthenticationException, Elasticsearch
from elasticsearch import ConnectionError as ESConnectionError

SOURCE = "kibana_sample_data_ecommerce"
TARGETS = ["orders-001", "orders-002"]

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

# 0) 두 인덱스가 템플릿으로 먼저 만들어져 있어야 한다
try:
    for index in TARGETS:
        if not es.indices.exists(index=index):
            sys.exit(f"{index} 인덱스가 없습니다. Dev Tools에서 orders-template을 등록하고 PUT {index}로 먼저 만드세요.")
except AuthenticationException:
    sys.exit("인증 실패: .env의 ES_USERNAME, ES_PASSWORD를 확인하세요.")
except ESConnectionError:
    sys.exit(f"연결 실패: Elasticsearch가 켜져 있는지, 주소({os.environ['ES_URL']})가 맞는지 확인하세요.")

# 1) 원본에서 주문 10건 조회 (4번)
resp = es.search(index=SOURCE, size=10, sort=[{"order_id": "asc"}])
orders = [hit["_source"] for hit in resp["hits"]["hits"]]
print(f"원본에서 주문 {len(orders)}건을 읽었습니다: {[o['order_id'] for o in orders]}")

# 2) _source 전체를 두 인덱스에 벌크로 넣기 (5번). 동작 줄 + 문서 줄을 번갈아 쌓는다
operations = []
for index in TARGETS:
    for order in orders:
        operations.append({"index": {"_index": index, "_id": str(order["order_id"])}})
        operations.append(order)

result = es.bulk(operations=operations, refresh="wait_for")
print(f"벌크 요청: 동작 {len(result['items'])}개, errors={result['errors']}")
if result["errors"]:
    first = next(item for item in result["items"] if "error" in item["index"])
    sys.exit(f"일부 문서가 들어가지 않았습니다: {first['index']['error']}")

# 3) 인덱스마다 10건인지 확인 (6번)
for index in TARGETS:
    print(f"{index}: {es.count(index=index)['count']}건")

# 7번에서 쓸 주문: 첫 번째 주문의 번호와 금액
pick = orders[0]
print(f"\n7번에서 고를 주문 예: order_id={pick['order_id']}, taxful_total_price={pick['taxful_total_price']}")

es.close()
