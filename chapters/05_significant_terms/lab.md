# 5장 실습 · significant_terms로 특징 찾기

가상의 아이돌 밈 게시글 100개를 넣고, 코르티스(CORTIS) 글에서 **가장 많은** 태그와 **유독 많은** 태그를 비교합니다. 비교 기준(배경)을 바꿔 보고, Python으로 점수를 다시 계산해 Elasticsearch가 낸 점수와 맞춰 봅니다.

> 📘 개념 [C1. 많이 나오는 값과 두드러지는 값](concept.md#c1-많이-나오는-값과-두드러지는-값)

| 이 장에서 쓰는 것 | 이름 |
| --- | --- |
| 인덱스 | `idol_meme_demo_v1` (8절에서 지움) |
| 데이터 | `labs/05_significant_terms/idol_meme_bulk.ndjson` (가상 데이터. 실제 팬덤 통계가 아님) |
| 실습 코드 | `labs/05_significant_terms/load_idol_data.py`, `labs/05_significant_terms/compare_tags.py` |
| 직접 해보기 | `kibana_sample_data_ecommerce` (4장에서 넣은 샘플 데이터) |

> [!NOTE]
> Elasticsearch와 Kibana를 켜고(1장 8·9절) **☰ → Management → Dev Tools**를 엽니다(1장 10절). Python 코드는 교재 저장소 폴더(`rag-search-textbook`)를 연 VS Code 창의 터미널에서 실행합니다(1장 6·7절).

## 1. 데이터 넣기

> 📘 개념 [C2. 전경 집합과 배경 집합](concept.md#c2-전경-집합과-배경-집합)

데이터에는 CORTIS, BTS, SEVENTEEN, aespa, TWICE 글이 20개씩 있습니다. 원본 강의 자료의 예제 데이터를 그대로 옮겼습니다. 그룹 이름만 실제이고, 글마다 붙은 태그는 실습을 위해 정한 가상의 값입니다(실제 팬덤 통계가 아님). 글마다 `group`(그룹 이름)과 `tags`(태그 배열)가 있습니다. 데이터 파일은 2장에서 본 벌크 API 형식(동작 줄 + 문서 줄)입니다. 앞부분은 다음과 같습니다.

```text
{"index":{"_id":"cortis-01"}}
{"group":"CORTIS","tags":["컴백","직캠","영크크","늙크크"]}
{"index":{"_id":"cortis-02"}}
{"group":"CORTIS","tags":["컴백","직캠","영크크","늙크크"]}
{"index":{"_id":"cortis-03"}}
{"group":"CORTIS","tags":["컴백","직캠","영크크","늙크크"]}
…
```

다른 그룹 글에도 영크크 3개, 늙크크 2개를 섞어 두어, 밈이 다른 그룹 이야기에서도 조금씩 쓰이는 상황을 흉내 냈습니다. 영크크·늙크크는 각각 태그 하나로 저장되어 있습니다.

다음 스크립트가 인덱스를 만들고 데이터 파일을 그대로 벌크 API로 보냅니다. 접속 부분(`.env` 읽기, `localhost` 확인, `verify_certs=False`)은 2장 9절의 코드와 같습니다. 인증서 확인을 끄는 코드라 `.env`의 `ES_URL`이 `localhost`가 아니면 접속하지 않고 멈춥니다. 다른 컴퓨터의 서버에 접속할 때는 `ca_certs`로 인증서를 확인합니다(1장 C13).

```python file=labs/05_significant_terms/load_idol_data.py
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
```

교재 저장소 폴더를 연 VS Code 창의 터미널에서 실행합니다. 명령은 Windows와 macOS에서 같습니다.

```bat
uv run labs/05_significant_terms/load_idol_data.py
```

```text
idol_meme_demo_v1 인덱스를 만들었습니다.
벌크 요청: 동작 100개, errors=False
문서 수: 100
  BTS        20
  CORTIS     20
  SEVENTEEN  20
  TWICE      20
  aespa      20
```

스크립트가 하는 일은 Dev Tools의 다음 요청과 같습니다.

| 스크립트 | Dev Tools 요청 |
| --- | --- |
| `es.indices.create(...)` | `PUT idol_meme_demo_v1` + `settings`·`mappings` |
| `es.bulk(..., refresh="wait_for")` | `POST idol_meme_demo_v1/_bulk?refresh=wait_for` + 데이터 파일 내용 |
| `es.count(...)` | `GET idol_meme_demo_v1/_count` |

`group`과 `tags`는 모두 keyword입니다. 그룹 이름과 태그를 나누지 않고 그대로 집계하기 위해서입니다. 노드가 하나뿐이라 `number_of_replicas`를 0으로 두어 인덱스가 green이 됩니다.

Dev Tools에서 확인합니다.

```http Kibana
GET idol_meme_demo_v1/_count
```

`"count": 100`이 나오면 됩니다.

### Python 없이 Dev Tools로 넣기 (선택)

스크립트를 실행했다면 건너뜁니다. Python을 쓰지 않고 넣으려면, 먼저 스크립트와 같은 설정으로 인덱스를 만듭니다.

```http Kibana
PUT idol_meme_demo_v1
{
  "settings": { "number_of_shards": 1, "number_of_replicas": 0 },
  "mappings": {
    "properties": {
      "group": { "type": "keyword" },
      "tags": { "type": "keyword" }
    }
  }
}
```

VS Code에서 데이터 파일을 열고 `Ctrl`+`A`로 전체를 고른 뒤 `Ctrl`+`C`로 복사합니다(macOS는 `Cmd`+`A`, `Cmd`+`C`). Dev Tools 입력 칸을 비우고 `POST idol_meme_demo_v1/_bulk?refresh=wait_for`를 적은 다음, 그 아래 줄에 복사한 200줄을 붙여 넣습니다. 파일이 줄바꿈으로 끝나서 커서가 맨 아래 빈 줄에 남으므로, 그대로 실행하면 `No request selected` 안내만 뜹니다. 첫 줄(`POST …`)을 클릭한 뒤 실행합니다.

```http Kibana
POST idol_meme_demo_v1/_bulk?refresh=wait_for
{"index":{"_id":"cortis-01"}}
{"group":"CORTIS","tags":["컴백","직캠","영크크","늙크크"]}
… 데이터 파일의 나머지 198줄 …
```

응답의 `"errors": false`를 확인하고, 앞의 `_count` 요청으로 100건인지 셉니다.

## 2. 먼저 예상해 보기

> 📘 개념 [C1. 많이 나오는 값과 두드러지는 값](concept.md#c1-많이-나오는-값과-두드러지는-값) · [C2. 전경 집합과 배경 집합](concept.md#c2-전경-집합과-배경-집합)

전체 글 100개에서 태그마다 몇 개의 글에 붙어 있는지 셉니다. `query`가 없으니 인덱스 전체가 대상입니다.

```http Kibana
GET idol_meme_demo_v1/_search
{
  "size": 0,
  "aggs": {
    "all_tags": {
      "terms": { "field": "tags" }
    }
  }
}
```

```text
"all_tags": {
  "doc_count_error_upper_bound": 0,
  "sum_other_doc_count": 0,
  "buckets": [
    { "key": "컴백", "doc_count": 90 },
    { "key": "직캠", "doc_count": 80 },
    { "key": "영크크", "doc_count": 15 },
    { "key": "늙크크", "doc_count": 10 }
  ]
}
```

코르티스 글 20개에서는 컴백 18, 직캠 16, 영크크 12, 늙크크 8개입니다(3절에서 확인합니다). 두 숫자를 표로 나란히 놓고, 3절을 실행하기 전에 두 집계의 결과를 예상해 봅니다.

| 태그 | 코르티스 글 20개 중 | 전체 글 100개 중 | 코르티스 비율 ÷ 전체 비율 |
| --- | ---: | ---: | ---: |
| 컴백 | 18 (90%) | 90 (90%) | 1배 |
| 직캠 | 16 (80%) | 80 (80%) | 1배 |
| 영크크 | 12 (60%) | 15 (15%) | 4배 |
| 늙크크 | 8 (40%) | 10 (10%) | 4배 |

- `terms`는 문서 수가 많은 순서이므로 **컴백**이 맨 앞에 나올 것입니다.
- `significant_terms`는 비율을 비교하므로 **영크크**, **늙크크**가 나올 것입니다.

## 3. 같은 검색 결과에서 두 집계 비교

> 📘 개념 [C2. 전경 집합과 배경 집합](concept.md#c2-전경-집합과-배경-집합) · [C3. 점수 계산 — JLH](concept.md#c3-점수-계산--jlh)

코르티스 글만 골라(`query`) 같은 필드에 두 집계를 함께 겁니다.

```http Kibana
GET idol_meme_demo_v1/_search
{
  "size": 0,
  "query": {
    "term": { "group": "CORTIS" }
  },
  "aggs": {
    "popular_tags": {
      "terms": { "field": "tags", "size": 10 }
    },
    "distinctive_tags": {
      "significant_terms": {
        "field": "tags",
        "size": 10,
        "min_doc_count": 3,
        "jlh": {}
      }
    }
  }
}
```

```text
"aggregations": {
  "popular_tags": {
    "doc_count_error_upper_bound": 0,
    "sum_other_doc_count": 0,
    "buckets": [
      { "key": "컴백", "doc_count": 18 },
      { "key": "직캠", "doc_count": 16 },
      { "key": "영크크", "doc_count": 12 },
      { "key": "늙크크", "doc_count": 8 }
    ]
  },
  "distinctive_tags": {
    "doc_count": 20,
    "bg_count": 100,
    "buckets": [
      { "key": "영크크", "doc_count": 12, "score": 1.7999999999999998, "bg_count": 15 },
      { "key": "늙크크", "doc_count": 8, "score": 1.2000000000000002, "bg_count": 10 }
    ]
  }
}
```

| | 전경(foreground) | 배경(background) |
| --- | --- | --- |
| 고른 방법 | `query`의 `term: CORTIS` | 따로 정하지 않음 → 인덱스 전체 |
| 문서 수 | `distinctive_tags.doc_count` = 20 | `distinctive_tags.bg_count` = 100 (코르티스 20개 포함) |

- 최상위 `query`는 두 집계 모두의 대상을 코르티스 글로 좁히지만, `significant_terms`의 비교 기준은 여전히 인덱스 전체입니다.
- 예상대로 `terms`는 컴백부터, `significant_terms`는 영크크와 늙크크만 돌려줍니다. 컴백과 직캠은 전경과 배경의 비율이 같아 점수가 0이므로 빠졌습니다.
- `"jlh": {}`는 점수 방식을 적은 것입니다. 기본값이므로 빼도 결과가 같습니다.

## 4. 점수를 손으로 계산하기

> 📘 개념 [C3. 점수 계산 — JLH](concept.md#c3-점수-계산--jlh)

3절 응답의 숫자만으로 점수를 다시 계산합니다.

| | 영크크 | 늙크크 |
| --- | --- | --- |
| 전경 비율 (버킷 `doc_count` ÷ 바깥 `doc_count`) | 12 ÷ 20 = 0.6 | 8 ÷ 20 = 0.4 |
| 배경 비율 (버킷 `bg_count` ÷ 바깥 `bg_count`) | 15 ÷ 100 = 0.15 | 10 ÷ 100 = 0.1 |
| 늘어난 양 (전경 − 배경) | 0.45 | 0.3 |
| 늘어난 배수 (전경 ÷ 배경) | 4 | 4 |
| JLH 점수 (늘어난 양 × 배수) | **1.8** | **1.2** |

배수는 둘 다 4배로 같지만, 영크크가 늘어난 양이 더 커서 점수가 높습니다. 응답의 `1.7999999999999998`은 소수 계산 오차로 생긴 값이니 1.8로 읽습니다.

## 5. 비교 기준 바꾸기 — background_filter

> 📘 개념 [C4. background_filter — 무엇과 비교할까](concept.md#c4-background_filter--무엇과-비교할까)

전체 아이돌 글 대신 **코르티스와 BTS 글 40개**를 배경으로 삼아 코르티스의 특징을 찾습니다.

```http Kibana
GET idol_meme_demo_v1/_search
{
  "size": 0,
  "query": {
    "term": { "group": "CORTIS" }
  },
  "aggs": {
    "distinctive_tags": {
      "significant_terms": {
        "field": "tags",
        "size": 10,
        "min_doc_count": 3,
        "jlh": {},
        "background_filter": {
          "terms": { "group": ["CORTIS", "BTS"] }
        }
      }
    }
  }
}
```

```text
"distinctive_tags": {
  "doc_count": 20,
  "bg_count": 40,
  "buckets": [
    { "key": "영크크", "doc_count": 12, "score": 0.5076923076923076, "bg_count": 13 },
    { "key": "늙크크", "doc_count": 8, "score": 0.31111111111111117, "bg_count": 9 }
  ]
}
```

- `query`: 관심 대상인 코르티스 글 20개(전경)를 고릅니다.
- `background_filter`: 비교 기준인 코르티스·BTS 글 40개(배경)를 고릅니다. 여기에도 코르티스 글이 들어 있습니다.

| 태그 | 코르티스 글에서 | 배경: 전체 100개에서 | 점수 | 배경: 두 그룹 40개에서 | 점수 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 영크크 | 12/20 (60%) | 15/100 (15%) | 1.8 | 13/40 (32.5%) | 0.51 |
| 늙크크 | 8/20 (40%) | 10/100 (10%) | 1.2 | 9/40 (22.5%) | 0.31 |

전경의 숫자는 그대로인데 배경 비율이 올라가 점수가 낮아졌습니다. 영크크로 계산하면 (0.6 − 0.325) × (0.6 ÷ 0.325) = 0.275 × 1.846 ≈ 0.508입니다.

### 배경을 전경과 똑같이 정하면

`background_filter`를 코르티스 글만으로 바꿔 봅니다.

```http Kibana
GET idol_meme_demo_v1/_search
{
  "size": 0,
  "query": {
    "term": { "group": "CORTIS" }
  },
  "aggs": {
    "distinctive_tags": {
      "significant_terms": {
        "field": "tags",
        "size": 10,
        "min_doc_count": 3,
        "jlh": {},
        "background_filter": {
          "term": { "group": "CORTIS" }
        }
      }
    }
  }
}
```

```text
"distinctive_tags": {
  "doc_count": 20,
  "bg_count": 20,
  "buckets": []
}
```

전경과 배경이 같으면 모든 태그의 두 비율이 같아 점수가 0이므로, 두드러지는 태그가 하나도 없습니다.

## 6. 그룹마다 특징 한 번에 찾기

> 📘 개념 [C5. 버킷마다 특징 찾기](concept.md#c5-버킷마다-특징-찾기)

`query` 없이 `terms`로 그룹을 나누고, 각 그룹 버킷 안에서 `significant_terms`를 실행합니다.

```http Kibana
GET idol_meme_demo_v1/_search
{
  "size": 0,
  "aggs": {
    "by_group": {
      "terms": { "field": "group", "size": 10 },
      "aggs": {
        "distinctive_tags": {
          "significant_terms": {
            "field": "tags",
            "size": 10,
            "min_doc_count": 3,
            "jlh": {}
          }
        }
      }
    }
  }
}
```

| 그룹 버킷 | 전경 / 배경 | 두드러지는 태그 |
| --- | --- | --- |
| BTS | 20 / 100 | 없음 (`[]`) |
| CORTIS | 20 / 100 | 영크크 1.8, 늙크크 1.2 |
| SEVENTEEN | 20 / 100 | 없음 |
| TWICE | 20 / 100 | 없음 |
| aespa | 20 / 100 | 없음 |

그룹 버킷의 문서가 전경이고 배경은 인덱스 전체입니다. 다른 그룹은 컴백·직캠의 비율이 전체와 같고, 영크크·늙크크는 많아야 1개(5%)로 전체 비율보다 낮아 점수가 0입니다.

> [!NOTE]
> 그룹 이름은 keyword라 대소문자를 구분합니다. `aespa`는 소문자, 나머지는 대문자입니다. `"group": "cortis"`로 검색하면 0건입니다.

## 7. Python으로 점수 다시 계산하기

> 📘 개념 [C3. 점수 계산 — JLH](concept.md#c3-점수-계산--jlh) · [C4. background_filter — 무엇과 비교할까](concept.md#c4-background_filter--무엇과-비교할까)

전경과 배경에서 태그별 문서 수를 세어 JLH 점수를 직접 계산하고, Elasticsearch가 낸 `score`와 나란히 출력합니다. 명령 뒤에 붙이는 첫 번째 값(인자)은 전경 그룹이고, 그 뒤의 값들은 배경으로 쓸 그룹입니다.

```python file=labs/05_significant_terms/compare_tags.py
"""5장 실습: 한 그룹의 태그를 terms와 significant_terms로 비교하고, JLH 점수를 손으로 다시 계산한다.

교재 저장소 폴더에서 실행 (먼저 load_idol_data.py로 데이터를 넣는다):
    전경 CORTIS, 배경 전체:
        uv run labs/05_significant_terms/compare_tags.py
    전경 BTS, 배경 전체:
        uv run labs/05_significant_terms/compare_tags.py BTS
    전경 CORTIS, 배경을 CORTIS·BTS 두 그룹으로:
        uv run labs/05_significant_terms/compare_tags.py CORTIS CORTIS BTS

첫 번째 값은 전경(관심 대상) 그룹, 그 뒤의 값들은 배경으로 쓸 그룹입니다.
배경 그룹을 주지 않으면 인덱스 전체가 배경입니다.
"""

import os
import sys
import unicodedata
from urllib.parse import urlparse

from dotenv import load_dotenv
from elasticsearch import AuthenticationException, Elasticsearch, NotFoundError
from elasticsearch import ConnectionError as ESConnectionError

INDEX = "idol_meme_demo_v1"

fg_group = sys.argv[1] if len(sys.argv) > 1 else "CORTIS"
bg_groups = sys.argv[2:]  # 비어 있으면 인덱스 전체가 배경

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


def shown_width(text):
    """한글은 화면에서 두 칸을 차지한다. 화면에 보이는 너비를 센다."""
    return sum(2 if unicodedata.east_asian_width(ch) in "WF" else 1 for ch in text)


def pad(text, width):
    """왼쪽 정렬: 오른쪽을 공백으로 채운다."""
    return text + " " * max(width - shown_width(text), 0)


def rpad(text, width):
    """오른쪽 정렬: 왼쪽을 공백으로 채운다."""
    return " " * max(width - shown_width(text), 0) + text


def jlh(fg_pct, bg_pct):
    """Elasticsearch의 JLH 점수: (전경 비율 - 배경 비율) x (전경 비율 / 배경 비율). 늘지 않았으면 0."""
    if fg_pct == 0 or bg_pct == 0 or fg_pct <= bg_pct:
        return 0.0
    return (fg_pct - bg_pct) * (fg_pct / bg_pct)


fg_query = {"term": {"group": fg_group}}
bg_query = {"terms": {"group": bg_groups}} if bg_groups else {"match_all": {}}

sig = {"field": "tags", "size": 100, "min_doc_count": 1, "jlh": {}}
if bg_groups:
    sig["background_filter"] = bg_query

try:
    # 1) 전경 문서에서 terms와 significant_terms를 함께 구한다
    fg = es.search(
        index=INDEX,
        size=0,
        query=fg_query,
        aggs={"popular": {"terms": {"field": "tags", "size": 100}}, "distinctive": {"significant_terms": sig}},
    )
    # 2) 배경 문서에서 태그마다 문서 수를 센다 (손으로 계산할 재료)
    bg = es.search(index=INDEX, size=0, query=bg_query, aggs={"tags": {"terms": {"field": "tags", "size": 100}}})
except AuthenticationException:
    sys.exit("인증 실패: .env의 ES_USERNAME, ES_PASSWORD를 확인하세요.")
except ESConnectionError:
    sys.exit(f"연결 실패: Elasticsearch가 켜져 있는지, 주소({os.environ['ES_URL']})가 맞는지 확인하세요.")
except NotFoundError:
    sys.exit(f"{INDEX} 인덱스가 없습니다. 먼저 uv run labs/05_significant_terms/load_idol_data.py 를 실행하세요.")

fg_total = fg["hits"]["total"]["value"]
bg_total = bg["hits"]["total"]["value"]
if fg_total == 0:
    sys.exit(f"group이 {fg_group}인 문서가 없습니다. 그룹 이름의 대소문자를 확인하세요 (예: CORTIS, aespa).")

fg_counts = {b["key"]: b["doc_count"] for b in fg["aggregations"]["popular"]["buckets"]}
bg_counts = {b["key"]: b["doc_count"] for b in bg["aggregations"]["tags"]["buckets"]}
es_scores = {b["key"]: b["score"] for b in fg["aggregations"]["distinctive"]["buckets"]}

bg_name = ", ".join(bg_groups) if bg_groups else "인덱스 전체"
print(f"전경: {fg_group} 문서 {fg_total}개 / 배경: {bg_name} 문서 {bg_total}개\n")
print(pad("태그", 8) + rpad("전경", 13) + rpad("배경", 13) + rpad("배수", 8) + rpad("JLH(계산)", 11) + rpad("score(ES)", 11))

for tag, count in fg_counts.items():  # terms 순서 = 전경 문서 수가 많은 순서
    fg_pct = count / fg_total
    bg_pct = bg_counts.get(tag, 0) / bg_total
    ratio = fg_pct / bg_pct if bg_pct else 0
    es_score = f"{es_scores[tag]:.3f}" if tag in es_scores else "-"
    print(
        f"{pad(tag, 8)} {count:>3} ({fg_pct:>6.1%}) {bg_counts.get(tag, 0):>3} ({bg_pct:>6.1%})"
        f" {ratio:>5.2f}배 {jlh(fg_pct, bg_pct):>10.3f} {es_score:>10}"
    )

print("\n'-'는 significant_terms가 돌려주지 않은 태그입니다 (점수 0: 전경 비율이 배경보다 높지 않음).")
es.close()
```

먼저 3절과 같은 조건(전경 CORTIS, 배경 전체)으로 실행합니다.

```bat
uv run labs/05_significant_terms/compare_tags.py
```

```text
전경: CORTIS 문서 20개 / 배경: 인덱스 전체 문서 100개

태그             전경         배경    배수  JLH(계산)  score(ES)
컴백      18 ( 90.0%)  90 ( 90.0%)  1.00배      0.000          -
직캠      16 ( 80.0%)  80 ( 80.0%)  1.00배      0.000          -
영크크    12 ( 60.0%)  15 ( 15.0%)  4.00배      1.800      1.800
늙크크     8 ( 40.0%)  10 ( 10.0%)  4.00배      1.200      1.200

'-'는 significant_terms가 돌려주지 않은 태그입니다
(점수 0: 전경 비율이 배경보다 높지 않음).
```

5절처럼 배경을 코르티스·BTS 글로 바꿉니다.

```bat
uv run labs/05_significant_terms/compare_tags.py CORTIS CORTIS BTS
```

```text
전경: CORTIS 문서 20개 / 배경: CORTIS, BTS 문서 40개

태그             전경         배경    배수  JLH(계산)  score(ES)
컴백      18 ( 90.0%)  36 ( 90.0%)  1.00배      0.000          -
직캠      16 ( 80.0%)  32 ( 80.0%)  1.00배      0.000          -
영크크    12 ( 60.0%)  13 ( 32.5%)  1.85배      0.508      0.508
늙크크     8 ( 40.0%)   9 ( 22.5%)  1.78배      0.311      0.311

'-'는 significant_terms가 돌려주지 않은 태그입니다
(점수 0: 전경 비율이 배경보다 높지 않음).
```

| 코드 | Dev Tools 요청 |
| --- | --- |
| `fg_query` | 3·5절의 `query` (전경) |
| `sig["background_filter"] = bg_query` | 5절의 `background_filter` (배경) |
| 두 번째 `es.search(..., query=bg_query, ...)` | 배경 문서만 골라 2절의 `terms`를 실행 |

계산값과 Elasticsearch의 점수가 같으면 공식을 제대로 이해한 것입니다.

## 8. 실습 인덱스 지우기

> 📘 개념 [C2. 전경 집합과 배경 집합](concept.md#c2-전경-집합과-배경-집합)

**직접 해보기를 마친 뒤** 지웁니다. 샘플 데이터(`kibana_sample_data_ecommerce`)는 6·11장에서 쓰므로 지우지 않습니다.

```http Kibana
DELETE idol_meme_demo_v1
```

```text
{
  "acknowledged": true
}
```

다시 실습하려면 1절의 `load_idol_data.py`를 실행하면 됩니다.

## 직접 해보기

> 📘 개념 [C1. 많이 나오는 값과 두드러지는 값](concept.md#c1-많이-나오는-값과-두드러지는-값) · [C4. background_filter — 무엇과 비교할까](concept.md#c4-background_filter--무엇과-비교할까) · [C6. 보안 로그 분석(SIEM)에 쓰기](concept.md#c6-보안-로그-분석siem에-쓰기)

1. 4장 1절에서 넣은 샘플 주문 데이터(`kibana_sample_data_ecommerce`)에서 주문 금액(`taxful_total_price`)이 150 이상인 주문을 전경으로 삼아, 상품 분류(`category.keyword`)를 `terms`와 `significant_terms`로 비교해 보세요. 비싼 주문에서 가장 많은 분류와 두드러지는 분류가 같은가요?
2. TWICE 글 12개에 「영크크」 태그를 더해, 영크크가 다른 그룹에서도 흔해지게 만들어 보세요. 코르티스의 영크크 점수는 어떻게 바뀌나요? 끝나면 `load_idol_data.py`로 데이터를 원래대로 되돌립니다.
3. `compare_tags.py BTS`를 실행해 보세요. BTS 글에도 영크크·늙크크가 있는데 왜 `significant_terms`는 아무것도 돌려주지 않나요?

<details>
<summary>1번 풀이</summary>

```http Kibana
GET kibana_sample_data_ecommerce/_search
{
  "size": 0,
  "query": {
    "range": {
      "taxful_total_price": { "gte": 150 }
    }
  },
  "aggs": {
    "popular": {
      "terms": { "field": "category.keyword", "size": 5 }
    },
    "distinctive": {
      "significant_terms": { "field": "category.keyword", "size": 5 }
    }
  }
}
```

전경은 150 이상인 주문 282건, 배경은 전체 주문 4,675건입니다.

| 순위 | `terms` (많은 순) | `significant_terms` (점수 순) |
| --- | --- | --- |
| 1 | Men's Clothing 140 | Men's Shoes 0.471 (120/282, 배경 944/4675) |
| 2 | Men's Shoes 120 | Women's Shoes 0.228 (109/282, 배경 1136/4675) |
| 3 | Women's Shoes 109 | Men's Clothing 0.073 (140/282, 배경 2024/4675) |
| 4 | Women's Clothing 89 | Men's Accessories 0.043 (44/282, 배경 572/4675) |
| 5 | Women's Accessories 50 | (없음) |

비싼 주문에 가장 **많은** 분류는 남성 의류지만, 남성 의류는 원래 전체 주문의 43%에 있어서 크게 두드러지지 않습니다. 비싼 주문에서 **유독 많은** 분류는 신발입니다. 남성 신발은 전체 주문의 20%에 있지만 비싼 주문에서는 43%에 있습니다. 여성 의류(전체 1,903 중 비싼 주문 89)는 비율이 오히려 낮아 `significant_terms`에 나오지 않습니다.

</details>

<details>
<summary>2번 풀이</summary>

`_update_by_query`는 쿼리에 맞는 문서를 스크립트로 한꺼번에 고칩니다. `ids` 쿼리로 TWICE 글 12개를 고르고, 태그 배열에 영크크를 더합니다. 스크립트의 `ctx._source`는 고칠 문서의 원본(`_source`)이고, 영크크가 아직 없을 때만 더합니다. 스크립트처럼 긴 문자열은 Dev Tools에서 큰따옴표 세 개(`"""`)로 감싸 여러 줄로 쓸 수 있습니다. Dev Tools에서만 통하는 표기이고, JSON 문법에는 없습니다.

```http Kibana
POST idol_meme_demo_v1/_update_by_query?refresh=true
{
  "query": {
    "ids": {
      "values": [
        "twice-01", "twice-02", "twice-03", "twice-04", "twice-05", "twice-06",
        "twice-07", "twice-08", "twice-09", "twice-10", "twice-11", "twice-12"]
    }
  },
  "script": {
    "source": """
      if (!ctx._source.tags.contains('영크크')) {
        ctx._source.tags.add('영크크')
      }
    """
  }
}
```

응답의 `"updated": 12`를 확인하고 3절의 요청을 다시 실행합니다.

```text
"distinctive_tags": {
  "doc_count": 20,
  "bg_count": 112,
  "buckets": [
    { "key": "늙크크", "doc_count": 8, "score": 1.3920000000000001, "bg_count": 10 },
    { "key": "영크크", "doc_count": 12, "score": 0.8933333333333332, "bg_count": 27 }
  ]
}
```

문서는 100개인데 `bg_count`가 112입니다. 문서를 고치면 옛 문서 12개가 지움 표시만 된 채 남아 있고, 기본 배경은 이것까지 센 인덱스 통계를 쓰기 때문입니다(개념 C4). 옛 문서는 Elasticsearch가 나중에 저절로 정리하므로, 실행 시점에 따라 112보다 작게(정리가 끝났으면 100) 나올 수도 있습니다. 반대로 `_update_by_query`를 두 번 실행했다면, 영크크는 한 번만 들어가지만 문서가 한 번 더 고쳐져 옛 문서가 쌓이므로 `bg_count`가 124로 커집니다. 정확히 비교하려면 `significant_terms`에 배경을 쿼리로 정해 줍니다.

```http Kibana
GET idol_meme_demo_v1/_search
{
  "size": 0,
  "query": {
    "term": { "group": "CORTIS" }
  },
  "aggs": {
    "distinctive_tags": {
      "significant_terms": {
        "field": "tags",
        "min_doc_count": 3,
        "jlh": {},
        "background_filter": {
          "match_all": {}
        }
      }
    }
  }
}
```

```text
"distinctive_tags": {
  "doc_count": 20,
  "bg_count": 100,
  "buckets": [
    { "key": "늙크크", "doc_count": 8, "score": 1.2000000000000002, "bg_count": 10 },
    { "key": "영크크", "doc_count": 12, "score": 0.7333333333333332, "bg_count": 27 }
  ]
}
```

영크크의 배경 비율이 15%에서 27%로 올라, 점수가 1.8에서 0.73으로 떨어지고 늙크크(1.2)보다 아래로 내려갔습니다. 전경(코르티스 글)은 하나도 바뀌지 않았는데 **다른 곳에서 흔해진 것만으로** 특징이 약해진 것입니다. 이 상태에서 `compare_tags.py`를 실행하면 계산값과 Elasticsearch 점수가 서로 다르게 나옵니다(영크크 0.733과 0.893, 늙크크 1.200과 1.392). 이유는 같습니다. 스크립트는 배경을 실제 문서 100개로 세고, Elasticsearch는 지움 표시된 옛 문서까지 112개로 셉니다.

원래대로 되돌립니다.

```bat
uv run labs/05_significant_terms/load_idol_data.py
```

</details>

<details>
<summary>3번 풀이</summary>

```bat
uv run labs/05_significant_terms/compare_tags.py BTS
```

```text
전경: BTS 문서 20개 / 배경: 인덱스 전체 문서 100개

태그             전경         배경    배수  JLH(계산)  score(ES)
컴백      18 ( 90.0%)  90 ( 90.0%)  1.00배      0.000          -
직캠      16 ( 80.0%)  80 ( 80.0%)  1.00배      0.000          -
늙크크     1 (  5.0%)  10 ( 10.0%)  0.50배      0.000          -
영크크     1 (  5.0%)  15 ( 15.0%)  0.33배      0.000          -

'-'는 significant_terms가 돌려주지 않은 태그입니다
(점수 0: 전경 비율이 배경보다 높지 않음).
```

BTS 글에서 영크크·늙크크의 비율(5%)은 전체 비율(15%, 10%)보다 **낮습니다.** 배수가 1보다 작으면 JLH 점수는 0입니다. 「BTS 글에도 나온다」가 아니라 「BTS 글에 **더 많이** 나온다」여야 특징이 됩니다. 문서 수도 1개라 `min_doc_count`(3)에 못 미칩니다.

</details>

## 완료 확인

- [ ] `idol_meme_demo_v1`에 문서 100개가 들어 있다.
- [ ] 같은 검색에서 `terms`는 컴백부터, `significant_terms`는 영크크·늙크크만 돌려주는 것을 확인했다.
- [ ] 응답의 `doc_count`·`bg_count`로 영크크의 JLH 점수 1.8을 손으로 계산했다.
- [ ] `background_filter`를 두 그룹으로 바꾸면 점수가 0.51·0.31로 낮아지고, 전경과 같게 하면 결과가 비는 것을 확인했다.
- [ ] 그룹별 집계에서 CORTIS 버킷에만 결과가 나오는 이유를 설명할 수 있다.
- [ ] `compare_tags.py`의 계산값과 Elasticsearch 점수가 같게 나왔다.
- [ ] 직접 해보기를 마친 뒤 `idol_meme_demo_v1`을 지웠다.

## 정리

- `terms`는 가장 많은 값, `significant_terms`는 배경에 비해 유독 많은 값을 찾습니다.
- 전경은 `query`(또는 바깥 버킷)가, 배경은 기본으로 인덱스 전체가 정합니다. `background_filter`로 비교 기준을 바꿉니다.
- JLH 점수는 「늘어난 양 × 늘어난 배수」이고, 늘지 않은 값은 결과에서 빠집니다.
- 기본 배경은 인덱스 통계를 써서 빠르지만, 문서를 고친 직후에는 지운 문서까지 셀 수 있습니다.
- 보안 로그에서는 의심스러운 로그 묶음을 전경, 같은 기간·서비스의 전체 로그를 배경으로 두고 두드러지는 계정·프로세스를 찾습니다.

## 문제가 생겼을 때

> 📘 개념 [C3. 점수 계산 — JLH](concept.md#c3-점수-계산--jlh) · [C4. background_filter — 무엇과 비교할까](concept.md#c4-background_filter--무엇과-비교할까)

| 증상 | 확인할 것 |
| --- | --- |
| `uv run`에서 `Failed to spawn: labs/…` | 교재 저장소(`rag-search-textbook`) 폴더 밖에서 실행했습니다. 터미널 줄 앞의 경로가 이 이름으로 끝나는지 보고, 아니면 1장 6절처럼 그 폴더로 옮긴 뒤 다시 실행합니다. |
| `load_idol_data.py`·`compare_tags.py`에서 `연결 실패`·`인증 실패` | 1장 「문제가 생겼을 때」의 `check_es.py` 항목과 같습니다. Elasticsearch가 켜져 있는지, `.env`가 맞는지 확인합니다. |
| `FileNotFoundError … idol_meme_bulk.ndjson` | 데이터 파일이 `labs/05_significant_terms/` 폴더에 있는지 확인합니다. 없으면 저장소를 최신으로 받습니다. |
| `_count`가 100이 아니다 | `load_idol_data.py`를 다시 실행합니다. 스크립트가 인덱스를 지우고 새로 만듭니다. |
| `significant_terms`의 `buckets`가 비어 있다 | 전경 그룹 이름의 대소문자(`CORTIS`, `aespa`)가 맞는지, `background_filter`가 전경과 같지 않은지, `min_doc_count`가 너무 크지 않은지 확인합니다. |
| `bg_count`가 실제 문서 수보다 크다 | 문서를 고치거나 지운 직후입니다. `background_filter`에 `match_all`을 주거나 `load_idol_data.py`로 다시 넣습니다. |
| 점수가 교재와 조금 다르다 (`1.7999999999999998`) | 소수 계산 오차입니다. 소수 셋째 자리까지 같으면 맞습니다. |
| `compare_tags.py`에서 `group이 …인 문서가 없습니다` | 그룹 이름 철자와 대소문자를 확인합니다. |
| 직접 해보기 1번에서 `index_not_found_exception` | 4장 1절의 샘플 데이터를 넣습니다. |
| `No support for examining floating point numerics` | 금액(`taxful_total_price`) 같은 실수 필드에 `significant_terms`를 걸었습니다. keyword나 정수 필드를 씁니다(개념 C2). |
