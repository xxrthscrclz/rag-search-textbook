"""11장 실습: Nori 분석기를 넣은 인덱스를 Python으로 만들고, 매핑과 분석 결과를 확인한다.

교재 저장소 폴더에서 실행:
    uv run labs/11_python_nori/nori_index.py
"""

import os
import sys
from pprint import pprint
from urllib.parse import urlparse

from dotenv import load_dotenv
from elasticsearch import AuthenticationException, Elasticsearch
from elasticsearch import ConnectionError as ESConnectionError

INDEX = "rag-nori-nouns-python"

# Kibana에서 보낸 PUT /rag-nori-nouns-kibana 의 본문과 같다
BODY = {
    "settings": {
        "analysis": {
            "tokenizer": {
                "korean_tokenizer": {
                    "type": "nori_tokenizer",
                    "decompound_mode": "discard",   # 복합어는 나눈 조각만 남긴다
                },
            },
            "filter": {
                "noun_pos": {
                    "type": "nori_part_of_speech",
                    "stoptags": [                   # 버릴 품사 목록 (명사·숫자·외국어·한자만 남긴다)
                        "E", "IC", "J", "MAG", "MAJ", "MM", "NP",
                        "SF", "SP", "SSC", "SSO", "SC", "SY", "SE",
                        "VA", "VCN", "VCP", "VV", "VX",
                        "XPN", "XR", "XSA", "XSV", "UNKNOWN", "UNA", "NA", "VSV",
                    ],
                },
            },
            "analyzer": {
                "korean_text": {
                    "type": "custom",
                    "tokenizer": "korean_tokenizer",
                    "filter": ["noun_pos", "lowercase"],
                },
            },
        },
    },
    "mappings": {
        "properties": {
            "docid": {"type": "keyword"},
            "title": {"type": "text", "analyzer": "korean_text"},
            "text": {"type": "text", "analyzer": "korean_text"},
        },
    },
}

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
    exists = es.indices.exists(index=INDEX)   # HEAD /rag-nori-nouns-python
except AuthenticationException:
    sys.exit("인증 실패: .env의 ES_USERNAME, ES_PASSWORD를 확인하세요.")
except ESConnectionError:
    sys.exit(f"연결 실패: Elasticsearch가 켜져 있는지, 주소({os.environ['ES_URL']})가 맞는지 확인하세요.")

if exists:
    print(f"{INDEX} 인덱스가 이미 있어 새로 만들지 않습니다.")
else:
    es.indices.create(index=INDEX, body=BODY)   # PUT /rag-nori-nouns-python
    print(f"{INDEX} 인덱스를 만들었습니다.")

# GET /rag-nori-nouns-python/_mapping — 응답에서 필드 목록(properties)만 꺼내 본다
mapping = es.indices.get_mapping(index=INDEX)
pprint(mapping[INDEX]["mappings"]["properties"])

# POST /rag-nori-nouns-python/_analyze — 만든 분석기로 문장을 나눠 본다
result = es.indices.analyze(index=INDEX, analyzer="korean_text", text="수강 정정 기간은 언제인가요")
print("korean_text 분석 결과:", [token["token"] for token in result["tokens"]])

es.close()
