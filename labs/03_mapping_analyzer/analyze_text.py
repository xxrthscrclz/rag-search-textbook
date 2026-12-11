"""3장 실습: 한 문장을 여러 분석기로 나눠 보고 결과를 나란히 비교한다.

교재 저장소 폴더에서 실행:
    uv run labs/03_mapping_analyzer/analyze_text.py
    uv run labs/03_mapping_analyzer/analyze_text.py "분석할 문장"
"""

import os
import sys
from urllib.parse import urlparse

from dotenv import load_dotenv
from elasticsearch import AuthenticationException, BadRequestError, Elasticsearch
from elasticsearch import ConnectionError as ESConnectionError

# 명령 뒤에 문장을 주면 그 문장을, 없으면 기본 문장을 분석한다
text = sys.argv[1] if len(sys.argv) > 1 else "국민대학교에서 Elasticsearch를 배웠습니다"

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

# (이름, _analyze 에 넘길 설정) — Dev Tools의 POST _analyze 본문과 같은 모양
setups = [
    ("standard", {"analyzer": "standard"}),
    ("whitespace", {"analyzer": "whitespace"}),
    ("nori", {"analyzer": "nori"}),
    ("nori_tokenizer (discard)", {"tokenizer": "nori_tokenizer"}),
    ("nori_tokenizer (none)", {"tokenizer": {"type": "nori_tokenizer", "decompound_mode": "none"}}),
    ("nori_tokenizer (mixed)", {"tokenizer": {"type": "nori_tokenizer", "decompound_mode": "mixed"}}),
    ("nori_tokenizer + 품사 필터", {"tokenizer": "nori_tokenizer", "filter": ["nori_part_of_speech"]}),
]

print(f"분석할 문장: {text}\n")
for name, body in setups:
    try:
        resp = es.indices.analyze(text=text, **body)
    except AuthenticationException:
        sys.exit("인증 실패: .env의 ES_USERNAME, ES_PASSWORD를 확인하세요.")
    except ESConnectionError:
        sys.exit(f"연결 실패: Elasticsearch가 켜져 있는지, 주소({os.environ['ES_URL']})가 맞는지 확인하세요.")
    except BadRequestError as e:
        # Nori 플러그인이 없으면 여기로 온다 (예: failed to find global analyzer [nori])
        reason = e.body["error"]["reason"] if isinstance(e.body, dict) else e.message
        print(f"[{name}] 실패: {reason} — Nori가 설치됐는지 1장 8절을 확인하세요.")
        continue
    tokens = [t["token"] for t in resp["tokens"]]
    print(f"[{name}]")
    print("  " + " | ".join(tokens))

es.close()
