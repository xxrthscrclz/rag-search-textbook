"""5장 실습: 아이돌 밈 게시글 100개를 idol_meme_demo_v1 인덱스에 넣는다.

교재 저장소 폴더에서 실행:
    uv run labs/05_significant_terms/load_idol_data.py

가상 데이터입니다. 실제 팬덤 통계가 아닙니다.
같은 폴더의 idol_meme_bulk.ndjson(벌크 API 형식)을 읽어 그대로 보냅니다.
다시 실행하면 인덱스를 지우고 처음부터 새로 만듭니다.
"""

import os
import sys
from pathlib import Path
from urllib.parse import urlparse

from dotenv import load_dotenv
from elasticsearch import AuthenticationException, Elasticsearch
from elasticsearch import ConnectionError as ESConnectionError

INDEX = "idol_meme_demo_v1"
DATA_FILE = Path(__file__).with_name("idol_meme_bulk.ndjson")  # 이 파일과 같은 폴더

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

# 1) 인덱스를 새로 만든다 (Dev Tools의 PUT idol_meme_demo_v1 과 같다)
try:
    es.indices.delete(index=INDEX, ignore_unavailable=True)
    es.indices.create(
        index=INDEX,
        settings={"number_of_shards": 1, "number_of_replicas": 0},  # 노드 하나라 복제본 없이
        mappings={
            "properties": {
                "group": {"type": "keyword"},  # 그룹 이름: 그대로 비교·집계
                "tags": {"type": "keyword"},   # 태그 배열: 태그 하나가 값 하나
            }
        },
    )
except AuthenticationException:
    sys.exit("인증 실패: .env의 ES_USERNAME, ES_PASSWORD를 확인하세요.")
except ESConnectionError:
    sys.exit(f"연결 실패: Elasticsearch가 켜져 있는지, 주소({os.environ['ES_URL']})가 맞는지 확인하세요.")
print(f"{INDEX} 인덱스를 만들었습니다.")

# 2) 벌크 파일을 그대로 보낸다 (POST idol_meme_demo_v1/_bulk?refresh=wait_for 와 같다)
body = DATA_FILE.read_text(encoding="utf-8")
resp = es.bulk(index=INDEX, operations=body, refresh="wait_for")
if resp["errors"]:
    first = next(item for item in resp["items"] if "error" in item["index"])
    sys.exit(f"일부 문서가 들어가지 않았습니다: {first['index']['error']}")
print(f"벌크 요청: 동작 {len(resp['items'])}개, errors={resp['errors']}")

# 3) 확인: 전체 문서 수와 그룹별 문서 수
total = es.count(index=INDEX)["count"]
groups = es.search(index=INDEX, size=0, aggs={"by_group": {"terms": {"field": "group"}}})
print(f"문서 수: {total}")
for b in groups["aggregations"]["by_group"]["buckets"]:
    print(f"  {b['key']:<10} {b['doc_count']}")

es.close()
