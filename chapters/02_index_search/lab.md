# 2장 실습 · 색인과 검색 기초

1장에서 설치한 Elasticsearch에 문서를 직접 넣고, 고치고, 지우고, 검색해 봅니다. 요청은 모두 **Kibana Dev Tools**에서 보내고, 마지막에 같은 검색을 **Python**으로 다시 실행합니다.

> 📘 개념 [C1. 클러스터·인덱스·문서·필드](concept.md#c1-클러스터인덱스문서필드)

| 이 장에서 만드는 인덱스 | 쓰는 곳 |
| --- | --- |
| `index1` | 인덱스 만들기·지우기 연습 (바로 지움) |
| `index2` | 문서 CRUD·벌크 연습 |
| `term_match_index` | text 필드의 색인 모양, match와 term 비교 |
| `multifield_index` | 직접 해보기 |

실습하는 동안 Elasticsearch와 Kibana가 켜져 있어야 합니다. 1장을 마친 뒤 터미널을 닫았거나 컴퓨터를 다시 켰다면 1장 8·9절과 같은 명령으로 다시 켭니다. 먼저 터미널을 하나 열어 Elasticsearch를 켭니다.

```bat Windows
cd /d C:\elk\elasticsearch-8.19.21\bin
.\elasticsearch.bat
```

```bash macOS
cd ~/elk/elasticsearch-8.19.21
./bin/elasticsearch
```

Elasticsearch 터미널은 그대로 두고 **터미널을 하나 더** 열어 Kibana를 켭니다. 두 번째부터는 보안 안내나 등록 과정 없이 바로 켜집니다.

```bat Windows
cd /d C:\elk\kibana-8.19.21\bin
.\kibana.bat
```

```bash macOS
cd ~/elk/kibana-8.19.21
./bin/kibana
```

Kibana는 켜지는 데 1~3분 걸립니다. 브라우저에서 `http://localhost:5601`을 열고, 로그인 화면이 나오면 `elastic` 계정과 1장 10절에서 정한 비밀번호로 로그인합니다. 그다음 **☰ → Management → Dev Tools**를 엽니다. 두 터미널은 실습 내내 켜 둡니다.

> [!NOTE]
> 이 장을 처음부터 다시 할 때는 10절의 `DELETE` 요청을 먼저 실행해 이 장의 인덱스를 지우고 시작합니다. 인덱스가 남아 있으면 `_version`이나 건수가 교재와 다르게 나옵니다.

> [!TIP]
> Dev Tools에서는 커서가 놓인 요청 **하나만** 실행됩니다(`Ctrl`+`Enter`, macOS는 `Cmd`+`Enter`). 코드 상자에 요청이 여러 개 있으면 모두 붙여 넣은 뒤 위에서부터 차례로 커서를 옮겨 가며 실행합니다. `#`으로 시작하는 줄은 설명(주석)이라 실행되지 않습니다.

## 1. 인덱스 목록 보기

> 📘 개념 [C1. 클러스터·인덱스·문서·필드](concept.md#c1-클러스터인덱스문서필드)

지금 클러스터에 어떤 인덱스가 있는지 봅니다. `_cat` API는 상태 정보를 사람이 읽기 좋은 표로 보여 줍니다.

```http Kibana
GET _cat/indices?v&s=index&h=index,health,docs.count
```

경로 뒤 `?` 다음이 옵션(쿼리 문자열, 1장 C12)이고, 옵션 여러 개는 `&`로 잇습니다. 1장의 `GET /_cat/plugins?v`처럼 경로 앞에 `/`를 붙여도 같은 요청입니다. 이 장부터는 `/`를 빼고 씁니다.

| 옵션 | 뜻 |
| --- | --- |
| `v` | 열 제목을 보여 줌 |
| `s=index` | `index` 열 기준으로 정렬 |
| `h=index,health,docs.count` | 이 열만 보여 줌 (빼면 모든 열) |

```text
index                                                              health docs.count
.internal.alerts-dataset.quality.alerts-default-000001             green           0
.internal.alerts-default.alerts-default-000001                     green           0
…
```

`.`으로 시작하는 인덱스는 Elasticsearch와 Kibana가 내부용으로 쓰는 인덱스입니다. 손대지 않습니다. 목록의 이름과 개수는 Kibana에서 써 본 기능에 따라 조금씩 다릅니다. 아직 직접 만든 인덱스는 없으므로 `.`으로 시작하지 않는 이름은 보이지 않습니다.

## 2. 인덱스 만들기·확인·지우기

> 📘 개념 [C2. REST 요청으로 하는 CRUD](concept.md#c2-rest-요청으로-하는-crud)

빈 인덱스 `index1`을 만들고 정보를 봅니다. 두 요청을 차례로 실행합니다.

```http Kibana
PUT index1

GET index1
```

`PUT index1`의 응답입니다.

```text
{
  "acknowledged": true,
  "shards_acknowledged": true,
  "index": "index1"
}
```

`GET index1`은 인덱스의 설정(`settings`)과 매핑(`mappings`)을 보여 줍니다. 아직 문서가 없어 `mappings`는 비어 있습니다. `settings`의 주 샤드 1개·복제본 1개는 기본값입니다.

```text
{
  "index1": {
    "aliases": {},
    "mappings": {},
    "settings": {
      "index": {
        "routing": { … },
        "number_of_shards": "1",
        "provided_name": "index1",
        "creation_date": "…",
        "number_of_replicas": "1",
        …
```

인덱스 목록에서 `index1`만 골라 상태를 봅니다. 1절의 요청에서 경로에 인덱스 이름을 넣으면 그 인덱스만 나옵니다.

```http Kibana
GET _cat/indices/index1?v&h=index,health,docs.count
```

```text
index  health docs.count
index1 yellow          0
```

`health`가 `yellow`입니다. 노드가 하나뿐이라 복제본을 둘 곳이 없기 때문입니다. 이 교재 환경에서는 정상입니다(1장 C15). 뒤에서 만드는 인덱스도 모두 `yellow`로 나옵니다. 이제 `index1`을 지웁니다.

```http Kibana
DELETE index1
```

`{"acknowledged": true}`가 나옵니다. 인덱스를 지우면 안의 문서도 모두 사라지고 되살릴 수 없으므로, 실제 서비스에서는 이름을 꼭 다시 확인합니다.

## 3. 문서 넣기와 다이내믹 매핑

> 📘 개념 [C2. REST 요청으로 하는 CRUD](concept.md#c2-rest-요청으로-하는-crud) · [C5. 매핑과 다이내믹 매핑](concept.md#c5-매핑과-다이내믹-매핑) · [C10. 오류 응답 읽기](concept.md#c10-오류-응답-읽기)

아직 없는 인덱스 `index2`에 아이디 `1`인 문서를 넣습니다. 인덱스가 자동으로 만들어집니다.

```http Kibana
PUT index2/_doc/1
{
  "name": "mike",
  "age": 25,
  "gender": "male"
}
```

```text
{
  "_index": "index2",
  "_id": "1",
  "_version": 1,
  "result": "created",
  "_shards": { "total": 2, "successful": 1, "failed": 0 },
  …
}
```

오른쪽 응답 창에 보이는 HTTP 상태는 `201 - Created`입니다. `_shards`의 `successful`이 `total`보다 작은 것은 복제본을 둘 노드가 없기 때문입니다. 이 환경에서는 정상입니다(개념 정리 C2). Elasticsearch가 필드 형식을 어떻게 정했는지 매핑을 봅니다.

```http Kibana
GET index2/_mapping
```

```text
{
  "index2": {
    "mappings": {
      "properties": {
        "age": { "type": "long" },
        "gender": {
          "type": "text",
          "fields": { "keyword": { "type": "keyword", "ignore_above": 256 } }
        },
        "name": {
          "type": "text",
          "fields": { "keyword": { "type": "keyword", "ignore_above": 256 } }
        }
      }
    }
  }
}
```

숫자 `25`는 `long`, 문자열은 `text`와 하위 필드 `keyword` 두 벌이 되었습니다.

### 새 필드, 그리고 형식이 다른 값

이번에는 `country`라는 새 필드가 있는 문서와, `age`에 따옴표 속 숫자를 넣은 문서를 넣습니다.

```http Kibana
PUT index2/_doc/2
{
  "name": "jane",
  "country": "france"
}
```

```http Kibana
PUT index2/_doc/3
{
  "name": "kim",
  "age": "20",
  "gender": "female"
}
```

두 요청 모두 `201`로 성공합니다. `GET index2/_mapping`을 다시 실행하면 `country`(text + keyword)가 더해져 있습니다. `"20"`은 숫자로 바꿀 수 있어 `long` 필드에 들어갔습니다.

### 숫자로 바꿀 수 없는 값

숫자로 바꿀 수 없는 값은 어떻게 될까요?

```http Kibana
PUT index2/_doc/4
{
  "name": "lee",
  "age": "twenty"
}
```

```text
{
  "error": {
    "root_cause": [ … ],
    "type": "document_parsing_exception",
    "reason": "[3:10] failed to parse field [age] of type [long] in document with id '4'. Preview of field's value: 'twenty'",
    "caused_by": {
      "type": "illegal_argument_exception",
      "reason": "For input string: \"twenty\""
    }
  },
  "status": 400
}
```

HTTP 상태는 `400`이고, `error.reason`에 어느 필드(`age`)의 어떤 값(`twenty`)이 문제인지 나옵니다(개념 정리 C10). `age`는 처음 들어온 값(`25`) 때문에 `long`으로 굳었으므로 `"twenty"`는 거절됩니다. 이 문서는 저장되지 않았습니다.

## 4. 문서 읽기 — 아이디 조회와 검색

> 📘 개념 [C3. 아이디 조회와 검색 — 새로 고침](concept.md#c3-아이디-조회와-검색--새로-고침) · [C9. 검색 응답 읽기](concept.md#c9-검색-응답-읽기)

아이디로 문서 하나를 읽습니다.

```http Kibana
GET index2/_doc/1
```

```text
{
  "_index": "index2",
  "_id": "1",
  "_version": 1,
  "_seq_no": 0,
  "_primary_term": 1,
  "found": true,
  "_source": {
    "name": "mike",
    "age": 25,
    "gender": "male"
  }
}
```

`found: true`는 문서가 있다는 뜻이고, `_source`는 넣을 때 보낸 JSON 그대로입니다. `_seq_no`와 `_primary_term`은 Elasticsearch가 변경 순서를 관리하는 번호라 이 교재에서는 신경 쓰지 않아도 됩니다. 이번에는 조건 없이 검색합니다. 쿼리를 생략하면 모든 문서를 찾습니다.

```http Kibana
GET index2/_search
```

```text
{
  "took": 1,
  "timed_out": false,
  "_shards": { "total": 1, "successful": 1, "skipped": 0, "failed": 0 },
  "hits": {
    "total": { "value": 3, "relation": "eq" },
    "max_score": 1,
    "hits": [
      { "_index": "index2", "_id": "1", "_score": 1,
        "_source": { "name": "mike", "age": 25, "gender": "male" } },
      { "_index": "index2", "_id": "2", "_score": 1,
        "_source": { "name": "jane", "country": "france" } },
      { "_index": "index2", "_id": "3", "_score": 1,
        "_source": { "name": "kim", "age": "20", "gender": "female" } }
    ]
  }
}
```

3건이 나옵니다. 3번 문서의 `_source`에는 `"20"`이 보낸 그대로 남아 있습니다. 조건 없이 찾았으므로 점수는 모두 1이고, 점수가 같으니 문서 순서에는 의미가 없습니다.

> [!NOTE]
> 문서를 넣자마자(1초 안에) `_search`를 실행하면 방금 넣은 문서가 빠지거나 `"value": 0`이 나올 수 있습니다. 검색은 새로 고침(기본 1초마다) 뒤에야 새 문서를 찾기 때문입니다. 잠시 뒤 다시 실행하면 나옵니다. `GET _doc/아이디`는 저장 즉시 읽힙니다.

## 5. 문서 고치기와 지우기

> 📘 개념 [C2. REST 요청으로 하는 CRUD](concept.md#c2-rest-요청으로-하는-crud)

### 통째로 덮어쓰기

같은 아이디로 다시 `PUT`하면 문서 전체가 바뀝니다.

```http Kibana
PUT index2/_doc/1
{
  "name": "park",
  "age": 45,
  "gender": "male"
}
```

```text
{
  "_index": "index2",
  "_id": "1",
  "_version": 2,
  "result": "updated",
  …
}
```

`result`가 `updated`, `_version`이 2가 되었습니다. HTTP 상태는 `200 - OK`입니다(새로 만들 때는 `201`).

### 일부 필드만 고치기

`_update`는 `doc` 안에 적은 필드만 바꾸고 나머지는 그대로 둡니다.

```http Kibana
POST index2/_update/1
{
  "doc": {
    "name": "lee"
  }
}

GET index2/_doc/1
```

```text
{
  "_index": "index2",
  "_id": "1",
  "_version": 3,
  …
  "found": true,
  "_source": {
    "name": "lee",
    "age": 45,
    "gender": "male"
  }
}
```

`name`만 `lee`로 바뀌고 `age`, `gender`는 남았습니다. 만약 `PUT index2/_doc/1`에 `{"name": "lee"}`만 보냈다면 `age`와 `gender`는 사라졌을 것입니다.

### 지우기

```http Kibana
DELETE index2/_doc/2

GET index2/_doc/2
```

`DELETE`는 `"result": "deleted"`를 돌려줍니다. 지운 문서를 읽으면 HTTP `404 - Not Found`와 함께 다음이 나옵니다.

```text
{
  "_index": "index2",
  "_id": "2",
  "found": false
}
```

## 6. 벌크로 여러 문서 넣기

> 📘 개념 [C4. 벌크 API — 여러 동작을 한 번에](concept.md#c4-벌크-api--여러-동작을-한-번에)

문서 두 개를 요청 하나로 넣습니다. 동작 줄과 문서 줄을 번갈아 **한 줄에 하나씩** 씁니다. Dev Tools는 여러 줄로 펼친 JSON도 보낼 때 한 줄로 합쳐 줍니다. 하지만 5장처럼 벌크 파일을 Python으로 그대로 보낼 때는 이 모양을 직접 지켜야 합니다. 그러니 처음부터 한 줄씩 쓰는 습관을 들입니다(개념 정리 C4).

```http Kibana
POST _bulk
{"index":{"_index":"index2","_id":"4"}}
{"name":"park","age":30,"gender":"female"}
{"index":{"_index":"index2","_id":"5"}}
{"name":"jung","age":50,"gender":"male"}
```

```text
{
  "errors": false,
  "took": 205,
  "items": [
    { "index": { "_index": "index2", "_id": "4", "_version": 1, "result": "created", "status": 201, … } },
    { "index": { "_index": "index2", "_id": "5", "_version": 1, "result": "created", "status": 201, … } }
  ]
}
```

`"errors": false`면 모든 동작이 성공한 것입니다. 문서 수를 셉니다.

```http Kibana
GET index2/_count
```

```text
{
  "count": 4,
  …
}
```

1·3·4·5번 문서, 모두 4건입니다(2번은 5절에서 지웠습니다). 벌크 요청 직후(1초 안에) 실행해 2건이 나오면 잠시 뒤 다시 실행합니다(4절의 참고 상자).

## 7. text 필드가 색인되는 모양 보기

> 📘 개념 [C6. text와 keyword — 문자열을 담는 두 방법](concept.md#c6-text와-keyword--문자열을-담는-두-방법) · [C7. 역색인과 분석](concept.md#c7-역색인과-분석)

이제 검색을 위한 인덱스 `term_match_index`를 새로 만듭니다. 첫 요청은 「있으면 지우고, 없으면 그냥 넘어가라」는 뜻이라, 실습을 처음부터 다시 할 때도 그대로 쓸 수 있습니다.

```http Kibana
DELETE term_match_index?ignore_unavailable=true

PUT term_match_index

PUT term_match_index/_doc/1
{
  "contents": "beautiful day"
}

GET term_match_index/_doc/1

GET term_match_index/_mapping
```

매핑에서 `contents`는 `text`, `contents.keyword`는 `keyword`입니다(3절과 같은 다이내믹 매핑).

### 분석기가 문장을 나누는 모양

`_analyze`에 필드 이름과 문장을 주면, 그 필드의 분석기가 문장을 어떻게 나누는지 보여 줍니다. 문서를 저장하지는 않습니다.

```http Kibana
POST term_match_index/_analyze
{
  "field": "contents",
  "text": "beautiful day"
}
```

```text
{
  "tokens": [
    { "token": "beautiful", "start_offset": 0, "end_offset": 9, "type": "<ALPHANUM>", "position": 0 },
    { "token": "day", "start_offset": 10, "end_offset": 13, "type": "<ALPHANUM>", "position": 1 }
  ]
}
```

대문자와 문장 부호가 섞인 문장도 넣어 봅니다.

```http Kibana
POST term_match_index/_analyze
{
  "field": "contents",
  "text": "Beautiful Day!"
}
```

결과는 앞의 `"beautiful day"`와 **똑같이** `beautiful`, `day` 두 개입니다. standard 분석기가 소문자로 바꾸고 `!`를 버렸기 때문입니다. 같은 문장을 `contents.keyword`로 분석하면 어떨까요?

```http Kibana
POST term_match_index/_analyze
{
  "field": "contents.keyword",
  "text": "Beautiful Day!"
}
```

```text
{
  "tokens": [
    { "token": "Beautiful Day!", "start_offset": 0, "end_offset": 14, "type": "word", "position": 0 }
  ]
}
```

keyword는 문장을 나누지도 바꾸지도 않고 통째로 용어 하나로 둡니다.

### 저장된 문서의 실제 용어

`_termvectors`는 이미 저장된 문서가 어떤 용어로 색인됐는지 보여 줍니다. 본문의 `positions`·`offsets`는 위치와 글자 범위를 함께 보여 달라는 뜻입니다. `field_statistics`·`term_statistics`를 `false`로 두면 문서 수 같은 통계가 빠져 응답이 짧아집니다.

```http Kibana
GET term_match_index/_termvectors/1
{
  "fields": [
    "contents",
    "contents.keyword"
  ],
  "field_statistics": false,
  "term_statistics": false,
  "positions": true,
  "offsets": true
}
```

```text
"term_vectors": {
  "contents": {
    "terms": {
      "beautiful": { "term_freq": 1, "tokens": [ { "position": 0, "start_offset": 0, "end_offset": 9 } ] },
      "day":       { "term_freq": 1, "tokens": [ { "position": 1, "start_offset": 10, "end_offset": 13 } ] }
    }
  },
  "contents.keyword": {
    "terms": {
      "beautiful day": { "term_freq": 1, "tokens": [ { "position": 0, "start_offset": 0, "end_offset": 13 } ] }
    }
  }
}
```

`contents.keyword`에도 `position: 0`이 보이는 것은 `_termvectors`가 요청을 받은 순간 문서를 다시 분석해 보여 주기 때문입니다. keyword 역색인에는 위치가 저장되지 않으므로(개념 정리 C7) 아래 그림에서는 뺐습니다.

그림으로 정리하면 다음과 같습니다. 다음 절의 검색 결과는 모두 이 그림으로 설명됩니다.

```text
contents (text 역색인)
├─ beautiful → 문서 1, 위치 0
└─ day       → 문서 1, 위치 1

contents.keyword (keyword 역색인)
└─ beautiful day → 문서 1
```

## 8. match와 term 비교

> 📘 개념 [C8. match와 term — 검색어를 나누느냐, 그대로 쓰느냐](concept.md#c8-match와-term--검색어를-나누느냐-그대로-쓰느냐) · [C9. 검색 응답 읽기](concept.md#c9-검색-응답-읽기)

### 쿼리 여섯 개 보내기

같은 문서에 쿼리 여섯 개를 차례로 보냅니다. 실행하기 전에 7절의 그림을 보며 각각 몇 건이 나올지 먼저 예상해 보세요.

#### ① match 쿼리

검색어도 분석해 `beautiful`, `day`로 나눈 뒤 찾습니다.

```http Kibana
GET term_match_index/_search
{
  "query": {
    "match": {
      "contents": "beautiful day"
    }
  }
}
```

```text
{
  "took": 6,
  "timed_out": false,
  "_shards": { "total": 1, "successful": 1, "skipped": 0, "failed": 0 },
  "hits": {
    "total": { "value": 1, "relation": "eq" },
    "max_score": 0.5753642,
    "hits": [
      {
        "_index": "term_match_index",
        "_id": "1",
        "_score": 0.5753642,
        "_source": { "contents": "beautiful day" }
      }
    ]
  }
}
```

응답에서 먼저 볼 곳은 `hits.total.value`(찾은 건수)입니다. 1이므로 문서를 찾았습니다. 나머지 다섯 쿼리도 이 값만 보면 됩니다.

#### ② text 필드에 낱말 하나로 term 쿼리

```http Kibana
GET term_match_index/_search
{
  "query": {
    "term": {
      "contents": "day"
    }
  }
}
```

#### ③ text 필드에 문장 그대로 term 쿼리

```http Kibana
GET term_match_index/_search
{
  "query": {
    "term": {
      "contents": "beautiful day"
    }
  }
}
```

#### ④ text 필드에 대문자로 term 쿼리

```http Kibana
GET term_match_index/_search
{
  "query": {
    "term": {
      "contents": "Day"
    }
  }
}
```

#### ⑤ keyword 필드에 문장 그대로 term 쿼리

```http Kibana
GET term_match_index/_search
{
  "query": {
    "term": {
      "contents.keyword": "beautiful day"
    }
  }
}
```

#### ⑥ keyword 필드에 낱말 하나로 term 쿼리

```http Kibana
GET term_match_index/_search
{
  "query": {
    "term": {
      "contents.keyword": "day"
    }
  }
}
```

### 결과 모아 보기

결과를 표로 모읍니다. 0건일 때는 `"hits": []`, `"max_score": null`이 나옵니다.

| 번호 | 쿼리 | 필드 | 검색어 | 건수 | 까닭 |
| --- | --- | --- | --- | --- | --- |
| ① | match | `contents` | `beautiful day` | 1 | 검색어도 `beautiful`, `day`로 나뉨 |
| ② | term | `contents` | `day` | 1 | 역색인에 `day`가 있음 |
| ③ | term | `contents` | `beautiful day` | 0 | 역색인은 낱말로 나뉘어 있음 |
| ④ | term | `contents` | `Day` | 0 | 역색인은 소문자 `day` |
| ⑤ | term | `contents.keyword` | `beautiful day` | 1 | keyword 역색인에 통째로 있음 |
| ⑥ | term | `contents.keyword` | `day` | 0 | keyword는 나뉘지 않음 |

### match의 두 가지 변형

검색어가 여러 낱말일 때 match는 기본으로 **하나라도** 있으면 찾습니다. `operator`를 `and`로 바꾸면 **모두** 있어야 합니다.

```http Kibana
GET term_match_index/_search
{
  "query": {
    "match": {
      "contents": "day night"
    }
  }
}

GET term_match_index/_search
{
  "query": {
    "match": {
      "contents": {
        "query": "day night",
        "operator": "and"
      }
    }
  }
}
```

첫 요청은 1건(`day`가 있음), 둘째 요청은 0건(`night`가 없음)입니다. `operator`처럼 옵션을 주려면 필드 이름 아래에 `query`와 옵션을 함께 담은 객체를 씁니다.

`match_phrase`는 낱말의 **순서**까지 봅니다.

```http Kibana
GET term_match_index/_search
{
  "query": {
    "match_phrase": {
      "contents": "day beautiful"
    }
  }
}
```

낱말은 둘 다 있지만 순서가 반대라 0건입니다. `"beautiful day"`로 바꾸면 1건입니다.

> [!NOTE]
> ①의 `_score`는 0.5753642이고, `"contents": "day"`처럼 낱말 하나로 match하면 0.2876821로 낮아집니다. 맞은 낱말이 하나뿐이기 때문입니다(개념 정리 C9).

## 9. Python으로 같은 비교 하기

> 📘 개념 [C8. match와 term — 검색어를 나누느냐, 그대로 쓰느냐](concept.md#c8-match와-term--검색어를-나누느냐-그대로-쓰느냐) · [C3. 아이디 조회와 검색 — 새로 고침](concept.md#c3-아이디-조회와-검색--새로-고침)

8절의 쿼리들을 Python으로 보내 건수만 표로 출력합니다. 1장의 `check_es.py`와 같은 방법으로 `.env`를 읽어 접속합니다.

> [!NOTE]
> 코드의 `verify_certs=False`는 서버 인증서가 진짜인지 확인하지 않는 설정입니다. 내 컴퓨터(`localhost`) 안에서만 통신하는 실습이라 씁니다. 그래서 `.env`의 `ES_URL`이 `localhost`(또는 `127.0.0.1`)가 아니면 접속하지 않고 멈춥니다. 다른 컴퓨터의 Elasticsearch에 접속할 때는 이 접속 부분을 그대로 쓰지 말고 `ca_certs`로 인증서를 확인합니다(1장 C13).

```python file=labs/02_index_search/term_vs_match.py
"""2장 실습: 같은 문서에 match 쿼리와 term 쿼리를 보내 검색 건수를 비교한다.

교재 저장소 폴더에서 실행:
    uv run labs/02_index_search/term_vs_match.py
"""

import os
import sys
from urllib.parse import urlparse

from dotenv import load_dotenv
from elasticsearch import AuthenticationException, Elasticsearch
from elasticsearch import ConnectionError as ESConnectionError

INDEX = "term_match_index"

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

try:
    # Dev Tools의 DELETE term_match_index?ignore_unavailable=true 와 같다
    es.indices.delete(index=INDEX, ignore_unavailable=True)
except AuthenticationException:
    sys.exit("인증 실패: .env의 ES_USERNAME, ES_PASSWORD를 확인하세요.")
except ESConnectionError:
    sys.exit(f"연결 실패: Elasticsearch가 켜져 있는지, 주소({os.environ['ES_URL']})가 맞는지 확인하세요.")

# 문서를 넣고 바로 검색할 수 있도록 refresh=True 로 저장한다
es.index(index=INDEX, id="1", document={"contents": "beautiful day"}, refresh=True)
print(f"{INDEX}에 문서 1건 저장: contents = \"beautiful day\"\n")

# (쿼리 종류, 필드, 검색어)
tests = [
    ("match", "contents", "beautiful day"),
    ("match", "contents", "Day"),
    ("term", "contents", "day"),
    ("term", "contents", "Day"),
    ("term", "contents", "beautiful day"),
    ("term", "contents.keyword", "beautiful day"),
    ("term", "contents.keyword", "day"),
]

print("쿼리   필드              검색어           건수")  # 한글은 두 칸 너비라 직접 맞춘다
for kind, field, text in tests:
    resp = es.search(index=INDEX, query={kind: {field: text}})
    hits = resp["hits"]["total"]["value"]
    print(f"{kind:<6} {field:<17} {text!r:<16} {hits}")

es.close()
```

코드에서 볼 곳은 세 군데입니다.

| 코드 | Dev Tools 요청 |
| --- | --- |
| `es.indices.delete(index=INDEX, ignore_unavailable=True)` | `DELETE term_match_index?ignore_unavailable=true` |
| `es.index(index=INDEX, id="1", document={…}, refresh=True)` | `PUT term_match_index/_doc/1?refresh=true` + 본문 |
| `es.search(index=INDEX, query={kind: {field: text}})` | `GET term_match_index/_search` + `{"query": {"term": {…}}}` (`kind`가 `match`면 `"match"`) |

`refresh=True`가 없으면 바로 다음 줄의 검색이 새로 고침 전에 실행되어 모든 건수가 0으로 나올 수 있습니다.

교재 저장소 폴더를 연 VS Code 창에서 **Terminal → New Terminal**로 터미널을 엽니다. 줄 앞(프롬프트)이 Windows는 `C:\workspace\rag-search-textbook>`, macOS는 `rag-search-textbook %`로 끝나면 교재 저장소 폴더입니다. 다른 폴더라면 `cd /d C:\workspace\rag-search-textbook`로 옮깁니다(macOS는 `cd ~/workspace/rag-search-textbook`). 실행 명령은 Windows와 macOS에서 같습니다. 이 코드는 `term_match_index`를 지우고 새로 만들므로 7·8절을 다시 해도 결과는 같습니다.

```bat
uv run labs/02_index_search/term_vs_match.py
```

```text
term_match_index에 문서 1건 저장: contents = "beautiful day"

쿼리   필드              검색어           건수
match  contents          'beautiful day'  1
match  contents          'Day'            1
term   contents          'day'            1
term   contents          'Day'            0
term   contents          'beautiful day'  0
term   contents.keyword  'beautiful day'  1
term   contents.keyword  'day'            0
```

결과의 둘째 줄(`match 'Day'`)을 빼면 8절의 표와 같은 건수입니다. 둘째 줄은 8절에 없던 비교입니다. 같은 `Day`라도 match는 찾고(둘째 줄) term은 못 찾는(넷째 줄) 것을 한 화면에서 볼 수 있습니다.

## 10. 실습 인덱스 지우기

> 📘 개념 [C2. REST 요청으로 하는 CRUD](concept.md#c2-rest-요청으로-하는-crud)

**「직접 해보기」를 마친 뒤** 지웁니다. 「직접 해보기」에서 `index2`와 `term_match_index`를 다시 쓰기 때문입니다. 다음 장에서는 이 장의 인덱스를 쓰지 않습니다.

인덱스 이름을 쉼표로 이어 한 번에 지울 수 있고, `ignore_unavailable=true`는 목록 중 없는 인덱스가 있어도 오류 없이 넘어가게 합니다.

```http Kibana
DELETE index2,term_match_index,multifield_index?ignore_unavailable=true
```

```text
{
  "acknowledged": true
}
```

세 인덱스가 사라졌는지 확인합니다.

```http Kibana
GET _cat/indices?v&s=index&h=index,health,docs.count
```

목록에 `index2`, `term_match_index`, `multifield_index`가 없으면 됩니다.

## 직접 해보기

> 📘 개념 [C6. text와 keyword — 문자열을 담는 두 방법](concept.md#c6-text와-keyword--문자열을-담는-두-방법) · [C8. match와 term — 검색어를 나누느냐, 그대로 쓰느냐](concept.md#c8-match와-term--검색어를-나누느냐-그대로-쓰느냐) · [C2. REST 요청으로 하는 CRUD](concept.md#c2-rest-요청으로-하는-crud)

1. 매핑을 직접 정해 `multifield_index`를 만들고 문서 세 개를 넣습니다. 그다음 (가) `contents`에 `match "day"`, (나) `contents.keyword`에 `term "day"`를 실행해 건수를 확인합니다. (다) (나)에서 문서를 찾으려면 검색어를 무엇으로 바꿔야 하는지 찾아보세요. 마지막으로 (라) `contents.keyword`로 terms 집계를 실행해 값별 문서 수를 확인합니다.

   ```http Kibana
   PUT multifield_index
   {
     "mappings": {
       "properties": {
         "message": { "type": "text" },
         "contents": {
           "type": "text",
           "fields": {
             "keyword": { "type": "keyword" }
           }
         }
       }
     }
   }

   POST multifield_index/_bulk?refresh=true
   {"index":{"_id":"1"}}
   {"message":"1 document","contents":"beautiful day"}
   {"index":{"_id":"2"}}
   {"message":"2 document","contents":"beautiful day"}
   {"index":{"_id":"3"}}
   {"message":"3 document","contents":"wonderful day"}

   GET multifield_index/_search
   {
     "size": 0,
     "aggs": {
       "contents": {
         "terms": {
           "field": "contents.keyword"
         }
       }
     }
   }
   ```

2. `index2`에 아이디 없이 `POST index2/_doc`로 문서를 하나 넣어 보세요. 응답의 `_id`는 어떻게 생겼나요? 그 아이디로 문서를 읽어 보세요.
3. `term_vs_match.py`의 `tests` 목록 마지막 줄 `("term", "contents.keyword", "day"),` 아래, 닫는 괄호 `]` 위에 다음 두 줄을 더해 저장합니다(`Ctrl`+`S`, macOS는 `Cmd`+`S`). 실행하기 전에 각각 몇 건일지 예상한 뒤 9절의 명령으로 실행해 확인해 보세요.

   ```python
       ("match", "contents", "DAY night"),
       ("match", "contents.keyword", "beautiful day"),
   ```

<details>
<summary>1번 풀이</summary>

```http Kibana
GET multifield_index/_search
{
  "query": {
    "match": {
      "contents": "day"
    }
  }
}

GET multifield_index/_search
{
  "query": {
    "term": {
      "contents.keyword": "day"
    }
  }
}
```

(가) `match "day"`는 3건입니다. 세 문서 모두 `contents` 역색인에 `day`가 있습니다.

(나) `term "day"`는 0건입니다. `contents.keyword`에는 `beautiful day`, `wonderful day`가 통째로 들어 있습니다.

(다) 값 전체를 그대로 적어야 합니다. `"beautiful day"`로 바꾸면 2건, `"wonderful day"`로 바꾸면 1건이 나옵니다.

```http Kibana
GET multifield_index/_search
{
  "query": {
    "term": {
      "contents.keyword": "beautiful day"
    }
  }
}
```

(라) terms 집계(4장에서 자세히 다룹니다)는 keyword 값별로 문서 수를 셉니다. `"size": 0`은 문서 목록은 빼고 집계 결과만 받겠다는 뜻입니다.

```text
"aggregations": {
  "contents": {
    "doc_count_error_upper_bound": 0,
    "sum_other_doc_count": 0,
    "buckets": [
      { "key": "beautiful day", "doc_count": 2 },
      { "key": "wonderful day", "doc_count": 1 }
    ]
  }
}
```

`"field": "contents"`(text)로 바꿔 실행하면 `Fielddata is disabled on [contents]` 오류(400)가 납니다. 집계는 keyword로 합니다.

</details>

<details>
<summary>2번 풀이</summary>

```http Kibana
POST index2/_doc
{
  "name": "choi",
  "age": 33
}
```

응답의 `_id`는 `"P34vY6IBpTgRPSaJ7w9p"`처럼 Elasticsearch가 만든 20자짜리 문자열입니다(실행할 때마다 다름). 이 아이디를 응답에서 복사해 `GET index2/_doc/복사한_아이디`로 읽습니다. 아이디를 직접 정할 필요가 없는 로그 같은 데이터는 이렇게 넣습니다. 같은 요청을 두 번 보내면 아이디가 다른 문서 두 개가 생긴다는 점에 주의합니다.

</details>

<details>
<summary>3번 풀이</summary>

```text
…
term   contents.keyword  'day'            0
match  contents          'DAY night'      1
match  contents.keyword  'beautiful day'  1
```

`match contents "DAY night"`는 **1건**입니다. 검색어가 `day`, `night`로 분석되고, 기본이 OR라 `day`만 맞아도 찾습니다. `match contents.keyword "beautiful day"`도 **1건**입니다. keyword 필드는 나누지 않으므로 검색어도 통째로 한 용어가 되고, 그 값이 문서 값과 똑같기 때문입니다. 대신 `"Beautiful day"`처럼 한 글자만 달라도 0건이 됩니다. 확인이 끝나면 더한 두 줄을 지워 파일을 원래대로 돌려 둡니다.

</details>

세 문제를 다 풀었으면 10절의 `DELETE` 요청을 실행해 이 장의 인덱스를 지웁니다. 10절을 먼저 했더라도 다시 한 번 실행합니다(1~3번에서 `multifield_index`, `index2`, `term_match_index`가 다시 생겼습니다).

## 완료 확인

- [ ] `PUT`·`GET`·`DELETE`로 인덱스 `index1`을 만들고 지웠다.
- [ ] `index2`에 문서를 넣고, 매핑에서 `long`과 `text`+`keyword`를 확인했다.
- [ ] `"age": "twenty"`가 `document_parsing_exception`으로 거절되는 것을 봤다.
- [ ] 문서를 덮어쓰고(`_version` 2), `_update`로 일부만 고치고(`_version` 3), 지운 뒤 `404`·`"found": false`를 확인했다.
- [ ] `_bulk`로 두 문서를 넣고 `"errors": false`, `_count` 4건을 확인했다.
- [ ] `_analyze`와 `_termvectors`로 `contents`와 `contents.keyword`의 용어를 비교했다.
- [ ] 8절 쿼리 여섯 개의 건수를 예상하고 실행해 표와 같은지 확인했다.
- [ ] `term_vs_match.py`가 8절 표와 같은 건수를 출력했다(8절에 없는 `match 'Day'` 줄은 빼고 비교).
- [ ] 실습 인덱스를 지웠다.

## 정리

- 문서는 `인덱스/_doc/아이디` 경로로 다룹니다. `PUT`으로 넣거나 덮어쓰고, `GET`으로 읽고, `DELETE`로 지웁니다. 일부만 고칠 때는 `_update`를 씁니다. 없는 인덱스는 문서를 넣을 때 자동으로 만들어집니다.
- 다이내믹 매핑은 처음 값으로 형식을 정합니다. 문자열은 `text`와 `.keyword` 두 벌로 색인됩니다.
- `_analyze`(아무 문장), `_termvectors`(저장된 문서)로 실제 용어를 보면 검색 결과를 설명할 수 있습니다.
- `match`는 검색어를 분석해 찾고, `term`은 그대로 찾습니다. text에는 match, keyword에는 term을 씁니다.
- 프로그램에서 넣고 곧바로 검색할 때는 `refresh=True`를 줍니다.

## 문제가 생겼을 때

> 📘 개념 [C4. 벌크 API — 여러 동작을 한 번에](concept.md#c4-벌크-api--여러-동작을-한-번에) · [C5. 매핑과 다이내믹 매핑](concept.md#c5-매핑과-다이내믹-매핑) · [C3. 아이디 조회와 검색 — 새로 고침](concept.md#c3-아이디-조회와-검색--새로-고침) · [C10. 오류 응답 읽기](concept.md#c10-오류-응답-읽기)

| 증상 | 확인할 것 |
| --- | --- |
| 브라우저에 `Kibana server is not ready yet`이 나온다 | Kibana가 아직 켜지는 중입니다. 1~3분 기다린 뒤 브라우저 페이지를 새로 고칩니다. 계속 나오면 Elasticsearch 터미널이 켜져 있는지 확인합니다. Kibana는 Elasticsearch가 켜져 있어야 준비됩니다. |
| `PUT index1`에서 `resource_already_exists_exception` | 전에 만든 `index1`이 남아 있습니다. `DELETE index1`로 지우고 다시 만듭니다. 직접 해보기 1번의 `multifield_index`도 같습니다. |
| `PUT Index2/_doc/1`에서 `invalid_index_name_exception` | 인덱스 이름에 대문자가 있습니다. 소문자로 바꿉니다. |
| 문서를 넣었는데 `_search`에 안 나온다 | 새로 고침(기본 1초마다) 전에 검색했습니다. 1초쯤 뒤 다시 실행합니다. Python에서는 저장할 때 `refresh=True`를 줍니다. |
| `_bulk`에서 `Malformed action/metadata line [N], expected field [create], [delete], [index] or [update] but found […]` | N번째 줄이 동작 줄이어야 하는데 다른 것이 왔습니다. 동작 줄(`{"index":…}`) 다음에 문서 줄이 꼭 하나씩 있는지, 동작 이름에 오타(`indx` 등)가 없는지 확인합니다. |
| Python이나 curl로 `_bulk`를 보냈더니 `The bulk request must be terminated by a newline` | 마지막 줄 끝에 줄바꿈이 없습니다. Dev Tools는 알아서 붙이지만, 직접 보낼 때는 맨 끝에 줄바꿈을 넣습니다(개념 정리 C4). |
| `_bulk` 응답이 `"errors": true` | `items`에서 `status`가 400대인 항목의 `error.reason`을 봅니다. `400`은 대개 형식이 맞지 않는 값이고, `409`는 `create`로 이미 있는 아이디를 넣은 경우입니다. |
| `document_parsing_exception … failed to parse field` | 이미 정해진 필드 형식과 다른 값을 넣었습니다. `GET 인덱스/_mapping`으로 형식을 보고 값을 고칩니다. |
| `Fielddata is disabled on [필드]` | text 필드로 집계·정렬했습니다. `필드.keyword`를 씁니다. |
| `index_not_found_exception` | 인덱스 이름이 틀렸거나 이미 지웠습니다. `GET _cat/indices?v`로 확인합니다. |
| Dev Tools에서 요청을 실행했는데 다른 요청이 실행된다 | 커서가 다른 요청 위에 있었습니다. 실행할 요청의 첫 줄을 클릭한 뒤 실행합니다. |
| 실행해도 응답이 그대로이고 `No request selected…`나 `The selected request contains an error…`가 뜬다 | 앞의 것은 커서가 요청 밖(맨 아래 빈 줄 등)에 있을 때라 요청 첫 줄을 클릭하고 실행합니다. 뒤의 것은 JSON 오류라 빨간 물결 표시 근처의 괄호·쉼표·따옴표를 고칩니다. |
| `_version`이나 건수가 교재와 다르다 | 같은 요청을 두 번 실행했거나, 전에 한 실습의 인덱스가 남아 있습니다. 교재와 똑같이 보려면 10절의 `DELETE`를 실행하고 3절부터 다시 합니다. |
| `uv run`에서 `Failed to spawn: labs/…` | 교재 저장소 폴더(`rag-search-textbook`) 밖에서 실행했습니다. 터미널 줄 앞의 경로가 그 폴더 이름으로 끝나는지 보고, 아니면 9절처럼 그 폴더로 옮긴 뒤 다시 실행합니다. |
| Windows에서 `cd /d`가 오류를 내거나, 줄 앞이 `PS C:\…>`로 시작한다 | PowerShell 창입니다. VS Code 터미널이면 `Ctrl`+`Shift`+`P` → **Terminal: Select Default Profile**(한국어: **터미널: 기본 프로필 선택**) → **Command Prompt**를 고르고 터미널을 새로 엽니다(1장 5절). Elasticsearch·Kibana를 켜려고 연 창이면 시작 메뉴에서 `cmd`를 검색해 **명령 프롬프트**를 엽니다(1장 「문제가 생겼을 때」 첫 줄). |
| `term_vs_match.py`에서 `연결 실패`·`인증 실패`·`내 컴퓨터(localhost)에만 접속합니다` | 1장 「문제가 생겼을 때」의 `check_es.py` 항목과 같습니다. Elasticsearch가 켜져 있는지, `.env`의 `ES_URL`이 `https://localhost:9200`이고 `ES_PASSWORD`가 맞는지 확인합니다. |
| 직접 해보기 3번에서 `IndentationError: unexpected indent`나 `'tuple' object is not callable` | 더한 두 줄이 닫는 괄호 `]` 아래로 갔거나, 줄 끝 쉼표가 빠졌습니다. 두 줄을 `]` 위에 두고 줄마다 끝에 `,`를 붙입니다. |
