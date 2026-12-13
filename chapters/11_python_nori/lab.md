# 11장 실습 · RAG 검색 개론과 Python·Nori

3부에서는 한국어 위키백과 문단 1,000개를 Elasticsearch에 넣고, 질문에 답할 근거 문단을 찾아 순위를 매깁니다. 그리고 그 순위를 정답지로 채점합니다. 이번 장은 그 준비 운동입니다. Kibana에서 시험한 요청을 Python으로 옮기는 방법, 한국어를 낱말로 나누는 Nori 분석기 설정, 그리고 실습 데이터 파일을 읽는 방법을 익힙니다.

> 📘 개념 [C1. RAG 흐름에서 검색의 자리](concept.md#c1-rag-흐름에서-검색의-자리)

```mermaid
flowchart LR
    K["Kibana Dev Tools<br/>요청 시험"] -- "같은 요청" --> P["Python 클라이언트<br/>labs/11_python_nori"]
    P --> ES[("Elasticsearch<br/>Nori 분석기")]
    K --> ES
    D["data/miracl-ko-small<br/>문단·질문·정답지"] --> P
```

> [!NOTE]
> 1장에서 준비한 환경을 그대로 씁니다. Elasticsearch와 Kibana를 켜 두고(1장 8·9절의 실행 명령), 교재 저장소 폴더(`rag-search-textbook`)를 VS Code로 열어 그 터미널에서 명령을 실행합니다. 1장에서 받아 둔 저장소라면 교재 저장소 폴더에서 `git pull`을 실행해 최신 실습 코드와 데이터를 받아 둡니다. `uv run …`처럼 `Windows`·`macOS` 표시가 없는 명령 상자는 두 운영체제에서 똑같이 실행합니다.

## 1. 샘플 주문 데이터를 Kibana에서 검색하기

> 📘 개념 [C3. Dev Tools 요청을 Python으로 — 클라이언트 메서드](concept.md#c3-dev-tools-요청을-python으로--클라이언트-메서드)

Kibana가 제공하는 샘플 주문 데이터(`kibana_sample_data_ecommerce`)로 시작합니다. Dev Tools에서 다음 요청을 실행해 데이터가 있는지 확인합니다.

```http Kibana
GET /kibana_sample_data_ecommerce/_count
```

```text
{
  "count": 4675,
  …
}
```

4장에서 샘플 데이터를 넣었다면 이미 들어 있습니다. `index_not_found_exception` 오류가 나오면 아직 넣지 않은 것이므로 다음 순서로 넣습니다.

1. Kibana 왼쪽 위 메뉴(`☰`) → **Home**을 엽니다.
2. **Try sample data**를 누릅니다. 브라우저 주소창에 `http://localhost:5601/app/home#/tutorial_directory/sampleData`를 입력해도 같은 화면이 열립니다.
3. **Other sample data sets**를 펼치고 **Sample eCommerce orders** 카드의 **Add data**를 누릅니다.
4. 버튼이 **View data**로 바뀌면 끝난 것입니다. 위 `_count` 요청을 다시 실행합니다.

이제 `category`에 `Clothing`이 들어 있는 주문 3건을, 주문 번호와 분류 필드만 골라 받아 봅니다.

```http Kibana
GET /kibana_sample_data_ecommerce/_search
{
  "size": 3,
  "_source": ["order_id", "category"],
  "query": {
    "match": { "category": "Clothing" }
  }
}
```

```text
{
  "took": 0,
  "timed_out": false,
  "_shards": { "total": 1, "successful": 1, "skipped": 0, "failed": 0 },
  "hits": {
    "total": { "value": 3927, "relation": "eq" },
    "max_score": 0.20545526,
    "hits": [
      {
        "_index": "kibana_sample_data_ecommerce",
        "_id": "In0oY6IBpTgRPSaJe_Vk",
        "_score": 0.20545526,
        "_source": { "category": ["Men's Clothing"], "order_id": 584677 }
      },
      {
        "_index": "kibana_sample_data_ecommerce",
        "_id": "I30oY6IBpTgRPSaJe_Vk",
        "_score": 0.20545526,
        "_source": { "category": ["Women's Clothing"], "order_id": 584021 }
      },
      { … 세 번째 문서 (order_id 565855) … }
    ]
  }
}
```

- `hits.total.value`의 3,927은 조건에 맞는 **전체** 주문 수이고, 실제로 돌려받은 것은 `size`만큼인 3건입니다.
- `_source`에는 요청한 두 필드만 들어 있습니다.
- `_id`는 샘플 데이터를 넣을 때 자동으로 만들어진 값이라 **컴퓨터마다 다릅니다.** `order_id`는 같습니다.

## 2. 같은 요청을 Python으로 보내기

> 📘 개념 [C3. Dev Tools 요청을 Python으로 — 클라이언트 메서드](concept.md#c3-dev-tools-요청을-python으로--클라이언트-메서드)

[`labs/11_python_nori/es_basics.py`](../../labs/11_python_nori/es_basics.py)는 1절의 두 요청을 Python으로 보내고, 검색 결과 첫 문서를 `_id`로 다시 읽습니다. 접속 부분은 1장의 `check_es.py`와 같습니다. 비밀번호는 코드에 적지 않고 `.env`에서 읽습니다. 내 컴퓨터의 자체 서명 인증서라 인증서 검증을 끄므로(`verify_certs=False`), `ES_URL`이 `localhost`가 아니면 접속하지 않고 멈춥니다. 다른 컴퓨터의 서버에 접속할 때는 `ca_certs`로 인증서를 확인합니다(1장 C13). 3부에서 Elasticsearch에 접속하는 다른 실습 코드도 모두 같은 방법을 씁니다.

```python file=labs/11_python_nori/es_basics.py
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
```

| Kibana 요청 | Python 코드 |
| --- | --- |
| 경로의 `kibana_sample_data_ecommerce` | `index=INDEX` |
| `_search` 뒤의 JSON 본문 | 딕셔너리 `body` → `body=body` |
| `GET /…/_doc/문서ID` | `es.get(index=…, id=…)` |
| 본문의 `"_source": [...]` (문서 조회에서는) | `source_includes=[...]` |

```bat
uv run labs/11_python_nori/es_basics.py
```

```text
kibana_sample_data_ecommerce의 문서 수: 4675건

검색된 문서 수: 3927
{'_id': 'In0oY6IBpTgRPSaJe_Vk',
 '_index': 'kibana_sample_data_ecommerce',
 '_score': 0.20545526,
 '_source': {'category': ["Men's Clothing"], 'order_id': 584677}}
{'_id': 'I30oY6IBpTgRPSaJe_Vk',
 '_index': 'kibana_sample_data_ecommerce',
 '_score': 0.20545526,
 '_source': {'category': ["Women's Clothing"], 'order_id': 584021}}
{'_id': 'KH0oY6IBpTgRPSaJe_Vk',
 '_index': 'kibana_sample_data_ecommerce',
 '_score': 0.20545526,
 '_source': {'category': ["Men's Clothing"], 'order_id': 565855}}

조회 대상 _id: In0oY6IBpTgRPSaJe_Vk
{'category': ["Men's Clothing"], 'order_id': 584677}
```

Kibana에서 본 3건과 같은 주문 번호가 같은 순서로 나오면 성공입니다. `pprint`는 딕셔너리를 키 이름 순서로 정렬해 보여 주므로 Kibana와 필드 순서가 다를 수 있습니다.

`body`의 `"size": 3`을 `"size": 5`로 바꾸고 저장한 뒤 다시 실행해, 출력되는 문서가 5건으로 늘어나는지 확인합니다. 확인했으면 3으로 되돌립니다.

## 3. Nori로 한국어 문장 나눠 보기

### 복합어 처리 — decompound_mode

> 📘 개념 [C4. Nori 토크나이저와 decompound_mode](concept.md#c4-nori-토크나이저와-decompound_mode)

`_analyze`는 문서를 저장하지 않고 분석 결과만 보여 주는 요청입니다. 본문의 `tokenizer`에 설정을 직접 적어, `국민대`를 세 가지 `decompound_mode`로 분석합니다. 요청 세 개를 하나씩 실행합니다.

```http Kibana
POST /_analyze
{
  "tokenizer": { "type": "nori_tokenizer", "decompound_mode": "none" },
  "text": "국민대"
}

POST /_analyze
{
  "tokenizer": { "type": "nori_tokenizer", "decompound_mode": "discard" },
  "text": "국민대"
}

POST /_analyze
{
  "tokenizer": { "type": "nori_tokenizer", "decompound_mode": "mixed" },
  "text": "국민대"
}
```

`mixed`의 응답입니다. `국민대` 토큰은 `국민`과 같은 자리(`position: 0`)에서 시작해 두 자리를 차지합니다(`positionLength: 2`).

```text
{
  "tokens": [
    { "token": "국민대", "start_offset": 0, "end_offset": 3, "type": "word", "position": 0, "positionLength": 2 },
    { "token": "국민", "start_offset": 0, "end_offset": 2, "type": "word", "position": 0 },
    { "token": "대", "start_offset": 2, "end_offset": 3, "type": "word", "position": 1 }
  ]
}
```

| 설정 | `tokens[].token` |
| --- | --- |
| `none` | `국민대` |
| `discard` | `국민` `대` |
| `mixed` | `국민대` `국민` `대` |

`text`를 `삼성전자`, `육아휴직`으로 바꿔서도 실행해 봅니다. `육아휴직`은 세 설정 모두 `육아` `휴직`으로 나뉩니다(개념 C4).

### 품사 확인하기

> 📘 개념 [C5. 품사 태그와 stoptags — 명사 중심으로 남기기](concept.md#c5-품사-태그와-stoptags--명사-중심으로-남기기)

`explain`과 `attributes`를 더하면 토큰마다 품사가 붙어 나옵니다.

```http Kibana
POST /_analyze
{
  "tokenizer": "nori_tokenizer",
  "text": "수강 정정 기간은 언제인가요",
  "explain": true,
  "attributes": ["leftPOS"]
}
```

응답의 `detail.tokenizer.tokens`에서 토큰과 `leftPOS`만 추리면 다음과 같습니다.

```text
수강    NNG(General Noun)
정정    NNG(General Noun)
기간    NNG(General Noun)
은      J(Ending Particle)
언제    NP(Pronoun)
이      VCP(Positive designator)
ᆫ가요   E(Verbal endings)
```

`수강`, `정정`, `기간`이 일반 명사(`NNG`)로 분석되는지 확인합니다.

### 명사만 남기기

이번에는 `filter`에 품사 필터를 더해, 명사·숫자·외국어·한자 말고는 모두 버립니다. `stoptags`는 **버릴** 품사 목록입니다.

```http Kibana
POST /_analyze
{
  "tokenizer": "nori_tokenizer",
  "filter": [
    {
      "type": "nori_part_of_speech",
      "stoptags": [
        "E", "IC", "J", "MAG", "MAJ", "MM", "NP",
        "SF", "SP", "SSC", "SSO", "SC", "SY", "SE",
        "VA", "VCN", "VCP", "VV", "VX",
        "XPN", "XR", "XSA", "XSV", "UNKNOWN", "UNA", "NA", "VSV"
      ]
    }
  ],
  "text": "수강 정정 기간은 언제인가요"
}
```

```text
{
  "tokens": [
    { "token": "수강", … "position": 0 },
    { "token": "정정", … "position": 1 },
    { "token": "기간", … "position": 2 }
  ]
}
```

`은`, `언제`, `이`, `ᆫ가요`가 빠지고 `수강`, `정정`, `기간`만 남습니다.

## 4. Nori 분석기를 넣은 인덱스 만들기

> 📘 개념 [C6. 분석기 = 토크나이저 + 토큰 필터](concept.md#c6-분석기--토크나이저--토큰-필터)

3절에서 시험한 부품을 조립해 `korean_text`라는 분석기를 만들고, `title`과 `text` 필드에 붙인 인덱스를 만듭니다. `settings.analysis`에서 분석기를 정의하고, `mappings.properties`에서 필드가 그 분석기를 쓰도록 지정합니다.

```http Kibana
PUT /rag-nori-nouns-kibana
{
  "settings": {
    "analysis": {
      "tokenizer": {
        "korean_tokenizer": { "type": "nori_tokenizer", "decompound_mode": "discard" }
      },
      "filter": {
        "noun_pos": {
          "type": "nori_part_of_speech",
          "stoptags": [
            "E", "IC", "J", "MAG", "MAJ", "MM", "NP",
            "SF", "SP", "SSC", "SSO", "SC", "SY", "SE",
            "VA", "VCN", "VCP", "VV", "VX",
            "XPN", "XR", "XSA", "XSV", "UNKNOWN", "UNA", "NA", "VSV"
          ]
        }
      },
      "analyzer": {
        "korean_text": {
          "type": "custom",
          "tokenizer": "korean_tokenizer",
          "filter": ["noun_pos", "lowercase"]
        }
      }
    }
  },
  "mappings": {
    "properties": {
      "docid": { "type": "keyword" },
      "title": { "type": "text", "analyzer": "korean_text" },
      "text": { "type": "text", "analyzer": "korean_text" }
    }
  }
}
```

```text
{
  "acknowledged": true,
  "shards_acknowledged": true,
  "index": "rag-nori-nouns-kibana"
}
```

### 인덱스의 분석기로 분석해 보기

인덱스를 만들고 나면 `/인덱스/_analyze`에서 그 인덱스에 정의한 부품과 필드 이름을 쓸 수 있습니다. `_analyze`는 3절처럼 `POST`로 보내도, 여기처럼 `GET`으로 보내도 결과가 같습니다. 세 요청을 하나씩 실행합니다.

```http Kibana
GET /rag-nori-nouns-kibana/_analyze
{
  "tokenizer": "korean_tokenizer",
  "text": "국민대"
}

GET /rag-nori-nouns-kibana/_analyze
{
  "analyzer": "standard",
  "text": ["산원에서", "산원은"]
}

GET /rag-nori-nouns-kibana/_analyze
{
  "field": "text",
  "text": ["산원에서", "산원은"]
}
```

| 요청 | 무엇으로 분석했나 | `tokens[].token` |
| --- | --- | --- |
| 첫 번째 | 인덱스에 정의한 `korean_tokenizer` (`discard`) | `국민` `대` |
| 두 번째 | 기본 분석기 `standard` | `산원에서` `산원은` |
| 세 번째 | `text` 필드의 분석기 `korean_text` | `산원` `산원` |

standard는 조사가 붙은 낱말을 통째로 남기고, `korean_text`는 두 표현을 모두 `산원`으로 만듭니다. 그래서 `text` 필드에 `산원에서`라고 적힌 문서를 `산원은`으로 검색해도 찾을 수 있습니다. 응답에서 두 번째 문자열의 토큰은 `position`이 101(standard)이나 102(`korean_text`)로 건너뜁니다. 목록의 값 사이를 띄운 것이므로 신경 쓰지 않아도 됩니다.

## 5. Python으로 같은 인덱스 만들기

> 📘 개념 [C3. Dev Tools 요청을 Python으로 — 클라이언트 메서드](concept.md#c3-dev-tools-요청을-python으로--클라이언트-메서드) · [C6. 분석기 = 토크나이저 + 토큰 필터](concept.md#c6-분석기--토크나이저--토큰-필터)

[`labs/11_python_nori/nori_index.py`](../../labs/11_python_nori/nori_index.py)는 4절과 같은 설정으로 `rag-nori-nouns-python` 인덱스를 만들고, 매핑과 분석 결과를 출력합니다. 인덱스가 이미 있으면 만들지 않고 매핑만 보여 주므로 여러 번 실행해도 됩니다.

```python file=labs/11_python_nori/nori_index.py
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
```

```bat
uv run labs/11_python_nori/nori_index.py
```

```text
rag-nori-nouns-python 인덱스를 만들었습니다.
{'docid': {'type': 'keyword'},
 'text': {'analyzer': 'korean_text', 'type': 'text'},
 'title': {'analyzer': 'korean_text', 'type': 'text'}}
korean_text 분석 결과: ['수강', '정정', '기간']
```

한 번 더 실행하면 첫 줄이 `rag-nori-nouns-python 인덱스가 이미 있어 새로 만들지 않습니다.`로 바뀌고 나머지는 같습니다. Kibana에서 `GET /rag-nori-nouns-python/_mapping`을 실행해 4절의 인덱스와 같은 매핑인지도 확인합니다.

## 6. 매핑 비교하기 — keyword와 text

> 📘 개념 [C7. 매핑 — keyword와 text](concept.md#c7-매핑--keyword와-text)

분석기를 지정하지 않은 인덱스를 하나 더 만들어, 4절의 Nori 인덱스와 비교합니다. `title`과 `text`에는 기본 분석기 standard가 쓰입니다.

```http Kibana
PUT /rag-mapping-standard
{
  "mappings": {
    "properties": {
      "docid": { "type": "keyword" },
      "title": { "type": "text" },
      "text": { "type": "text" }
    }
  }
}

GET /rag-mapping-standard/_mapping
```

```text
{
  "rag-mapping-standard": {
    "mappings": {
      "properties": {
        "docid": { "type": "keyword" },
        "text": { "type": "text" },
        "title": { "type": "text" }
      }
    }
  }
}
```

`text`와 `title`에 `analyzer`가 없으므로 두 필드는 standard 분석기를 씁니다. 같은 낱말을 두 인덱스의 `text` 필드로 분석해 비교합니다.

```http Kibana
GET /rag-mapping-standard/_analyze
{
  "field": "text",
  "text": ["산원에서", "산원은"]
}
```

결과는 `산원에서`, `산원은` 두 토큰입니다. 4절 세 번째 요청(`rag-nori-nouns-kibana`의 `text` 필드)에서는 `산원`, `산원`이었습니다.

이번에는 문단 ID를 `keyword` 필드와 `text` 필드로 각각 분석합니다.

```http Kibana
GET /rag-mapping-standard/_analyze
{
  "field": "docid",
  "text": "64649#3"
}

GET /rag-mapping-standard/_analyze
{
  "field": "text",
  "text": "64649#3"
}
```

| 필드 | 타입 | `tokens[].token` |
| --- | --- | --- |
| `docid` | `keyword` | `64649#3` |
| `text` | `text` (standard) | `64649` `3` |

`keyword`는 값을 통째로 하나의 토큰으로 두므로, 문단 ID처럼 정확히 같은 값을 찾을 필드에 씁니다.

### 연습 인덱스 정리 (선택)

4~6절의 세 인덱스는 이후 장에서 쓰지 않습니다. 다만 이 장의 직접 해보기 2번에서 `rag-nori-nouns-kibana`를 쓰므로, 지우려면 직접 해보기까지 마친 뒤 다음 요청을 실행합니다. 지우지 않아도 실습에는 지장이 없습니다.

```http Kibana
DELETE /rag-nori-nouns-kibana,rag-nori-nouns-python,rag-mapping-standard
```

## 7. 실습 데이터 읽기 — JSONL

> 📘 개념 [C8. JSONL과 실습 데이터](concept.md#c8-jsonl과-실습-데이터) · [C2. 검색 순위 평가 — 정답지와 세 지표](concept.md#c2-검색-순위-평가--정답지와-세-지표)

3부의 실습 데이터는 교재 저장소의 `data/miracl-ko-small/` 폴더에 들어 있습니다.

```text
data/miracl-ko-small/
├─ corpus.jsonl          검색 대상 문단 1,000개
├─ queries.jsonl         평가 질문 50개
├─ qrels.jsonl           정답지 (질문과 문단 쌍의 관련도)
├─ qrels.tsv             MIRACL 원본 판정 (TREC 형식, 14장)
├─ facets-by-title.json  제목별 주제·문서 유형 (16·17장)
├─ metadata.json         만든 방법과 파일 정보
├─ embeddings/           미리 계산해 둔 문단·질문 벡터 (16~18장)
└─ README.md             데이터 설명 · SOURCE-*.md 원본 데이터 카드
```

VS Code 탐색기에서 `corpus.jsonl`을 열어 봅니다. 한 줄이 문단 하나입니다.

```text
{"docid": "44#0", "title": "우크라이나", "text": "우크라이나(, )는 동유럽의 국가이다. 남쪽과 남동쪽으로는 …"}
{"docid": "44#2", "title": "우크라이나", "text": "…"}
```

[`labs/11_python_nori/read_corpus.py`](../../labs/11_python_nori/read_corpus.py)는 문단 `64649#3`을 찾아 문서 ID와 문단 번호로 나눠 보여 주고, 정답지에서 이 문단을 판정한 질문을 찾습니다. Elasticsearch에 접속하지 않고 파일만 읽습니다.

```python file=labs/11_python_nori/read_corpus.py
"""11장 실습: MIRACL 코퍼스(JSONL)에서 문단 한 건을 읽고, 그 문단을 판정한 질문을 찾는다.

교재 저장소 폴더에서 실행:
    uv run labs/11_python_nori/read_corpus.py
"""

import json
from pathlib import Path
from pprint import pprint

# 이 파일 위치(labs/11_python_nori)에서 두 단계 위가 저장소 폴더다
DATA = Path(__file__).resolve().parents[2] / "data" / "miracl-ko-small"
DOCID = "64649#3"   # 찾을 문단 ID

# 1) corpus.jsonl은 한 줄에 JSON 객체 하나다. 한 줄씩 읽어 딕셔너리로 바꾼다.
with (DATA / "corpus.jsonl").open(encoding="utf-8") as file:
    for line in file:
        row = json.loads(line)
        if row["docid"] == DOCID:
            article_id, chunk_number = row["docid"].rsplit("#", 1)   # "64649#3" → "64649", "3"
            pprint({
                "title": row["title"],
                "article_id": article_id,
                "chunk_index": int(chunk_number),
                "text": row["text"],
            }, sort_dicts=False)
            break
    else:   # break 없이 끝까지 읽었다면 찾지 못한 것이다
        print(f"{DOCID} 문단이 없습니다.")

# 2) 정답지(qrels.jsonl)에서 이 문단을 판정한 질문을 찾고, 질문 문장은 queries.jsonl에서 가져온다
with (DATA / "queries.jsonl").open(encoding="utf-8") as file:
    questions = {q["query_id"]: q["text"] for q in map(json.loads, file)}

with (DATA / "qrels.jsonl").open(encoding="utf-8") as file:
    for line in file:
        judgment = json.loads(line)
        if judgment["docid"] == DOCID:
            qid = judgment["query_id"]
            print(f"\n질문 {qid} | {questions[qid]} | 관련도 {judgment['relevance']}")
```

```bat
uv run labs/11_python_nori/read_corpus.py
```

```text
{'title': '혼다 미나코',
 'article_id': '64649',
 'chunk_index': 3,
 'text': '1967년 7월 31일 오전 11시 17분 도쿄도 이타바시 구 가미아카쓰카 정(현 나리마스)의 나리마스 산원에서 체중 '
         '2.76kg로 태어났다. 출생에 관해서는 라디오에서 방송된 그날 태어난 신생아를 소개하는 코너에서였다. 이 방송은 전국에서 '
         '수신가능했다. 당시 그녀는 도쿄 도 가쓰시카 구 시바마타에 살았지만, 유아였을 무렵 사이타마현 아사카 시로 이사해 이 곳의 '
         '아사카 시라유리 유치원생으로 입학한 후, 줄곧 아사카 시에서 생활했다.'}

질문 1192 | 혼다 미나코의 출생 병원은 어디인가요? | 관련도 1
```

제목 **혼다 미나코**, 원본 문서 ID **64649**, 문단 번호 **3**을 확인합니다. 이 문단은 질문 1192 「혼다 미나코의 출생 병원은 어디인가요?」의 **정답 문단**(관련도 1)입니다. 본문의 「나리마스 산원에서 … 태어났다」가 답의 근거입니다. 이 질문과 문단은 13장과 14장에서 검색하고 채점할 대표 예제입니다.

## 직접 해보기

> 📘 개념 [C3. Dev Tools 요청을 Python으로 — 클라이언트 메서드](concept.md#c3-dev-tools-요청을-python으로--클라이언트-메서드) · [C6. 분석기 = 토크나이저 + 토큰 필터](concept.md#c6-분석기--토크나이저--토큰-필터) · [C8. JSONL과 실습 데이터](concept.md#c8-jsonl과-실습-데이터)

1. `es_basics.py`의 검색어를 `Clothing`에서 `Shoes`로 바꿔 실행하고, 검색된 문서 수를 확인해 보세요.
2. 「국민대학교에서 수강신청을 했다」를 `rag-nori-nouns-kibana`의 `text` 필드와 `standard` 분석기로 각각 분석해 토큰을 비교해 보세요.
3. `read_corpus.py`의 `DOCID`를 `426#4`로 바꿔 실행해 보세요. 이 문단은 어떤 질문에서 관련도 몇으로 판정됐나요? 본문을 읽고 그 판정이 맞는지 생각해 보세요.

<details>
<summary>1번 풀이</summary>

`body`의 `"match": {"category": "Clothing"}`을 `"match": {"category": "Shoes"}`로 바꿉니다. `검색된 문서 수: 2080`이 나오고, `Women's Shoes`나 `Men's Shoes` 분류의 주문이 출력됩니다. 확인했으면 `Clothing`으로 되돌려 둡니다.

</details>

<details>
<summary>2번 풀이</summary>

```http Kibana
GET /rag-nori-nouns-kibana/_analyze
{
  "field": "text",
  "text": "국민대학교에서 수강신청을 했다"
}

GET /rag-nori-nouns-kibana/_analyze
{
  "analyzer": "standard",
  "text": "국민대학교에서 수강신청을 했다"
}
```

`text` 필드(`korean_text`)는 `국민` `대` `학교` `수강` `신청`, standard는 `국민대학교에서` `수강신청을` `했다`입니다. `korean_text`는 조사(`에서`, `을`)와 동사(`했다`)를 버리고 복합어를 나눕니다.

</details>

<details>
<summary>3번 풀이</summary>

`DOCID = "426#4"`로 바꾸면 제목 `불교`, 문서 ID `426`, 문단 번호 `4`가 나오고, 마지막 줄은 `질문 1330 | 불교의 시작은 어디인가? | 관련도 0`입니다. 본문에는 불교가 「현 네팔과 인도 북동부 지방에 있던 마가다(Magadha) 왕국을 중심으로 성립되었다」고 적혀 있습니다. 질문에 답하는 내용인데도 관련 없음(0)으로 판정돼 있습니다. 정답지도 사람이 만든 것이라 틀릴 수 있습니다. 정답지를 검토하고 고치는 방법은 14장에서 다룹니다. 확인했으면 `DOCID`를 `64649#3`으로 되돌려 둡니다.

</details>

## 완료 확인

- [ ] Kibana에서 `kibana_sample_data_ecommerce`를 검색하고, `es_basics.py`가 같은 주문 번호 3건을 출력했다.
- [ ] `_analyze`로 `decompound_mode` 세 가지의 차이와 품사 태그를 확인했다.
- [ ] 품사 필터를 넣은 `_analyze`에서 `수강` `정정` `기간`만 남는 것을 확인했다.
- [ ] `rag-nori-nouns-kibana`(Kibana)와 `rag-nori-nouns-python`(Python) 인덱스를 만들고 매핑이 같은 것을 확인했다.
- [ ] standard와 `korean_text`가 `산원에서`·`산원은`을 다르게 나누는 것을 확인했다.
- [ ] `read_corpus.py`가 문단 `64649#3`과 질문 1192를 출력했다.

## 정리

- Kibana Dev Tools에서 요청을 시험하고, 경로는 메서드와 `index` 인자로, 본문은 딕셔너리로 옮겨 Python에서 실행합니다.
- 한국어 필드는 Nori 토크나이저(`discard`)와 명사 중심 품사 필터로 만든 `korean_text` 분석기로 나눕니다.
- 분석기는 `settings.analysis`에 정의하고 `mappings`에서 필드에 붙입니다. `_analyze`로 결과를 늘 먼저 확인합니다.
- ID는 `keyword`, 본문은 분석기를 지정한 `text`로 매핑합니다.
- 실습 데이터는 `data/miracl-ko-small/`의 JSONL 파일들이고, 질문 1192와 문단 `64649#3`이 3부의 대표 예제입니다.

## 문제가 생겼을 때

> 📘 개념 [C4. Nori 토크나이저와 decompound_mode](concept.md#c4-nori-토크나이저와-decompound_mode) · [C7. 매핑 — keyword와 text](concept.md#c7-매핑--keyword와-text)

| 증상 | 확인할 것 |
| --- | --- |
| `git pull`이 `Your local changes to the following files would be overwritten by merge`로 멈춘다 | 실습하며 고친 파일을 새 버전으로 바꿀 수 없어 멈춘 것입니다. 고친 내용이 필요 없으면 오류에 나온 파일마다 `git restore 파일경로`(예: `git restore labs/11_python_nori/es_basics.py`)로 되돌리고 `git pull`을 다시 실행합니다. `.env`는 Git이 관리하지 않으므로 그대로 남습니다. |
| `uv run`에서 `Failed to spawn: labs/…` | 교재 저장소 폴더 밖에서 실행했습니다. 터미널 줄 앞의 경로가 `rag-search-textbook`으로 끝나는지 보고, 아니면 1장 6절처럼 그 폴더로 옮긴 뒤 다시 실행합니다. |
| `연결 실패`·`인증 실패`·`내 컴퓨터(localhost)에만 접속합니다` | 1장 「문제가 생겼을 때」의 `check_es.py` 항목과 같습니다. Elasticsearch가 켜져 있는지, `.env`가 맞는지 확인합니다. |
| `es_basics.py`가 `인덱스가 없습니다`로 끝난다, 또는 Kibana에서 `index_not_found_exception` | 샘플 데이터를 넣지 않았습니다. 1절의 순서로 **Sample eCommerce orders**를 추가합니다. |
| `_analyze`에서 `failed to find global tokenizer under [nori_tokenizer]`, 또는 인덱스를 만들 때 `Unknown tokenizer type [nori_tokenizer]` | Nori 플러그인이 설치되지 않았습니다. Kibana에서 `GET /_cat/plugins?v`를 실행해 `analysis-nori`가 있는지 봅니다. 없으면 Elasticsearch를 `Ctrl`+`C`로 끄고, 1장 8절의 Nori 설치 명령을 실행한 뒤 다시 켭니다. |
| `PUT /rag-nori-nouns-kibana`에서 `resource_already_exists_exception` | 같은 이름의 인덱스가 이미 있습니다. 설정을 고쳐 다시 만들려면 `DELETE /rag-nori-nouns-kibana`를 먼저 실행합니다. 인덱스의 분석기 설정은 만든 뒤에 그대로 바꿀 수 없습니다. |
| Kibana에서 `parsing_exception` 또는 `json_parse_exception` | 본문 JSON의 쉼표·괄호·따옴표를 확인합니다. 요청 줄(`PUT /…`)과 본문 `{` 사이에 빈 줄이 있으면 본문이 빠진 채 보내집니다. |
| `nori_index.py`를 고쳐 다시 실행했는데 매핑이 그대로다 | 인덱스가 이미 있으면 새로 만들지 않습니다. Kibana에서 `DELETE /rag-nori-nouns-python`을 실행한 뒤 다시 실행합니다. |
| `read_corpus.py`에서 `FileNotFoundError` | 교재 저장소 폴더에서 실행했는지, `data/miracl-ko-small/corpus.jsonl`이 있는지 확인합니다. 없으면 `git pull`로 최신 저장소를 받습니다. |
| `ModuleNotFoundError: No module named 'dotenv'`(또는 `'elasticsearch'`), macOS에서 `zsh: command not found: python` | `python`(macOS는 `python3`)으로 바로 실행하면 저장소의 `.venv`에 설치한 패키지를 쓰지 못합니다. `uv run …`으로 실행합니다. 그래도 나오면 저장소 폴더에서 `uv sync`를 실행합니다. 15장 1절에서 추가 패키지를 설치했다면 `uv sync` 대신 그때와 같은 `uv sync --all-extras`(모델을 돌릴 수 없는 컴퓨터는 `uv sync --extra ui`)를 실행합니다. 그래야 추가 패키지가 지워지지 않습니다. |
