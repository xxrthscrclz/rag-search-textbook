# 13장 실습 · BM25 키워드 검색

이번 장은 질문 하나로 키워드 검색을 조정합니다. 질문은 평가 질문 1192 **「혼다 미나코의 출생 병원은 어디인가요?」**이고, 답의 근거는 「나리마스 **산원**에서 … 태어났다」가 적힌 문단 `64649#3`입니다. 기본 검색에서 이 문단이 몇 위인지 확인하고, 점수를 뜯어본 뒤, 동의어·가산점·`cross_fields`로 순위를 올립니다. 마지막으로 다른 질문에 같은 방법을 적용하고, 하이라이트로 근거 문장을 보여 줍니다.

```mermaid
flowchart LR
    A["기본 검색<br/>5위"] --> B["동의어<br/>병원 → 산원<br/>4위"]
    B --> C["bool.should 가산점<br/>1위"]
    B --> D["cross_fields<br/>1위"]
    D --> H["하이라이트<br/>근거 문장 표시"]
```

## 1. 질문을 토큰으로 나눠 보기

> 📘 개념 [C1. BM25 점수 — 드물수록, 자주 나올수록, 짧을수록](concept.md#c1-bm25-점수--드물수록-자주-나올수록-짧을수록)

인덱스의 문서 수를 확인하고, 질문이 어떤 토큰으로 검색되는지 봅니다.

> [!NOTE]
> 교재와 같은 점수가 나오려면 12장 7절까지 마쳐서, `rag-miracl-ko-bm25` 인덱스에 문단 1,000건이 삭제 표시 없이(`_stats/docs`의 `deleted`가 0) 들어 있어야 합니다. 이 장의 요청은 모두 Kibana Dev Tools에서 실행하고, `compare_queries.py` 스크립트(7·8절, 직접 해보기 1번)만 교재 저장소 폴더를 연 터미널에서 실행합니다. 이 명령은 Windows와 macOS에서 같습니다.

```http Kibana
GET /rag-miracl-ko-bm25/_count

POST /rag-miracl-ko-bm25/_analyze
{
  "analyzer": "korean_text",
  "text": "혼다 미나코의 출생 병원은 어디인가요?"
}
```

```text
{
  "count": 1000,
  …
}

{
  "tokens": [
    { "token": "혼다", "start_offset": 0, "end_offset": 2, "type": "word", "position": 0 },
    { "token": "미나코", "start_offset": 3, "end_offset": 6, "type": "word", "position": 1 },
    { "token": "출생", "start_offset": 8, "end_offset": 10, "type": "word", "position": 3 },
    { "token": "병원", "start_offset": 11, "end_offset": 13, "type": "word", "position": 4 }
  ]
}
```

질문은 `혼다`, `미나코`, `출생`, `병원` 네 토큰으로 검색됩니다. 조사(`의`, `은`)와 대명사 `어디`, 「인가요」는 품사 필터가 버렸습니다. 버린 토큰도 자리 번호는 차지하므로 `position` 2(`의`)가 비어 있고 `출생`이 3입니다. 근거 문단 본문에는 「병원」이 아니라 「산원」이 적혀 있다는 점을 기억해 둡니다.

## 2. 제목과 본문을 함께 검색하기

> 📘 개념 [C2. multi_match와 best_fields — 제목과 본문 중 높은 쪽](concept.md#c2-multi_match와-best_fields--제목과-본문-중-높은-쪽)

`multi_match`로 제목(`title`)과 본문(`text`)을 함께 검색합니다. `analyzer`는 질문을 나눌 분석기입니다.

```http Kibana
GET /rag-miracl-ko-bm25/_search
{
  "size": 10,
  "_source": ["title", "text"],
  "query": {
    "multi_match": {
      "query": "혼다 미나코의 출생 병원은 어디인가요?",
      "fields": ["title", "text"],
      "analyzer": "korean_text"
    }
  }
}
```

```text
{
  …
  "hits": {
    "total": { "value": 23, "relation": "eq" },
    "max_score": 13.818518,
    "hits": [
      {
        "_index": "rag-miracl-ko-bm25",
        "_id": "64649#0",
        "_score": 13.818518,
        "_source": {
          "title": "혼다 미나코",
          "text": "혼다 미나코.(, 본명: 구도 미나코(),
            1967년 7월 31일 ~ 2005년 11월 6일)는 일본의 가수이다. …"
        }
      },
      …
```

응답의 `hits.hits`를 위에서부터 읽으며 각 문단의 `_id`, `_score`, 본문 내용을 표로 정리하면 다음과 같습니다.

| 순위 | `_id` | `_score` | 본문 내용 |
| --- | --- | ---: | --- |
| 1 | `64649#0` | 13.8185 | 소개 (가수, 생몰년) |
| 2 | `64649#24` | 12.0179 | 드라마·영화 출연 |
| 3 | `64649#5` | 11.4756 | 연예계 입문 |
| 4 | `64649#2` | 9.2761 | (제목만 일치) |
| **5** | **`64649#3`** | **9.2761** | **나리마스 산원에서 출생** |
| 6~10 | `64649#7`, `#19`, `#23`, `#28`, `#32` | 9.2761 | (본문 점수가 제목보다 낮음) |

1. 1위 문단의 본문에 혼다 미나코가 태어난 병원이나 산원의 이름이 있나요? 없습니다. 1위는 본문에 `혼다`와 `미나코`(두 번)가 나오는 소개 문단입니다.
2. 근거 문단 `64649#3`은 **5위**, 점수는 **9.2761**입니다. 4~10위가 모두 같은 점수입니다.

> [!NOTE]
> 4~10위는 동점이라 그 안의 순서는 Elasticsearch 내부의 저장 순서를 따릅니다. 12장 7절처럼 `corpus.jsonl` 순서대로 한 번에 색인했다면 교재와 같은 순서가 나옵니다.

## 3. 점수 뜯어보기 — _explain

> 📘 개념 [C1. BM25 점수 — 드물수록, 자주 나올수록, 짧을수록](concept.md#c1-bm25-점수--드물수록-자주-나올수록-짧을수록) · [C2. multi_match와 best_fields — 제목과 본문 중 높은 쪽](concept.md#c2-multi_match와-best_fields--제목과-본문-중-높은-쪽)

`_explain`은 문서 하나가 왜 그 점수를 받았는지 계산 과정을 보여 줍니다. 2절과 같은 `query`를 문단 `64649#3`에 대해 보냅니다. 주소에서는 `#`을 `%23`으로 씁니다.

```http Kibana
GET /rag-miracl-ko-bm25/_explain/64649%233
{
  "query": {
    "multi_match": {
      "query": "혼다 미나코의 출생 병원은 어디인가요?",
      "fields": ["title", "text"],
      "analyzer": "korean_text"
    }
  }
}
```

응답의 `explanation`은 `value`(값)와 `description`(설명), `details`(하위 항목)가 겹겹이 들어 있는 구조입니다. 줄여서 나무 모양으로 나타내면 다음과 같습니다.

```text
9.276079   max of:                                  ← best_fields: 두 필드 중 큰 쪽
├─ 4.63882   sum of:                                ← text 필드
│  └─ 4.63882   weight(text:출생)
│     ├─ 2.2         boost
│     ├─ 4.8938518   idf   (n = 7,  N = 1000)
│     └─ 0.4308579   tf    (freq = 1, k1 = 1.2, b = 0.75, dl = 64, avgdl = 56.418)
└─ 9.276079  sum of:                                ← title 필드
   ├─ 4.557992   weight(title:혼다)
   │  ├─ 2.2         boost
   │  ├─ 4.2255745   idf   (n = 14, N = 991)
   │  └─ 0.49030364  tf    (freq = 1, dl = 2, avgdl = 2.4339051)
   └─ 4.7180877  weight(title:미나코)
      ├─ 2.2         boost
      ├─ 4.3739944   idf   (n = 12, N = 991)
      └─ 0.49030364  tf    (freq = 1, dl = 2, avgdl = 2.4339051)
```

- 본문에서는 `출생`만 일치했습니다. `병원`은 본문에 없어 점수가 없습니다.
- 계산기로 `2.2 × 4.8938518 × 0.4308579`를 계산해 4.63882가 나오는지 확인합니다. 개념 C1의 손 계산 표와 같은 값입니다.
- `title` 점수 9.2761이 `text` 점수 4.6388보다 커서 문서 점수가 됩니다. 제목이 「혼다 미나코」인 다른 문단도 제목 점수가 똑같아 동점이 생겼습니다.

`_explain/64649%230`으로 바꿔 1위 문단도 확인해 봅니다. 본문의 `혼다`(5.8116)와 `미나코`(두 번 나와 8.0069)가 더해진 13.8185가 제목 점수 9.2761보다 큽니다.

## 4. 동의어 검색 분석기 추가하기

> 📘 개념 [C3. 동의어 — 질문과 문서가 다른 말을 쓸 때](concept.md#c3-동의어--질문과-문서가-다른-말을-쓸-때) · [C4. 색인 분석기와 검색 분석기](concept.md#c4-색인-분석기와-검색-분석기)

질문의 「병원」으로 본문의 「산원」도 찾도록 동의어를 더합니다. 저장된 토큰은 그대로 두고, 질문을 나눌 때만 쓰는 검색 분석기 `korean_search_synonyms`를 인덱스에 추가합니다.

### 동의어 세트 만들기

규칙 하나(`병원 => 병원, 산원`)를 담은 동의어 세트 `rag-miracl-ko-bm25-synonyms`를 만듭니다.

```http Kibana
PUT /_synonyms/rag-miracl-ko-bm25-synonyms
{
  "synonyms_set": [
    {
      "id": "birth-hospital",
      "synonyms": "병원 => 병원, 산원"
    }
  ]
}
```

```text
{
  "result": "created",
  "reload_analyzers_details": {
    "_shards": { … },
    "reload_details": []
  }
}
```

`_shards`의 숫자는 컴퓨터마다 다릅니다. 아직 이 세트를 쓰는 분석기가 없어 `reload_details`는 비어 있습니다. 같은 이름의 세트가 이미 있으면 `result`가 `updated`이고, 세트의 규칙 전체가 이 요청의 내용으로 바뀝니다.

### 인덱스를 닫고 분석기를 더한 뒤 다시 열기

분석 설정은 열린 인덱스에서 바꿀 수 없으므로 닫기 → 설정 더하기 → 다시 열기 순서로 세 요청을 실행합니다. 닫혀 있는 동안에는 검색이 안 되므로 쉬지 않고 이어서 실행합니다.

먼저 인덱스를 닫습니다. `"closed": true`가 나오면 닫힌 것입니다.

```http Kibana
POST /rag-miracl-ko-bm25/_close
```

```text
{
  "acknowledged": true,
  "shards_acknowledged": true,
  "indices": { "rag-miracl-ko-bm25": { "closed": true } }
}
```

닫힌 인덱스에 동의어 필터 `search_synonyms`와 검색 분석기 `korean_search_synonyms`를 더합니다.

```http Kibana
PUT /rag-miracl-ko-bm25/_settings
{
  "analysis": {
    "filter": {
      "search_synonyms": {
        "type": "synonym_graph",
        "synonyms_set": "rag-miracl-ko-bm25-synonyms",
        "updateable": true
      }
    },
    "analyzer": {
      "korean_search_synonyms": {
        "type": "custom",
        "tokenizer": "korean_tokenizer",
        "filter": ["noun_pos", "lowercase", "search_synonyms"]
      }
    }
  }
}
```

```text
{
  "acknowledged": true
}
```

마지막으로 인덱스를 다시 엽니다. 이제 다시 검색할 수 있습니다.

```http Kibana
POST /rag-miracl-ko-bm25/_open
```

```text
{
  "acknowledged": true,
  "shards_acknowledged": true
}
```

- `search_synonyms` 필터는 동의어 세트를 가리키고, `updateable: true`라 세트를 고치면 바로 반영됩니다.
- `korean_search_synonyms`는 12장의 `korean_text`(`korean_tokenizer` + `noun_pos` + `lowercase`) 뒤에 동의어 필터를 하나 더 붙인 분석기입니다. 12장에서 정의한 토크나이저와 필터를 이름으로 다시 씁니다.
- 매핑과 저장된 문서는 바뀌지 않았으므로 다시 색인할 필요가 없습니다.

### 두 분석기 비교하기

1절의 `_analyze` 요청에서 `analyzer`만 `korean_search_synonyms`로 바꿔 실행합니다.

```http Kibana
POST /rag-miracl-ko-bm25/_analyze
{
  "analyzer": "korean_search_synonyms",
  "text": "혼다 미나코의 출생 병원은 어디인가요?"
}
```

```text
{
  "tokens": [
    { "token": "혼다", … "type": "word", "position": 0 },
    { "token": "미나코", … "type": "word", "position": 1 },
    { "token": "출생", … "type": "word", "position": 3 },
    { "token": "병원", "start_offset": 11, "end_offset": 13, "type": "SYNONYM", "position": 4 },
    { "token": "산원", "start_offset": 11, "end_offset": 13, "type": "SYNONYM", "position": 4 }
  ]
}
```

`산원`이 더해졌고, 원래 토큰 `병원`도 남아 있습니다. 두 토큰은 같은 자리(`position` 4)에 있고 `type`이 `SYNONYM`입니다.

## 5. 동의어로 다시 검색하기

> 📘 개념 [C3. 동의어 — 질문과 문서가 다른 말을 쓸 때](concept.md#c3-동의어--질문과-문서가-다른-말을-쓸-때)

2절의 검색 요청에서 `analyzer`를 `korean_search_synonyms`로 바꿔 실행합니다.

```http Kibana
GET /rag-miracl-ko-bm25/_search
{
  "size": 10,
  "_source": ["title", "text"],
  "query": {
    "multi_match": {
      "query": "혼다 미나코의 출생 병원은 어디인가요?",
      "fields": ["title", "text"],
      "analyzer": "korean_search_synonyms"
    }
  }
}
```

| 순위 | `_id` | `_score` |
| --- | --- | ---: |
| 1 | `64649#0` | 13.8185 |
| 2 | `64649#24` | 12.0179 |
| 3 | `64649#5` | 11.4756 |
| **4** | **`64649#3`** | **9.7618** |
| 5~10 | `64649#2`, `#7`, `#19`, `#23`, `#28`, `#32` | 9.2761 |

근거 문단이 5위에서 **4위**로, 점수가 9.2761에서 **9.7618**로 올랐습니다. 3절의 `_explain` 요청도 `analyzer`를 바꿔 다시 실행하면 `text` 쪽이 이렇게 바뀝니다.

```text
9.761846   max of:
├─ 9.761846  sum of:                                ← text 필드
│  ├─ 4.63882    weight(text:출생)
│  └─ 5.1230254  weight(Synonym(text:병원 text:산원))
│     ├─ 2.2         boost
│     ├─ 5.4046774   idf   (n = 4, N = 1000)
│     └─ 0.4308579   tf    (termFreq = 1, dl = 64, avgdl = 56.418)
└─ 9.276079  sum of:                                ← title 필드 (3절과 같음)
```

본문의 `산원`이 일치해 본문 점수가 4.6388 + 5.1230 = 9.7618이 되었습니다. 이제 본문 점수가 제목 점수 9.2761보다 커서 문서 점수가 됩니다. 하지만 본문에 이름(`혼다`·`미나코`)이 나오는 1~3위 문단은 넘지 못했습니다.

## 6. 근거 문단 순위 올리기 — 가산점과 cross_fields

> 📘 개념 [C5. bool 쿼리로 가산점 주기](concept.md#c5-bool-쿼리로-가산점-주기) · [C6. cross_fields — 검색어마다 필드를 넘나들며](concept.md#c6-cross_fields--검색어마다-필드를-넘나들며)

### 본문의 출생 장소 표현에 가산점 주기

5절의 `multi_match`를 `bool.must`에 두고, 본문에 `병원`이나 동의어 `산원`이 있으면 점수를 더하는 `match`를 `bool.should`에 둡니다.

```http Kibana
GET /rag-miracl-ko-bm25/_search
{
  "size": 10,
  "_source": ["title", "text"],
  "query": {
    "bool": {
      "must": {
        "multi_match": {
          "query": "혼다 미나코의 출생 병원은 어디인가요?",
          "fields": ["title", "text"],
          "analyzer": "korean_search_synonyms"
        }
      },
      "should": {
        "match": {
          "text": {
            "query": "병원",
            "analyzer": "korean_search_synonyms"
          }
        }
      }
    }
  }
}
```

| 순위 | `_id` | 제목 | `_score` |
| --- | --- | --- | ---: |
| **1** | **`64649#3`** | 혼다 미나코 | **14.8849** |
| 2 | `64649#0` | 혼다 미나코 | 13.8185 |
| 3 | `64649#19` | 혼다 미나코 | 13.4755 |
| 4 | `1877413#1` | 에텔브루크 | 13.1350 |
| 5 | `64649#24` | 혼다 미나코 | 12.0179 |

근거 문단이 9.7618 + 5.1230 = 14.8849로 1위가 됐습니다. 그런데 3위 `64649#19`(백혈병으로 「병원」에 입원)와 4위 `1877413#1`(룩셈부르크 도시의 「병원·학교」)도 함께 올라왔습니다. 가산점은 낱말 「병원」에 주는 것이라, 출생과 관계없는 병원 이야기도 점수를 받습니다.

### 제목과 본문에 흩어진 검색어를 함께 반영하기

5절의 `multi_match`에 `"type": "cross_fields"`만 더합니다.

```http Kibana
GET /rag-miracl-ko-bm25/_search
{
  "size": 10,
  "_source": ["title", "text"],
  "query": {
    "multi_match": {
      "query": "혼다 미나코의 출생 병원은 어디인가요?",
      "type": "cross_fields",
      "fields": ["title", "text"],
      "analyzer": "korean_search_synonyms"
    }
  }
}
```

| 순위 | `_id` | `_score` |
| --- | --- | ---: |
| **1** | **`64649#3`** | **18.8477** |
| 2 | `64649#19` | 13.4755 |
| 3 | `64649#0` | 11.0339 |
| 4 | `64649#24` | 10.2403 |

`_explain`으로 보면 검색어마다 일치한 필드의 점수가 더해져 있습니다.

```text
18.847713  sum of:
├─ 4.557992    max of: weight(title:혼다)
├─ 4.7180877   max of: weight(title:미나코)
├─ 4.63882     max of: weight(text:출생)
└─ 4.9328127   max of: weight(text:산원)
```

| 검색 방식 | `64649#3` 순위 | `_score` |
| --- | ---: | ---: |
| 동의어 · 기본 `multi_match` | 4위 | 9.7618 |
| 본문 일치에 `bool.should` 가산점 | 1위 | 14.8849 |
| `multi_match`의 `cross_fields` | 1위 | 18.8477 |

`cross_fields` 요청의 `analyzer`를 `korean_text`로 바꿔 실행해 봅니다. 동의어가 없어 `산원` 점수가 빠지지만, `혼다`·`미나코`·`출생`만으로 13.9149가 되어 여전히 1위입니다. 이 질문에서는 제목과 본문의 단서를 합치는 것이 동의어보다 큰 효과를 냅니다.

## 7. 네 가지 검색을 한 번에 비교하기

> 📘 개념 [C2. multi_match와 best_fields — 제목과 본문 중 높은 쪽](concept.md#c2-multi_match와-best_fields--제목과-본문-중-높은-쪽) · [C6. cross_fields — 검색어마다 필드를 넘나들며](concept.md#c6-cross_fields--검색어마다-필드를-넘나들며)

[`labs/13_bm25/compare_queries.py`](../../labs/13_bm25/compare_queries.py)는 2절, 5절, 6절의 네 가지 검색을 차례로 보내고, 근거 문단의 순위와 점수, 1위 문단을 한 줄씩 출력합니다. 질문과 근거 문단, 가산점 낱말을 옵션으로 바꿀 수 있어 8절에서 다른 질문에도 씁니다. 4절의 `korean_search_synonyms` 분석기를 쓰므로 4절을 마친 뒤 실행합니다. 접속 부분은 11장 2절과 같습니다. 인증서 검증을 끄므로(`verify_certs=False`) `ES_URL`이 `localhost`가 아니면 접속하지 않고 멈춥니다. 다른 컴퓨터의 서버에 접속할 때는 `ca_certs`로 인증서를 확인합니다(1장 C13).

```python file=labs/13_bm25/compare_queries.py
"""13장 실습: 같은 질문을 네 가지 BM25 검색으로 보내, 근거 문단의 순위를 비교한다.

교재 저장소 폴더에서 실행:
    uv run labs/13_bm25/compare_queries.py
다른 질문은 위 명령 뒤에 옵션을 한 줄로 이어 붙인다 (13장 실습 8절):
    --question "불교는 누가 창건했나요?" --target "426#4" --boost-word 창건
"""

import argparse
import os
import sys
from urllib.parse import urlparse

from dotenv import load_dotenv
from elasticsearch import AuthenticationException, BadRequestError, Elasticsearch, NotFoundError
from elasticsearch import ConnectionError as ESConnectionError

INDEX = "rag-miracl-ko-bm25"
TOP_K = 10

parser = argparse.ArgumentParser(description="BM25 검색 방식별로 근거 문단의 순위를 비교한다")
parser.add_argument("--question", default="혼다 미나코의 출생 병원은 어디인가요?", help="검색할 질문")
parser.add_argument("--target", default="64649#3", help="순위를 확인할 근거 문단 ID")
parser.add_argument("--boost-word", default="병원", help="bool.should로 가산점을 줄 낱말")
args = parser.parse_args()


def multi_match(analyzer, match_type="best_fields"):
    """제목과 본문을 함께 찾는 multi_match 쿼리 (13장 2·5·6절의 요청 본문)"""
    return {
        "multi_match": {
            "query": args.question,
            "type": match_type,
            "fields": ["title", "text"],
            "analyzer": analyzer,
        }
    }


# 검색 방식 이름 → 쿼리
QUERIES = {
    "multi_match, korean_text": multi_match("korean_text"),
    "multi_match, 동의어": multi_match("korean_search_synonyms"),
    "bool.should 가산점, 동의어": {
        "bool": {
            "must": multi_match("korean_search_synonyms"),
            "should": {
                "match": {"text": {"query": args.boost_word, "analyzer": "korean_search_synonyms"}},
            },
        }
    },
    "cross_fields, 동의어": multi_match("korean_search_synonyms", "cross_fields"),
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
    es.info()
except AuthenticationException:
    sys.exit("인증 실패: .env의 ES_USERNAME, ES_PASSWORD를 확인하세요.")
except ESConnectionError:
    sys.exit(f"연결 실패: Elasticsearch가 켜져 있는지, 주소({os.environ['ES_URL']})가 맞는지 확인하세요.")

print(f"질문 | {args.question}")
print(f"근거 문단 {args.target} · bool.should 낱말 「{args.boost_word}」 · 상위 {TOP_K}건\n")
print("순위    _score  1위 문단     검색 방식")   # 글자 폭이 제각각인 이름은 맨 뒤에 둔다
for name, query in QUERIES.items():
    try:
        response = es.search(index=INDEX, body={"size": TOP_K, "_source": False, "query": query})
    except NotFoundError:
        sys.exit(f"인덱스 {INDEX}가 없습니다. 12장 실습으로 먼저 색인하세요.")
    except BadRequestError as e:
        if e.error == "index_closed_exception":   # e.error: 응답의 오류 종류(error.type)
            sys.exit(f"인덱스 {INDEX}가 닫혀 있습니다. Kibana에서 POST /{INDEX}/_open을 실행하세요.")
        sys.exit("검색 분석기 korean_search_synonyms가 없습니다. 13장 실습 4절에서 먼저 추가하세요.")
    hits = response["hits"]["hits"]
    found = [(rank, hit["_score"]) for rank, hit in enumerate(hits, start=1) if hit["_id"] == args.target]
    rank, score = found[0] if found else (None, None)
    rank_text = f"{rank:>2}위" if rank else "없음"   # 없음: 상위 10건 안에 없다
    score_text = f"{score:.4f}" if score else "-"
    top_id = hits[0]["_id"] if hits else "-"
    print(f"{rank_text}  {score_text:>8}  {top_id:<11}  {name}")

es.close()
```

| 부분 | 하는 일 |
| --- | --- |
| `multi_match()` | 분석기와 방식(`best_fields`/`cross_fields`)을 받아 2·5·6절의 `multi_match` 본문을 만듭니다. |
| `QUERIES` | 검색 방식 이름과 쿼리를 짝지은 딕셔너리. 6절의 `bool` 쿼리도 그대로 옮겼습니다. |
| `"_source": False` | 순위만 보면 되므로 문서 본문은 받지 않습니다. |
| `found` | 상위 10건 중 `_id`가 근거 문단인 것의 순위와 점수 |
| `except BadRequestError` | 인덱스가 닫혀 있으면(`index_closed_exception`) `_open` 실행을, 그 밖의 오류에는 4절의 분석기 추가를 안내하고 끝냅니다. |

교재 저장소 폴더를 연 터미널에서 실행합니다. 명령은 Windows와 macOS에서 같습니다.

```bat
uv run labs/13_bm25/compare_queries.py
```

```text
질문 | 혼다 미나코의 출생 병원은 어디인가요?
근거 문단 64649#3 · bool.should 낱말 「병원」 · 상위 10건

순위    _score  1위 문단     검색 방식
 5위    9.2761  64649#0      multi_match, korean_text
 4위    9.7618  64649#0      multi_match, 동의어
 1위   14.8849  64649#3      bool.should 가산점, 동의어
 1위   18.8477  64649#3      cross_fields, 동의어
```

2~6절에서 Kibana로 확인한 순위·점수와 같은지 비교합니다.

## 8. 다른 질문에 적용해 보기

> 📘 개념 [C7. 키워드 반복과 단어 빈도의 포화](concept.md#c7-키워드-반복과-단어-빈도의-포화) · [C3. 동의어 — 질문과 문서가 다른 말을 쓸 때](concept.md#c3-동의어--질문과-문서가-다른-말을-쓸-때)

이번 질문은 **「불교는 누가 창건했나요?」**이고, 근거 문단은 「싯다르타 고타마에 의해 창시되었으며」가 적힌 `426#4`입니다. 평가 질문 50개에는 없는 연습용 질문입니다(평가셋의 비슷한 질문은 1330 「불교의 시작은 어디인가?」).

1. 2절의 요청에서 `query`를 이 질문으로 바꿔 검색하고, `426#4`가 Top 10에서 몇 위인지 기록합니다.

   | 순위 | `_id` | 제목 | `_score` |
   | --- | --- | --- | ---: |
   | 1 | `261019#1` | 불교의 역사 | 7.2980 |
   | 2 | `261019#0` | 불교의 역사 | 7.0263 |
   | 3 | `261019#32` | 불교의 역사 | 6.5748 |
   | 4 | `426#0` | 불교 | 6.5692 |
   | 5 | `9724#5` | 한국의 불교 | 6.4695 |
   | 6 | `722600#0` | 샴발라 | 6.4450 |
   | 7 | `1374313#0` | 그리스불교 | 6.4101 |
   | 8 | `263924#2` | 한국의 불교 사상 | 6.3255 |
   | 9 | `261019#11` | 불교의 역사 | 6.1359 |
   | **10** | **`426#4`** | **불교** | **5.8728** |

2. 근거 문단을 꺼내 읽고, 불교를 세운 일을 질문과 본문이 각각 어떤 낱말로 표현하는지 찾습니다.

   ```http Kibana
   GET /rag-miracl-ko-bm25/_doc/426%234
   ```

   질문은 「**창건**했나요」, 본문은 「**창시**되었으며」입니다. `_analyze`로 두 표현이 어떤 토큰이 되는지 확인합니다.

   ```http Kibana
   POST /rag-miracl-ko-bm25/_analyze
   {
     "analyzer": "korean_text",
     "text": "불교는 누가 창건했나요?"
   }

   POST /rag-miracl-ko-bm25/_analyze
   {
     "analyzer": "korean_text",
     "text": "싯다르타 고타마에 의해 창시되었으며"
   }
   ```

   질문은 `불교` `창건`, 본문 구절은 `싯다르타` `타마` `창시`입니다. `창건`과 `창시`가 다른 토큰이라 일치하지 않습니다. 「창건」은 문단 1,000개 어디에도 없어서, 이 질문은 사실상 `불교` 한 낱말로 검색됩니다.

3. 7절의 스크립트를 이 질문으로 실행합니다. 질문에 띄어쓰기와 `?`가 있으므로 반드시 큰따옴표로 감쌉니다. 명령은 옵션까지 모두 한 줄에 이어서 입력합니다.

   ```bat
   uv run labs/13_bm25/compare_queries.py --question "불교는 누가 창건했나요?" --target "426#4" --boost-word 창건
   ```

   ```text
   질문 | 불교는 누가 창건했나요?
   근거 문단 426#4 · bool.should 낱말 「창건」 · 상위 10건

   순위    _score  1위 문단     검색 방식
   10위    5.8728  261019#1     multi_match, korean_text
   10위    5.8728  261019#1     multi_match, 동의어
   10위    5.8728  261019#1     bool.should 가산점, 동의어
   없음         -  261019#1     cross_fields, 동의어
   ```

   지금의 동의어 규칙은 「병원」에만 적용되므로 동의어를 써도 순위가 그대로입니다. `cross_fields`에서는 오히려 Top 10 밖으로 밀려났습니다. 순위를 올리는 방법은 직접 해보기 1번에서 찾아봅니다.

### 번외 · 검색어 반복과 BM25 점수

기본 검색 1위 `261019#1`은 왜 1위일까요? `_explain`으로 확인합니다.

```http Kibana
GET /rag-miracl-ko-bm25/_explain/261019%231
{
  "query": {
    "multi_match": {
      "query": "불교는 누가 창건했나요?",
      "fields": ["title", "text"],
      "analyzer": "korean_text"
    }
  }
}
```

```text
7.2980046  max of:
├─ 4.808029   sum of:                               ← title 필드
│  └─ 4.808029   weight(title:불교)
└─ 7.2980046  sum of:                               ← text 필드
   └─ 7.2980046  weight(text:불교)   score(freq=9.0)
      ├─ 2.2         boost
      ├─ 3.7100816   idf   (n = 24, N = 1000)
      └─ 0.89412445  tf    (freq = 9, dl = 48, avgdl = 56.418)
```

이 문단의 본문에는 「불교」가 **9번**(`freq=9.0`) 나옵니다. 「상좌부 불교대승 불교티베트 불교」처럼 낱말이 나열된 곳도 있습니다. 창시자 이름은 없지만, 반복된 `불교` 덕분에 본문 점수 7.2980으로 1위입니다. 반면 근거 문단 `426#4`는 본문에 `불교`가 2번 나와 본문 점수가 4.4075입니다. 그래서 제목 「불교」의 점수 5.8728이 문서 점수가 되어 10위입니다. 9번 반복이 9배가 아니라 1.85배의 점수를 내는 이유(포화)는 개념 C7에 있습니다.

## 9. 하이라이트로 근거 문장 보여 주기

> 📘 개념 [C9. 하이라이트 — 근거 문장을 보여 주기](concept.md#c9-하이라이트--근거-문장을-보여-주기) · [C8. SEO·AEO·GEO — 질문에 답하는 글](concept.md#c8-seoaeogeo--질문에-답하는-글)

검색 결과와 함께 질문에 답하는 문장을 보여 주면, 사용자는 문단 전체를 읽지 않고도 근거를 확인할 수 있습니다. 6절의 `cross_fields` 검색에 `highlight`를 더합니다. 순위는 그대로 `cross_fields`로 매기고, 본문에서 강조할 곳은 `highlight_query`로 `병원`(동의어 `산원` 포함)이 일치한 곳을 고릅니다.

```http Kibana
GET /rag-miracl-ko-bm25/_search
{
  "size": 3,
  "_source": ["title"],
  "query": {
    "multi_match": {
      "query": "혼다 미나코의 출생 병원은 어디인가요?",
      "type": "cross_fields",
      "fields": ["title", "text"],
      "analyzer": "korean_search_synonyms"
    }
  },
  "highlight": {
    "pre_tags": ["<em>"],
    "post_tags": ["</em>"],
    "fields": {
      "text": {
        "fragment_size": 100,
        "number_of_fragments": 1,
        "highlight_query": {
          "match": {
            "text": {
              "query": "병원",
              "analyzer": "korean_search_synonyms"
            }
          }
        }
      }
    }
  }
}
```

```text
{
  …
    "hits": [
      {
        …
        "_id": "64649#3",
        "_score": 18.847713,
        "_source": { "title": "혼다 미나코" },
        "highlight": {
          "text": ["1967년 7월 31일 오전 11시 17분 도쿄도 이타바시 구 가미아카쓰카
            정(현 나리마스)의 나리마스 <em>산원</em>에서 체중 2.76kg로 태어났다."]
        }
      },
      {
        …
        "_id": "64649#19",
        "_score": 13.475479,
        "_source": { "title": "혼다 미나코" },
        "highlight": {
          "text": ["2004년 말 무렵부터 감기와 비슷한 증상이 좀처럼 낫지 않아
            2005년 1월 <em>병원</em>에서 정밀 검사 결과 급성 골수성 백혈병으로
            병명이 확인되어 입원한다. 3번에 걸친 화학요법 후,"]
        }
      },
      {
        …
        "_id": "64649#0",
        "_score": 11.033886,
        "_source": { "title": "혼다 미나코" }
      }
    ]
```

- 1위 문단의 조각에서 답 「나리마스 산원」이 바로 보입니다. Dev Tools 응답에서는 강조 부분이 `<em>…</em>` 태그가 붙은 문자열로 보입니다.
- 2위 문단의 조각을 읽으면 출생이 아니라 입원한 병원이라는 것을 바로 알 수 있습니다.
- 3위 문단은 본문에 `병원`도 `산원`도 없어 `highlight`가 없습니다.

`highlight_query` 부분(`"highlight_query": { … }`)을 지우고 다시 실행하면, Elasticsearch는 점수용 쿼리의 낱말로 강조할 곳을 고릅니다. 1위 문단의 조각이 「`<em>출생</em>에 관해서는` 라디오에서 방송된 그날 태어난 신생아를 소개하는 코너에서였다. …」로 바뀝니다. 답이 있는 문장을 보여 주려면 무엇을 강조할지 따로 정하는 편이 낫습니다.

## 직접 해보기

> 📘 개념 [C3. 동의어 — 질문과 문서가 다른 말을 쓸 때](concept.md#c3-동의어--질문과-문서가-다른-말을-쓸-때) · [C9. 하이라이트 — 근거 문장을 보여 주기](concept.md#c9-하이라이트--근거-문장을-보여-주기) · [C8. SEO·AEO·GEO — 질문에 답하는 글](concept.md#c8-seoaeogeo--질문에-답하는-글)

1. 8절의 불교 질문에서 근거 문단 `426#4`의 순위를 올려 보세요. 이 장에서 배운 방법 중 무엇을 쓸 수 있나요? 쓴 방법과 적용 전후 순위를 `compare_queries.py`로 기록하세요.
2. 「불교는 누가 창건했나요?」에 출처를 붙여 답한다면, 기본 검색 1위 `261019#1`과 근거 문단 `426#4` 중 어느 쪽을 인용해야 할까요? 두 문단에 하이라이트를 걸어 비교해 보세요.
3. 개념 C8의 식당 문구 A와 B를 연습 인덱스 `rag-seo-demo`에 넣고, 「강남역 점심 맛집」과 「강남역 근처에서 1인 2만 원 이하로 점심을 먹을 수 있나요?」로 각각 검색해 어느 문구가 위에 오는지 비교해 보세요.

<details>
<summary>1번 풀이</summary>

질문의 「창건」과 본문의 「창시」를 잇는 동의어 규칙을 더합니다. 동의어 세트에 규칙 하나만 더하면 되고, `updateable` 필터라 인덱스를 닫을 필요가 없습니다.

```http Kibana
PUT /_synonyms/rag-miracl-ko-bm25-synonyms/founding
{
  "synonyms": "창건 => 창건, 창시"
}
```

```text
{
  "result": "created",
  "reload_analyzers_details": {
    "_shards": { … },
    "reload_details": [
      { "index": "rag-miracl-ko-bm25", "reloaded_analyzers": ["korean_search_synonyms"], … }
    ]
  }
}
```

`reloaded_analyzers`에 `korean_search_synonyms`가 보이면 바로 반영된 것입니다. `korean_search_synonyms`로 질문을 분석하면 `불교` `창건` `창시`가 나옵니다. 8절 3번과 같은 한 줄 명령으로 스크립트를 다시 실행합니다.

```bat
uv run labs/13_bm25/compare_queries.py --question "불교는 누가 창건했나요?" --target "426#4" --boost-word 창건
```

```text
질문 | 불교는 누가 창건했나요?
근거 문단 426#4 · bool.should 낱말 「창건」 · 상위 10건

순위    _score  1위 문단     검색 방식
10위    5.8728  261019#1     multi_match, korean_text
 2위    8.8051  967709#0     multi_match, 동의어
 3위   13.2027  967709#0     bool.should 가산점, 동의어
 2위    9.2212  967709#0     cross_fields, 동의어
```

동의어를 쓰는 세 방식에서 근거 문단이 10위 밖·10위에서 2~3위로 올랐습니다. 새 1위 `967709#0`(「고타마 붓다의 보리수」)도 본문 첫 문장에 「불교의 창시자 석가모니가 …」가 나오는 문단이라, 이 질문의 답이 될 수 있습니다. 동의어 대신 `bool.should`에 `창시`를 직접 넣어도(`--boost-word 창시`) 순위를 올릴 수 있지만, 질문마다 낱말을 골라야 합니다.

</details>

<details>
<summary>2번 풀이</summary>

두 문단만 골라(`filter`의 `ids`) 하이라이트를 봅니다. 1번 풀이의 규칙을 더했다면 `창시`도 강조됩니다.

```http Kibana
GET /rag-miracl-ko-bm25/_search
{
  "_source": false,
  "query": {
    "bool": {
      "must": {
        "multi_match": {
          "query": "불교는 누가 창건했나요?",
          "fields": ["title", "text"],
          "analyzer": "korean_search_synonyms"
        }
      },
      "filter": { "ids": { "values": ["261019#1", "426#4"] } }
    }
  },
  "highlight": {
    "fields": {
      "text": { "fragment_size": 80, "number_of_fragments": 1 }
    }
  }
}
```

```text
      {
        "_id": "426#4",
        "_score": 8.805063,
        "highlight": {
          "text": [
            "역사적으로 <em>불교</em>는 기원전 6세기경 샤카족의 왕자로 태어난
              싯다르타 고타마(Siddhārtha Gautama)에 의해 <em>창시</em>되었으며
              현 네팔과 인도"
          ]
        }
      },
      {
        "_id": "261019#1",
        "_score": 7.2980046,
        "highlight": {
          "text": [
            "역사적으로 <em>불교</em>에는 많은 종파와 <em>불교</em> 운동이 있었는데,
              원시 <em>불교</em>를 제외할 때 상좌부 <em>불교</em>대승
              <em>불교</em>티베트 <em>불교</em>의 전통이 특히 중요하며 현재에까지"
          ]
        }
      }
```

인용할 문단은 `426#4`입니다. 「싯다르타 고타마에 의해 창시」라는, 질문에 직접 답하는 문장이 있습니다. `261019#1`은 `불교`가 여러 번 강조될 뿐 누가 세웠는지는 없습니다. 점수가 높은 문단이 아니라 **답을 담은 문단**을 근거로 써야 합니다.

</details>

<details>
<summary>3번 풀이</summary>

내장 Nori 분석기 `nori`를 쓰는 연습 인덱스를 만들고 두 문구를 넣습니다. B는 문구가 길어 두 문장을 배열로 나눠 넣습니다. `text` 필드는 배열의 문장을 모두 한 필드로 색인하므로, 한 문자열로 넣을 때와 점수가 같습니다. 마지막 B에 붙인 `?refresh=wait_for`는 두 문서가 검색에 보일 때까지 기다리게 합니다(12장 C6).

```http Kibana
PUT /rag-seo-demo
{
  "mappings": {
    "properties": {
      "text": { "type": "text", "analyzer": "nori" }
    }
  }
}

PUT /rag-seo-demo/_doc/A
{ "text": "강남역 맛집, 강남 점심 맛집, 강남역 점심 추천" }

PUT /rag-seo-demo/_doc/B?refresh=wait_for
{
  "text": [
    "강남역 3번 출구에서 도보 5분입니다.",
    "평일 11시 30분부터 14시까지 점심 정식을 1인 18,000원에 판매합니다."
  ]
}

GET /rag-seo-demo/_search
{
  "query": { "match": { "text": "강남역 점심 맛집" } }
}

GET /rag-seo-demo/_search
{
  "query": {
    "match": {
      "text": "강남역 근처에서 1인 2만 원 이하로 점심을 먹을 수 있나요?"
    }
  }
}
```

| 검색어 | 1위 | 2위 |
| --- | --- | --- |
| 강남역 점심 맛집 | A (2.9651) | B (0.4813) |
| 강남역 근처에서 1인 2만 원 이하로 점심을 먹을 수 있나요? | B (2.3112) | A (0.8618) |

키워드를 나열한 A는 짧은 키워드 검색에서는 이기지만, 자연어 질문에서는 `1`·`인`·`원`까지 일치하는 B가 위에 옵니다. 그리고 질문에 실제로 답할 수 있는 문구는 B뿐입니다. 확인했으면 연습 인덱스를 지웁니다.

```http Kibana
DELETE /rag-seo-demo
```

</details>

## 완료 확인

- [ ] 기본 `multi_match` 검색에서 근거 문단 `64649#3`이 5위(9.2761)인 것을 확인했다.
- [ ] `_explain`의 `출생` 점수 4.63882를 `boost × idf × tf`로 계산해 맞춰 봤다.
- [ ] 동의어 세트를 만들고, 인덱스를 닫았다 열어 `korean_search_synonyms` 분석기를 더했다.
- [ ] 동의어 검색에서 4위(9.7618), `bool.should`와 `cross_fields`에서 1위가 되는 것을 확인했다.
- [ ] `compare_queries.py`의 출력이 Kibana에서 확인한 순위·점수와 같다.
- [ ] 불교 질문에서 「창건」과 「창시」가 다른 토큰인 것을 확인하고, 순위를 올리는 방법을 시도했다.
- [ ] 하이라이트로 「`나리마스 <em>산원</em>에서`」 조각을 확인했다.

## 정리

- 질문 1192의 근거 문단은 기본 검색에서 5위였습니다. 제목 점수만 같은 문단들과 동점이었기 때문입니다.
- 동의어 「병원 → 산원」을 검색 분석기에 더해 4위로, `bool.should` 가산점이나 `cross_fields`로 1위로 올렸습니다.
- 가산점은 「병원」이 들어간 관계없는 문단도 함께 올렸고, `cross_fields`는 낱말을 따로 고르지 않고도 제목과 본문의 단서를 합쳤습니다.
- 불교 질문처럼 질문과 근거가 다른 낱말(창건·창시)을 쓰면 키워드 검색은 근거를 찾기 어렵고, 같은 낱말을 반복한 문단이 위에 올 수 있습니다.
- 점수가 높은 문단보다 질문에 답하는 문단이 인용할 근거이며, 하이라이트로 그 문장을 보여 줄 수 있습니다.
- 한 질문에서 좋아진 방법이 전체 질문에서도 좋은지는 14장에서 질문 50개로 평가합니다.

## 문제가 생겼을 때

> 📘 개념 [C4. 색인 분석기와 검색 분석기](concept.md#c4-색인-분석기와-검색-분석기) · [C2. multi_match와 best_fields — 제목과 본문 중 높은 쪽](concept.md#c2-multi_match와-best_fields--제목과-본문-중-높은-쪽)

| 증상 | 확인할 것 |
| --- | --- |
| 점수가 교재와 조금 다르다 (예: 9.2761이 아니라 9.3088) | 덮어쓴 옛 문서가 통계에 남아 있습니다. `GET /rag-miracl-ko-bm25/_stats/docs`의 `deleted`를 보고, 0이 아니면 12장 7절대로 다시 색인한 뒤 4절부터 다시 합니다. |
| 순위가 교재와 한두 칸 다르지만 점수는 같다 | 동점 문단끼리의 순서입니다. 12장 7절처럼 `corpus.jsonl` 전체를 한 번에 색인하면 교재와 같아집니다. |
| `_settings`에서 `Can't update non dynamic settings … for open indices` | 인덱스를 닫지 않았습니다. `POST /rag-miracl-ko-bm25/_close`를 먼저 실행합니다. |
| 검색에서 `index_closed_exception`, 또는 스크립트가 `인덱스 rag-miracl-ko-bm25가 닫혀 있습니다.`로 끝난다 | 4절에서 닫은 인덱스를 다시 열지 않았습니다. Kibana에서 `POST /rag-miracl-ko-bm25/_open`을 실행합니다. |
| `korean_search_synonyms`로 분석했는데 `산원`이 더해지지 않는다 | 분석기가 가리키는 동의어 세트가 없으면 오류 없이 동의어가 빠진 채로 만들어집니다. `GET /_synonyms/rag-miracl-ko-bm25-synonyms`로 세트가 있는지, 이름이 `_settings`의 `synonyms_set`과 같은지 확인합니다. 없으면 4절의 `PUT /_synonyms/…`를 실행합니다. 그 응답의 `reloaded_analyzers`에 `korean_search_synonyms`가 보이면 인덱스를 닫지 않아도 바로 반영됩니다. |
| `analyzer [korean_search_synonyms] not found` 또는 스크립트가 `검색 분석기 korean_search_synonyms가 없습니다.`로 끝난다 | 4절의 분석기 추가를 하지 않았거나, 12장 7절에서 인덱스를 다시 만든 뒤 4절을 다시 하지 않았습니다. 4절을 실행합니다. |
| Kibana 밖(`curl` 등)에서 보낸 `_explain/64649#3`이 `"matched": false`이거나 문서를 찾지 못한다 | 주소의 `#` 뒤가 잘렸습니다. `#`을 `%23`으로 바꿉니다(`64649%233`). |
| `uv run`에서 `Failed to spawn: labs/…` | 교재 저장소 폴더 밖에서 실행했습니다. 터미널 줄 앞의 경로가 `rag-search-textbook`으로 끝나는지 보고, 아니면 1장 6절처럼 그 폴더로 옮긴 뒤 다시 실행합니다. |
| `연결 실패`·`인증 실패`·`내 컴퓨터(localhost)에만 접속합니다` | 1장 「문제가 생겼을 때」의 `check_es.py` 항목과 같습니다. Elasticsearch가 켜져 있는지, `.env`가 맞는지 확인합니다. |
| `compare_queries.py`가 `error: unrecognized arguments`로 끝난다, 또는 macOS에서 `zsh: no matches found: …?` | `--question`의 질문을 큰따옴표로 감싸지 않았습니다. 따옴표가 없으면 질문이 띄어쓰기마다 다른 인자로 나뉘고, macOS 터미널(zsh)은 따옴표 밖의 `?`를 파일 이름 패턴으로 읽습니다. `--question "불교는 누가 창건했나요?"`처럼 감쌉니다. |
| `compare_queries.py`가 `error: argument --boost-word: expected one argument`(또는 `--target`)로 끝나고, 남은 부분(`창건` 등)을 명령으로 찾지 못했다는 오류가 이어진다 | 명령을 여러 줄로 나눠 붙여 넣어서 줄마다 따로 실행됐습니다. 명령 전체를 한 줄로 이어 다시 실행합니다. |
| 8절 3번의 출력에서 동의어를 쓰는 세 방식이 이미 2~3위다 | 직접 해보기 1번의 `창건` 규칙이 세트에 들어 있습니다(`GET /_synonyms/rag-miracl-ko-bm25-synonyms`에 `founding`이 보임). 직접 해보기 1번을 먼저 했다면 그 풀이의 출력과 같게 나오는 것이 정상입니다. |
| 동의어 규칙을 고쳤는데 결과가 그대로다 | 규칙을 고친 응답의 `reloaded_analyzers`에 `korean_search_synonyms`가 있는지 봅니다. 검색 요청의 `analyzer`가 `korean_text`라면 동의어가 쓰이지 않습니다. |
