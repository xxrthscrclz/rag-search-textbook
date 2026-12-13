"""12장 실습: MIRACL 한국어 문단을 Nori 분석기를 쓰는 인덱스에 색인한다.

교재 저장소 폴더에서 실행:
    처음 10건만 색인:
        uv run labs/12_indexing/index_corpus.py --limit 10
    11~20번째 문단 색인:
        uv run labs/12_indexing/index_corpus.py --offset 10 --limit 10
    전체 1,000건 색인:
        uv run labs/12_indexing/index_corpus.py
"""

import argparse
import json
import os
import sys
from itertools import islice
from pathlib import Path
from urllib.parse import urlparse

from dotenv import load_dotenv
from elasticsearch import AuthenticationException, Elasticsearch, helpers
from elasticsearch import ConnectionError as ESConnectionError

INDEX = "rag-miracl-ko-bm25"
CORPUS = Path(__file__).resolve().parents[2] / "data" / "miracl-ko-small" / "corpus.jsonl"
SOURCE = "MIRACL Korean / Wikipedia"

# 인덱스 설정과 매핑 — 분석기는 11장 4절과 같고, 필드에 chunk_index와 source를 더했다
BODY = {
    "settings": {
        "analysis": {
            "tokenizer": {
                "korean_tokenizer": {"type": "nori_tokenizer", "decompound_mode": "discard"},
            },
            "filter": {
                "noun_pos": {   # 명사·숫자·외국어·한자만 남기고 나머지 품사는 버린다 (11장)
                    "type": "nori_part_of_speech",
                    "stoptags": [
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
            "docid": {"type": "keyword"},          # 문단 ID. 값 그대로 찾는다
            "chunk_index": {"type": "integer"},    # 원본 문서 안의 문단 번호
            "title": {"type": "text", "analyzer": "korean_text"},
            "text": {"type": "text", "analyzer": "korean_text"},
            "source": {"type": "keyword"},         # 데이터 출처
        },
    },
}

parser = argparse.ArgumentParser(description="MIRACL 문단을 Elasticsearch에 색인한다")
parser.add_argument("--limit", type=int, help="색인할 최대 문단 수 (빼면 끝까지)")
parser.add_argument("--offset", type=int, default=0, help="앞에서 건너뛸 문단 수")
args = parser.parse_args()
if args.offset < 0 or (args.limit is not None and args.limit < 1):
    parser.error("--offset은 0 이상, --limit은 1 이상이어야 합니다.")

# 1) JSONL 파일에서 지정한 범위의 문단만 읽는다 (한 줄 = 문단 하나)
with CORPUS.open(encoding="utf-8") as file:
    lines = (line for line in file if line.strip())
    end = None if args.limit is None else args.offset + args.limit
    passages = [json.loads(line) for line in islice(lines, args.offset, end)]
if not passages:
    sys.exit("지정한 범위에 색인할 문단이 없습니다. 전체 문단은 1,000건입니다.")

# 2) .env의 접속 정보로 Elasticsearch에 접속한다 (1장 check_es.py와 같은 방법)
load_dotenv()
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
    es.info()
except AuthenticationException:
    sys.exit("인증 실패: .env의 ES_USERNAME, ES_PASSWORD를 확인하세요.")
except ESConnectionError:
    sys.exit(f"연결 실패: Elasticsearch가 켜져 있는지, 주소({os.environ['ES_URL']})가 맞는지 확인하세요.")

# 3) 인덱스가 없을 때만 분석기와 매핑을 정해 만든다
if not es.indices.exists(index=INDEX):
    es.indices.create(index=INDEX, body=BODY)
    print(f"인덱스를 새로 만들었습니다: {INDEX}")

# 4) 문단 하나마다 색인 요청 하나를 만든다.
#    _id에 docid를 쓰므로 같은 문단을 다시 넣으면 새 문서가 생기지 않고 덮어쓴다.
actions = (
    {
        "_index": INDEX,
        "_id": p["docid"],
        "_source": {
            "docid": p["docid"],
            "chunk_index": int(p["docid"].rsplit("#", 1)[1]),   # "64649#3" → 3
            "title": p["title"],
            "text": p["text"],
            "source": SOURCE,
        },
    }
    for p in passages
)
# _bulk 요청으로 나눠 보내고, 검색에 보일 때까지(refresh) 기다린다
ok, _ = helpers.bulk(es, actions, refresh="wait_for")

print(f"색인 처리 {ok}건 · {args.offset + 1}~{args.offset + len(passages)}번째 문단")
print(f"  첫 문단 ID {passages[0]['docid']} · 마지막 문단 ID {passages[-1]['docid']}")
print(f"  {INDEX}의 문서 수: {es.count(index=INDEX)['count']}건")

es.close()
