# 12장 실습 · 검색용 문서 색인

이번 장에서는 실습 데이터의 문단 1,000개를 11장의 Nori 분석기(`korean_text`)를 쓰는 인덱스 `rag-miracl-ko-bm25`에 넣습니다. 먼저 Kibana에서 문서 한 건으로 색인 방식의 차이를 확인합니다. 다음으로 Python 스크립트로 10건, 다시 10건, 그리고 전체를 색인하고 결과를 점검합니다. 마지막으로 13장을 위해 인덱스를 깨끗하게 다시 만듭니다. 이 인덱스는 13장의 검색과 14장의 평가에서 계속 쓰고, 17장에서는 이 인덱스의 검색 결과를 비교 기준으로 삼습니다.

> 📘 개념 [C5. 대량 색인 — Bulk API와 helpers.bulk](concept.md#c5-대량-색인--bulk-api와-helpersbulk)

```mermaid
flowchart LR
    C["corpus.jsonl<br/>문단 1,000개"] --> S["index_corpus.py<br/>액션 만들기"]
    S -- "helpers.bulk<br/>(_bulk 요청)" --> I[("rag-miracl-ko-bm25<br/>korean_text 분석기")]
    I --> K["Kibana에서 점검<br/>_count · _doc · _termvectors"]
```

> [!NOTE]
> 11장을 마친 상태에서 시작합니다. Elasticsearch와 Kibana를 켜 두고, 교재 저장소 폴더를 VS Code로 열어 그 터미널에서 명령을 실행합니다. `uv run …` 명령은 Windows와 macOS에서 같습니다.

## 1. 실습 데이터 살펴보기

> 📘 개념 [C1. 청크 — 검색과 색인의 단위](concept.md#c1-청크--검색과-색인의-단위) · [C2. 실습 데이터 — MIRACL 한국어 소규모 평가셋](concept.md#c2-실습-데이터--miracl-한국어-소규모-평가셋)

VS Code 탐색기에서 `data/miracl-ko-small/metadata.json`을 엽니다. 실습 데이터를 만든 방법과 개수가 적혀 있습니다.

```text
{
  "source_split": "ko/dev",
  "seed": 42,
  …
  "source_passages": 1486752,
  "queries": 50,
  "passages": 1000,
  "judgments": 716,
  "positive_judgments": 117,
  "judged_passages": 711,
  "additional_passages": 289,
  …
}
```

| 키 | 값 | 뜻 |
| --- | --- | --- |
| `source_passages` | 1,486,752 | 원본 MIRACL 한국어 코퍼스의 문단 수 |
| `queries` | 50 | 평가 질문 수 |
| `passages` | 1,000 | 이 평가셋의 문단 수 (`judged_passages` 711 + `additional_passages` 289) |
| `judgments` | 716 | 정답지의 판정 수. 그중 관련 있음(1)이 `positive_judgments` 117 |

이번에는 `corpus.jsonl`을 열고 `Ctrl`+`F`(macOS는 `Cmd`+`F`)로 `혼다 미나코`를 찾습니다. 검색 창 오른쪽에 찾은 개수 15가 나옵니다. 제목 12번에 본문 속 이름 3번을 더한 수입니다. 같은 제목의 문단이 여러 줄에 걸쳐 있습니다. 문단 ID는 `64649#0`, `64649#2`, `64649#3`, …처럼 문서 번호(`64649`)는 같고 문단 번호는 띄엄띄엄합니다. 한 줄이 청크 하나이고, Elasticsearch 문서 하나가 됩니다.

## 2. Kibana에서 문서 한 건 색인해 보기

> 📘 개념 [C4. 문서 ID와 다시 색인](concept.md#c4-문서-id와-다시-색인) · [C3. 색인용 매핑 설계](concept.md#c3-색인용-매핑-설계)

연습용 인덱스 `rag-indexing-demo`에 문서 한 건을 넣으면서, ID를 정해 넣을 때와 정하지 않을 때를 비교합니다. 이 인덱스는 미리 만들지 않아도 첫 문서를 넣을 때 자동으로 만들어집니다.

### ID를 정해 넣기

```http Kibana
PUT /rag-indexing-demo/_doc/course-change-01
{
  "docid": "course-change-01",
  "title": "수강 정정 안내",
  "text": "수강 정정 기간에는 신청 과목을 변경할 수 있다."
}
```

```text
{
  "_index": "rag-indexing-demo",
  "_id": "course-change-01",
  "_version": 1,
  "result": "created",
  "_shards": { "total": 2, "successful": 1, "failed": 0 },
  "_seq_no": 0,
  "_primary_term": 1
}
```

`_id`가 주소에 적은 `course-change-01`이고 `result`는 `created`입니다. `_shards.successful`이 1인 것은 정상입니다. 노드가 하나뿐이라 복제본을 둘 곳이 없기 때문입니다.

매핑을 정하지 않고 넣었으므로, Elasticsearch가 어떤 매핑을 정했는지 봅니다.

```http Kibana
GET /rag-indexing-demo/_mapping
```

```text
{
  "rag-indexing-demo": {
    "mappings": {
      "properties": {
        "docid": {
          "type": "text",
          "fields": { "keyword": { "type": "keyword", "ignore_above": 256 } }
        },
        "text": {
          "type": "text",
          "fields": { "keyword": { "type": "keyword", "ignore_above": 256 } }
        },
        "title": { … docid와 같은 모양 … }
      }
    }
  }
}
```

세 필드 모두 standard 분석기를 쓰는 `text`와, 값 전체를 담는 하위 필드 `.keyword`로 만들어졌습니다(다이내믹 매핑). 한국어 본문에 Nori가 쓰이지 않고, 문단 ID도 낱말로 쪼개집니다. 그래서 이 장의 본 인덱스는 매핑을 먼저 정해 만듭니다.

### 같은 ID로 다시 넣기

본문을 조금 바꿔 **같은 ID**로 한 번 더 넣고, 문서 수를 셉니다. 두 요청을 하나씩 실행합니다.

```http Kibana
PUT /rag-indexing-demo/_doc/course-change-01
{
  "docid": "course-change-01",
  "title": "수강 정정 안내",
  "text": "수강 정정 기간에는 신청 과목을 다른 과목으로 바꿀 수 있다."
}

GET /rag-indexing-demo/_count
```

```text
{
  "_index": "rag-indexing-demo",
  "_id": "course-change-01",
  "_version": 2,
  "result": "updated",
  …
}

{
  "count": 1,
  …
}
```

`result`가 `updated`, `_version`이 2로 바뀌고 문서 수는 그대로 1건입니다. 기존 문서를 덮어썼습니다.

### ID 없이 넣기

이번에는 같은 내용을 `POST`로, 주소에 ID 없이 넣습니다.

```http Kibana
POST /rag-indexing-demo/_doc
{
  "docid": "course-change-01",
  "title": "수강 정정 안내",
  "text": "수강 정정 기간에는 신청 과목을 다른 과목으로 바꿀 수 있다."
}

GET /rag-indexing-demo/_count
```

```text
{
  "_index": "rag-indexing-demo",
  "_id": "QH49Y6IBpTgRPSaJYg_c",
  "_version": 1,
  "result": "created",
  …
}

{
  "count": 2,
  …
}
```

무작위 `_id`로 **새 문서**가 생겨 문서 수가 2건이 됩니다. `_id`는 실행할 때마다 다릅니다. 두 요청을 한꺼번에 실행해 `count`가 1로 나오면, 방금 넣은 문서가 아직 검색에 반영(refresh)되지 않은 것입니다(개념 C6). 1초쯤 뒤 `_count`만 다시 실행합니다. 이번에는 `docid`로 검색해 같은 문단이 두 건 들어간 것을 확인합니다.

```http Kibana
GET /rag-indexing-demo/_search
{
  "_source": false,
  "query": {
    "term": { "docid.keyword": "course-change-01" }
  }
}
```

```text
{
  …
  "hits": {
    "total": { "value": 2, "relation": "eq" },
    "max_score": 0.13353139,
    "hits": [
      { "_index": …, "_id": "course-change-01", "_score": 0.13353139 },
      { "_index": …, "_id": "QH49Y6IBpTgRPSaJYg_c", "_score": 0.13353139 }
    ]
  }
}
```

두 문서의 `_score`는 같습니다. 값 자체는 덮어쓴 옛 문서가 아직 통계에 남아 있는지(개념 C4)에 따라 다릅니다. 응답의 0.13353139는 옛 문서까지 문서 3건으로 계산한 값입니다. 몇 분 뒤 옛 문서가 정리되면 2건으로 계산해 0.18232156이 나옵니다. `"docid.keyword"`를 `"docid"`로 바꿔 다시 실행하면 0건입니다. `docid`는 standard 분석기로 `course`, `change`, `01`로 나뉘어 저장됐기 때문에, 값 전체(`course-change-01`)와 같은 토큰이 없습니다.

색인 스크립트를 다시 실행할 일이 많은 RAG에서는 ID를 정해 넣어야 중복이 생기지 않습니다. 확인이 끝났으면 연습용 인덱스를 지웁니다.

```http Kibana
DELETE /rag-indexing-demo
```

## 3. 색인 스크립트 읽기

> 📘 개념 [C3. 색인용 매핑 설계](concept.md#c3-색인용-매핑-설계) · [C5. 대량 색인 — Bulk API와 helpers.bulk](concept.md#c5-대량-색인--bulk-api와-helpersbulk)

[`labs/12_indexing/index_corpus.py`](../../labs/12_indexing/index_corpus.py)는 `corpus.jsonl`의 문단을 `rag-miracl-ko-bm25` 인덱스에 넣습니다. 인덱스가 없으면 11장과 같은 Nori 분석기와 이 장의 매핑으로 먼저 만듭니다. 접속 부분은 11장 2절과 같습니다. 인증서 검증을 끄므로(`verify_certs=False`) `ES_URL`이 `localhost`가 아니면 접속하지 않고 멈춥니다. 다른 컴퓨터의 서버에 접속할 때는 `ca_certs`로 인증서를 확인합니다(1장 C13).

```python file=labs/12_indexing/index_corpus.py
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
```

| 부분 | 하는 일 |
| --- | --- |
| `BODY` | 11장의 `korean_text` 분석기와, `docid`·`chunk_index`·`title`·`text`·`source` 다섯 필드의 매핑 |
| `--limit`, `--offset` | 앞에서 `offset`건을 건너뛰고 `limit`건만 읽습니다. 둘 다 빼면 전체를 읽습니다. |
| `es.indices.exists` → `create` | 인덱스가 **없을 때만** 만듭니다. 있으면 매핑을 바꾸지 않고 문서만 넣습니다. |
| `actions` | 문단마다 `_index`, `_id`(= `docid`), `_source`를 담은 액션을 만드는 제너레이터 |
| `chunk_index` | 문단 ID의 `#` 뒤 숫자. `rsplit("#", 1)`로 오른쪽에서 한 번만 나눕니다. |
| `helpers.bulk(..., refresh="wait_for")` | 액션을 `_bulk` 요청으로 묶어 보내고, 검색에 보일 때까지 기다립니다. |
| 마지막 `print` | 이번에 처리한 건수와 범위, 인덱스 전체 문서 수 |

## 4. 10건씩 나눠 색인하기

> 📘 개념 [C4. 문서 ID와 다시 색인](concept.md#c4-문서-id와-다시-색인) · [C6. refresh — 색인한 문서가 검색에 보이는 시점](concept.md#c6-refresh--색인한-문서가-검색에-보이는-시점)

처음 10건만 넣어 봅니다.

```bat
uv run labs/12_indexing/index_corpus.py --limit 10
```

```text
인덱스를 새로 만들었습니다: rag-miracl-ko-bm25
색인 처리 10건 · 1~10번째 문단
  첫 문단 ID 44#0 · 마지막 문단 ID 280#10
  rag-miracl-ko-bm25의 문서 수: 10건
```

다음 10건(11~20번째)을 넣습니다.

```bat
uv run labs/12_indexing/index_corpus.py --offset 10 --limit 10
```

```text
색인 처리 10건 · 11~20번째 문단
  첫 문단 ID 280#29 · 마지막 문단 ID 762#5
  rag-miracl-ko-bm25의 문서 수: 20건
```

인덱스가 이미 있으므로 `인덱스를 새로 만들었습니다` 줄이 없고, 문서 수가 20건으로 늘었습니다. **같은 명령을 한 번 더** 실행합니다.

```bat
uv run labs/12_indexing/index_corpus.py --offset 10 --limit 10
```

```text
색인 처리 10건 · 11~20번째 문단
  첫 문단 ID 280#29 · 마지막 문단 ID 762#5
  rag-miracl-ko-bm25의 문서 수: 20건
```

10건을 처리했지만 문서 수는 20건 그대로입니다. 같은 `_id`의 문서를 덮어썼기 때문입니다. 마지막 줄의 문서 수가 방금 넣은 문서까지 포함하는 것은 `refresh="wait_for"`로 검색에 보일 때까지 기다렸기 때문입니다.

## 5. 전체 1,000건 색인하기

> 📘 개념 [C5. 대량 색인 — Bulk API와 helpers.bulk](concept.md#c5-대량-색인--bulk-api와-helpersbulk)

옵션 없이 실행해 전체를 넣습니다. 앞에서 넣은 20건도 다시 넣지만, 덮어쓰므로 중복은 생기지 않습니다.

```bat
uv run labs/12_indexing/index_corpus.py
```

```text
색인 처리 1000건 · 1~1000번째 문단
  첫 문단 ID 44#0 · 마지막 문단 ID 2431119#0
  rag-miracl-ko-bm25의 문서 수: 1000건
```

`helpers.bulk`는 액션을 500개씩 묶으므로 `_bulk` 요청 두 번이면 됩니다. 시간은 몇 초 걸립니다.

4절과 5절에서 두 번 넣은 첫 문단 `44#0`의 버전을 봅니다. 주소에서는 `#`을 `%23`으로 씁니다.

```http Kibana
GET /rag-miracl-ko-bm25/_doc/44%230?_source=false
```

```text
{
  "_index": "rag-miracl-ko-bm25",
  "_id": "44#0",
  "_version": 2,
  "_seq_no": 30,
  "_primary_term": 1,
  "found": true
}
```

`_version`이 2이면 덮어쓰기가 한 번 일어난 것입니다. 4절의 첫 명령(`--limit 10`)을 여러 번 실행했다면 버전 숫자가 그만큼 큽니다. `_seq_no`는 실행 순서에 따라 다를 수 있습니다.

## 6. 색인 결과 점검하기

> 📘 개념 [C7. 색인 결과 점검](concept.md#c7-색인-결과-점검) · [C4. 문서 ID와 다시 색인](concept.md#c4-문서-id와-다시-색인)

Kibana에서 다음 요청들을 하나씩 실행해 색인 결과를 점검합니다.

### 문서 수

```http Kibana
GET /rag-miracl-ko-bm25/_count
```

```text
{
  "count": 1000,
  "_shards": { "total": 1, "successful": 1, "skipped": 0, "failed": 0 }
}
```

### 매핑

```http Kibana
GET /rag-miracl-ko-bm25/_mapping
```

```text
{
  "rag-miracl-ko-bm25": {
    "mappings": {
      "properties": {
        "chunk_index": { "type": "integer" },
        "docid": { "type": "keyword" },
        "source": { "type": "keyword" },
        "text": { "type": "text", "analyzer": "korean_text" },
        "title": { "type": "text", "analyzer": "korean_text" }
      }
    }
  }
}
```

다섯 필드가 스크립트의 `BODY`와 같고, 다이내믹 매핑으로 생긴 `.keyword` 하위 필드가 없는지 확인합니다.

### 문서 한 건

11장에서 본 대표 문단 `64649#3`을 ID로 꺼냅니다.

```http Kibana
GET /rag-miracl-ko-bm25/_doc/64649%233
```

```text
{
  "_index": "rag-miracl-ko-bm25",
  "_id": "64649#3",
  "_version": 1,
  "_seq_no": 268,
  "_primary_term": 1,
  "found": true,
  "_source": {
    "docid": "64649#3",
    "chunk_index": 3,
    "title": "혼다 미나코",
    "text": "1967년 7월 31일 오전 11시 17분 도쿄도 이타바시 구 가미아카쓰카 정(현 나리마스)의 나리마스 산원에서 체중 2.76kg로 태어났다. … 줄곧 아사카 시에서 생활했다.",
    "source": "MIRACL Korean / Wikipedia"
  }
}
```

`_id`와 `docid`가 같고, `chunk_index`가 3, `source`가 들어 있는지 확인합니다.

### 아무 문서나 한 건

```http Kibana
GET /rag-miracl-ko-bm25/_search
{
  "size": 1,
  "query": { "match_all": {} }
}
```

```text
{
  …
  "hits": {
    "total": { "value": 1000, "relation": "eq" },
    "max_score": 1,
    "hits": [
      {
        "_index": "rag-miracl-ko-bm25",
        "_id": "44#0",
        "_score": 1,
        "_source": {
          "docid": "44#0",
          "chunk_index": 0,
          "title": "우크라이나",
          "text": "우크라이나(, )는 동유럽의 국가이다. …",
          "source": "MIRACL Korean / Wikipedia"
        }
      }
    ]
  }
}
```

`match_all`은 모든 문서에 같은 점수 1을 줍니다. 순위를 매기지 않고 문서가 들어 있는지만 볼 때 씁니다.

### 저장된 토큰

문단 `64649#3`의 `text` 필드가 실제로 어떤 토큰으로 저장됐는지 봅니다. 본문의 `"positions": false`, `"offsets": false`는 토큰의 위치와 글자 범위를 빼서 응답을 짧게 합니다.

```http Kibana
GET /rag-miracl-ko-bm25/_termvectors/64649%233
{
  "fields": ["text"],
  "positions": false,
  "offsets": false
}
```

```text
{
  "_index": "rag-miracl-ko-bm25",
  "_id": "64649#3",
  "_version": 1,
  "found": true,
  "took": 4,
  "term_vectors": {
    "text": {
      "field_statistics": {
        "sum_doc_freq": 41632,
        "doc_count": 1030,
        "sum_ttf": 58208
      },
      "terms": {
        "11": { "term_freq": 1 },
        "17": { "term_freq": 1 },
        "1967": { "term_freq": 1 },
        …
        "나리": { "term_freq": 2 },
        …
        "산원": { "term_freq": 1 },
        …
        "출생": { "term_freq": 1 },
        …
      }
    }
  }
}
```

- `terms`에서 `산원`(「산원에서」의 조사가 떨어짐)과 `출생`을 찾습니다. 「태어났다」 같은 동사는 없습니다.
- `나리마스`는 `나리`와 `마스`로 나뉘어 각각 두 번 저장됐습니다. 사전에 없는 고유 명사는 이렇게 엉뚱하게 나뉠 수 있습니다.
- `field_statistics`는 문단 하나가 아니라 인덱스 전체의 통계입니다. `doc_count`는 `text` 필드가 있는 문서 수, `sum_ttf`는 모든 문서의 토큰 수 합계입니다. 13장의 BM25 점수가 이 값을 씁니다.

`_count`는 1,000건인데 `doc_count`는 1,030입니다. 다음 절에서 그 이유를 확인합니다. 5절을 마친 뒤 색인 없이 5분쯤 지났다면 Elasticsearch가 이미 정리해 1,000으로 보일 수도 있습니다.

## 7. 덮어쓴 문서 정리하고 다시 색인하기

> 📘 개념 [C4. 문서 ID와 다시 색인](concept.md#c4-문서-id와-다시-색인) · [C7. 색인 결과 점검](concept.md#c7-색인-결과-점검)

인덱스의 문서 통계를 봅니다.

```http Kibana
GET /rag-miracl-ko-bm25/_stats/docs
```

```text
{
  …
  "_all": {
    "primaries": {
      "docs": {
        "count": 1000,
        "deleted": 30,
        "total_size_in_bytes": 792944
      }
    },
    …
```

`deleted`가 30입니다(`total_size_in_bytes`는 실행할 때마다 조금씩 다릅니다). 4절에서 `--offset 10 --limit 10`을 다시 실행할 때 10건, 5절에서 전체를 넣을 때 앞의 20건을 덮어썼습니다. 그래서 옛 문서 30건에 삭제 표시가 남았습니다. 이 문서들은 검색 결과에는 나오지 않지만 BM25 통계에는 잠시 남아 있어서, 13장의 점수가 교재와 조금 달라집니다. 예를 들어 13장 2절의 첫 검색에서 문단 `64649#3`의 점수가 교재의 9.2761이 아니라 9.3088로 나옵니다.

13장부터 교재와 같은 점수로 실습하도록, 인덱스를 지우고 전체를 한 번에 다시 색인합니다. 1,000건을 넣는 데 몇 초면 됩니다. 시간이 지나 `deleted`가 이미 0이어도, 다시 색인해 두면 13장을 언제 시작하든 같은 상태가 됩니다.

```http Kibana
DELETE /rag-miracl-ko-bm25
```

```bat
uv run labs/12_indexing/index_corpus.py
```

```text
인덱스를 새로 만들었습니다: rag-miracl-ko-bm25
색인 처리 1000건 · 1~1000번째 문단
  첫 문단 ID 44#0 · 마지막 문단 ID 2431119#0
  rag-miracl-ko-bm25의 문서 수: 1000건
```

`GET /rag-miracl-ko-bm25/_stats/docs`를 다시 실행해 `"deleted": 0`인지 확인하고, 6절의 `_termvectors` 요청도 다시 실행합니다.

```text
      "field_statistics": {
        "sum_doc_freq": 40340,
        "doc_count": 1000,
        "sum_ttf": 56418
      },
```

이제 `doc_count`가 1,000입니다. `sum_ttf` 56,418을 1,000으로 나눈 56.418이 `text` 필드의 평균 토큰 수이고, 13장의 BM25 점수 계산에 그대로 나옵니다.

## 직접 해보기

> 📘 개념 [C1. 청크 — 검색과 색인의 단위](concept.md#c1-청크--검색과-색인의-단위) · [C3. 색인용 매핑 설계](concept.md#c3-색인용-매핑-설계) · [C5. 대량 색인 — Bulk API와 helpers.bulk](concept.md#c5-대량-색인--bulk-api와-helpersbulk)

1. 「혼다 미나코」 문서의 문단을 모두 찾아, `chunk_index` 순서대로 `docid`와 `chunk_index`만 출력해 보세요. 몇 개이고 번호는 어떻게 이어지나요?
2. `index_corpus.py`를 `--offset 995`로 실행하면 몇 건을 처리하고, 문서 수와 삭제 표시 문서 수(`deleted`)는 몇 건이 되나요? `--offset 1000`이면 어떻게 되나요?
3. `source` 필드에서 `MIRACL`을 `term`과 `match`로 각각 찾으면 몇 건이 나올까요? 값 전체(`MIRACL Korean / Wikipedia`)로 찾으면요?

<details>
<summary>1번 풀이</summary>

`title`에서 「혼다 미나코」라는 구절을 찾고 `chunk_index`로 정렬합니다.

```http Kibana
GET /rag-miracl-ko-bm25/_search
{
  "size": 20,
  "_source": ["docid", "chunk_index"],
  "query": {
    "match_phrase": { "title": "혼다 미나코" }
  },
  "sort": [{ "chunk_index": "asc" }]
}
```

`hits.total.value`는 12이고, 문단 번호는 `0, 2, 3, 5, 7, 19, 23, 24, 28, 32, 44, 45`입니다. 실습 데이터가 원본 문서의 일부 문단만 담고 있어 번호가 띄엄띄엄합니다. `chunk_index`를 숫자(`integer`)로 저장했기 때문에 `2` 다음에 `19`가 아니라 `3`이 옵니다.

</details>

<details>
<summary>2번 풀이</summary>

```bat
uv run labs/12_indexing/index_corpus.py --offset 995
```

```text
색인 처리 5건 · 996~1000번째 문단
  첫 문단 ID 2379183#0 · 마지막 문단 ID 2431119#0
  rag-miracl-ko-bm25의 문서 수: 1000건
```

마지막 5건을 덮어쓰므로 문서 수는 1,000건 그대로입니다. 7절에서 다시 만든 인덱스라면 `_stats/docs`의 `deleted`는 0에서 5가 됩니다(7절 전의 인덱스라면 원래 있던 삭제 표시에 5가 더해집니다). `--offset 1000`이면 읽을 문단이 없어 `지정한 범위에 색인할 문단이 없습니다. 전체 문단은 1,000건입니다.`를 출력하고 끝납니다. 확인했으면 13장 점수가 교재와 같도록 7절의 두 명령으로 인덱스를 다시 만듭니다.

</details>

<details>
<summary>3번 풀이</summary>

```http Kibana
GET /rag-miracl-ko-bm25/_count
{
  "query": { "term": { "source": "MIRACL" } }
}

GET /rag-miracl-ko-bm25/_count
{
  "query": { "match": { "source": "MIRACL" } }
}

GET /rag-miracl-ko-bm25/_count
{
  "query": { "term": { "source": "MIRACL Korean / Wikipedia" } }
}
```

앞의 두 요청은 0건, 세 번째는 1,000건입니다. `source`는 `keyword`라 값 전체가 토큰 하나로 저장되므로, 일부 낱말로는 `term`이든 `match`든 찾을 수 없습니다. `match`에 값 전체를 넣어도 1,000건이 나옵니다.

</details>

## 완료 확인

- [ ] `rag-indexing-demo`에서 같은 ID로 넣으면 `updated`, ID 없이 넣으면 문서가 하나 더 생기는 것을 확인하고 인덱스를 지웠다.
- [ ] `index_corpus.py --offset 10 --limit 10`을 두 번 실행해도 문서 수가 20건인 것을 확인했다.
- [ ] 전체 색인 후 `rag-miracl-ko-bm25`의 문서 수가 1,000건이다.
- [ ] `_mapping`에서 다섯 필드와 `korean_text` 분석기를 확인했다.
- [ ] `_doc/64649%233`으로 문단 하나를 꺼내고, `_termvectors`에서 `산원`과 `출생` 토큰을 찾았다.
- [ ] 인덱스를 지우고 전체를 다시 색인해 `_stats/docs`의 `deleted`가 0인 것을 확인했다.

## 정리

- 실습 데이터의 한 줄(문단)이 청크 하나이고, Elasticsearch 문서 하나가 됩니다.
- 매핑을 정하지 않으면 다이내믹 매핑이 standard 분석기를 쓰므로, 한국어 검색용 인덱스는 매핑을 먼저 정해 만듭니다.
- 문단 ID를 `_id`로 쓰면 다시 색인해도 덮어쓸 뿐 문서 수가 늘지 않습니다.
- `helpers.bulk`가 액션을 `_bulk` 요청으로 묶어 보내고, `refresh="wait_for"`로 검색에 보일 때까지 기다립니다.
- 색인 뒤에는 `_count`, `_mapping`, `_doc`, `_termvectors`로 결과를 점검합니다.
- 덮어쓴 옛 문서는 삭제 표시로 잠시 남아 BM25 통계에 들어가므로, 점수를 교재와 맞출 때는 인덱스를 지우고 한 번에 다시 색인합니다.
- 이 장에서 만든 `rag-miracl-ko-bm25`는 13·14장에서 그대로 쓰고, 17장에서 비교 기준이 됩니다. 지우지 마세요.

## 문제가 생겼을 때

> 📘 개념 [C4. 문서 ID와 다시 색인](concept.md#c4-문서-id와-다시-색인) · [C6. refresh — 색인한 문서가 검색에 보이는 시점](concept.md#c6-refresh--색인한-문서가-검색에-보이는-시점)

| 증상 | 확인할 것 |
| --- | --- |
| `uv run`에서 `Failed to spawn: labs/…` | 교재 저장소 폴더 밖에서 실행했습니다. 터미널 줄 앞의 경로가 `rag-search-textbook`으로 끝나는지 보고, 아니면 1장 6절처럼 그 폴더로 옮긴 뒤 다시 실행합니다. |
| `연결 실패`·`인증 실패`·`내 컴퓨터(localhost)에만 접속합니다` | 1장 「문제가 생겼을 때」의 `check_es.py` 항목과 같습니다. Elasticsearch가 켜져 있는지, `.env`가 맞는지 확인합니다. |
| 스크립트가 `BadRequestError`로 끝나고 `Unknown tokenizer type [nori_tokenizer]`가 보인다 | Nori 플러그인이 설치되지 않았습니다. Kibana에서 `GET /_cat/plugins?v`를 실행해 `analysis-nori`가 있는지 봅니다. 없으면 Elasticsearch를 `Ctrl`+`C`로 끄고, 1장 8절의 Nori 설치 명령을 실행한 뒤 다시 켭니다. |
| 4절의 첫 실행에서 `인덱스를 새로 만들었습니다` 줄이 없고 문서 수가 10건보다 많다 | 전에 만든 `rag-miracl-ko-bm25`가 남아 있습니다. 4절부터 교재와 같은 결과로 따라 하려면 Kibana에서 `DELETE /rag-miracl-ko-bm25`로 지우고 다시 실행합니다. 13장 4절의 동의어 분석기를 더했던 인덱스라면 7절을 마친 뒤 13장 4절도 다시 합니다. |
| 문서 수가 1,000보다 많다 | `_id` 없이 넣은 문서가 섞였습니다. Kibana에서 `DELETE /rag-miracl-ko-bm25`로 지우고 5절의 명령으로 다시 색인합니다. |
| `_mapping`에 `.keyword` 하위 필드가 있거나 `analyzer`가 없다 | 스크립트보다 먼저 같은 이름의 인덱스에 문서를 넣어서, 인덱스가 다이내믹 매핑으로 만들어졌습니다. 인덱스를 지우고 다시 색인합니다. |
| `_doc/64649#3`이 `"found": false`, `_id`가 `64649` | 주소의 `#` 뒤가 잘렸습니다. `64649%233`으로 적습니다. |
| `BulkIndexError: … document(s) failed to index` | 오류 목록의 `reason`을 봅니다. 매핑과 다른 값(예: `chunk_index`에 글자)이 들어갔거나, 디스크가 가득 차 인덱스가 읽기 전용이 된 경우가 많습니다. |
| `FileNotFoundError: … corpus.jsonl` | 교재 저장소를 최신으로 받았는지(`git pull`), `data/miracl-ko-small/corpus.jsonl`이 있는지 확인합니다. |
| `_stats/docs`가 `security_exception`(403)으로 막힌다 | 9장에서 켠 Trial이 끝났습니다. `GET _license`의 `status`가 `expired`이면 9장 12절대로 Basic으로 바꾼 뒤 다시 실행합니다. |
| 13장에서 점수가 교재와 조금 다르다 (예: 9.2761이 아니라 9.3088) | `GET /rag-miracl-ko-bm25/_stats/docs`의 `deleted`가 0이 아닙니다. 7절대로 인덱스를 지우고 다시 색인합니다. |
| 색인 직후 `_count`가 1,000보다 조금 적다 | `refresh="wait_for"`를 뺀 코드라면 1초쯤 뒤에 다시 셉니다. |
