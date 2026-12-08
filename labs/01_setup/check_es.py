"""1장 실습: Python에서 Elasticsearch에 접속해 서버 정보를 읽는다.

교재 저장소 폴더에서 실행:
    uv run labs/01_setup/check_es.py
"""

import os
import sys

from dotenv import load_dotenv
from elasticsearch import AuthenticationException, Elasticsearch
from elasticsearch import ConnectionError as ESConnectionError

load_dotenv()  # .env 파일의 값을 환경 변수로 읽어 온다

if not os.environ.get("ES_PASSWORD"):
    sys.exit(".env 파일이 없거나 ES_PASSWORD가 비어 있습니다. 교재 11절을 보고 .env를 만드세요.")

es = Elasticsearch(
    os.environ["ES_URL"],
    basic_auth=(os.environ["ES_USERNAME"], os.environ["ES_PASSWORD"]),
    verify_certs=False,   # 실습용 자체 서명 인증서라 검증을 끈다
    ssl_show_warn=False,  # 그에 따른 경고도 숨긴다
)

try:
    info = es.info()      # Kibana Dev Tools의 GET / 와 같은 요청
except AuthenticationException:
    sys.exit("인증 실패: .env의 ES_USERNAME, ES_PASSWORD를 확인하세요.")
except ESConnectionError:
    sys.exit(f"연결 실패: Elasticsearch가 켜져 있는지, 주소({os.environ['ES_URL']})가 맞는지 확인하세요.")

print("Elasticsearch 연결 성공")
print("  클러스터 이름:", info["cluster_name"])
print("  서버 버전:", info["version"]["number"])

es.close()
