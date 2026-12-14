# 3장 실습 · 매핑·템플릿·분석기

필드 형식을 직접 정해 인덱스를 만들고, 인덱스 템플릿으로 여러 인덱스에 같은 규칙을 적용해 봅니다. 이어서 분석기가 글을 어떻게 나누는지 비교하고, 1장에서 설치한 한국어 분석기 **Nori**로 한국어 문장을 검색해 봅니다. 요청은 **Kibana Dev Tools**에서 보내고, 마지막에 여러 분석기 비교를 **Python**으로 한 번에 실행합니다.

> 📘 개념 [C1. 매핑 — 다이내믹 매핑과 명시적 매핑](concept.md#c1-매핑--다이내믹-매핑과-명시적-매핑)

| 종류 | 이 장에서 만드는 이름 |
| --- | --- |
| 인덱스 | `index3`, `test_index1`, `test_index2`, `train_index1`, `multi_data_index`, `multi_user_index`, `dynamic_index1`, `dynamic_index2`, `customer_analyzer`, `nori_index` (직접 해보기: `dynamic_index3`, `html_index`) |
| 인덱스 템플릿 | `test_template`, `multi_template1`, `multi_template2` |

`test_template`은 6절에서, 나머지는 모두 12절에서 지웁니다.

> [!NOTE]
> Elasticsearch와 Kibana를 켜고 **☰ → Management → Dev Tools**를 엽니다(1장 8·9절). 요청이 여러 개인 코드 상자는 커서를 요청마다 옮겨 가며 하나씩 실행합니다(`Ctrl`+`Enter`, macOS는 `Cmd`+`Enter`).
>
> 이 장을 처음부터 다시 할 때는 12절의 네 요청과 `DELETE _index_template/test_template`을 먼저 실행해 빈 상태에서 시작합니다. 전에 만든 인덱스나 템플릿이 남아 있으면 `resource_already_exists_exception`이 나거나 매핑이 교재와 다르게 나옵니다. 템플릿이 이미 없어 `index_template_missing_exception`이 나오는 것은 괜찮습니다. 다만 12절 첫 요청에서 이 오류가 나면 `multi_template1`·`multi_template2` 중 하나가 남아 있을 수 있으니 「문제가 생겼을 때」대로 확인합니다.

## 1. 내가 만든 인덱스만 보기

2장의 `_cat/indices`는 `.`으로 시작하는 내부 인덱스까지 보여 줬습니다. 경로에 인덱스 패턴을 주면 원하는 것만 볼 수 있습니다.

```http Kibana
GET _cat/indices/*,-.*?v&s=index&h=index,status,docs.count
```

`*,-.*`는 「모든 인덱스(`*`) 중에서 `.`으로 시작하는 것(`.*`)은 빼라」는 뜻입니다. 2장 10절에서 실습 인덱스를 모두 지웠다면 다음처럼 열 제목만 나옵니다. 다른 장을 먼저 했다면 그 장의 인덱스가 보일 수 있습니다.

```text
index status docs.count
```

## 2. 매핑을 직접 정해 인덱스 만들기

> 📘 개념 [C1. 매핑 — 다이내믹 매핑과 명시적 매핑](concept.md#c1-매핑--다이내믹-매핑과-명시적-매핑) · [C2. 필드 형식](concept.md#c2-필드-형식)

`age`는 작은 정수(`short`), `name`은 전문 검색용 `text`, `gender`는 정확히 일치 검색용 `keyword`로 정해 `index3`을 만듭니다.

```http Kibana
PUT index3
{
  "mappings": {
    "properties": {
      "age": { "type": "short" },
      "name": { "type": "text" },
      "gender": { "type": "keyword" }
    }
  }
}
```

응답에 `"acknowledged": true`가 나오면 인덱스가 만들어진 것입니다.

### 필드 더하기는 되고, 바꾸기는 안 된다

새 필드 `email`을 더합니다.

```http Kibana
PUT index3/_mapping
{
  "properties": {
    "email": { "type": "keyword" }
  }
}
```

`{"acknowledged": true}`가 나옵니다. 이번에는 이미 있는 `age`의 형식을 `long`으로 바꿔 봅니다.

```http Kibana
PUT index3/_mapping
{
  "properties": {
    "age": { "type": "long" }
  }
}
```

```text
{
  "error": {
    "root_cause": [
      {
        "type": "illegal_argument_exception",
        "reason": "mapper [age] cannot be changed from type [short] to [long]"
      }
    ],
    "type": "illegal_argument_exception",
    "reason": "mapper [age] cannot be changed from type [short] to [long]"
  },
  "status": 400
}
```

### 형식의 범위를 넘는 값

`short`는 32,767까지만 담습니다. 범위를 넘는 값을 넣어 봅니다.

```http Kibana
PUT index3/_doc/1
{
  "name": "kim",
  "age": 40000,
  "gender": "male"
}
```

```text
{
  "error": {
    "type": "document_parsing_exception",
    "reason": "[3:10] failed to parse field [age] of type [short] in document with id '1'. Preview of field's value: '40000'",
    "caused_by": {
      "type": "x_content_parse_exception",
      "reason": "[3:15] Numeric value (40000) out of range of Java short …",
      …
```

문서는 저장되지 않았습니다. 최종 매핑을 봅니다.

```http Kibana
GET index3/_mapping
```

```text
{
  "index3": {
    "mappings": {
      "properties": {
        "age": { "type": "short" },
        "email": { "type": "keyword" },
        "gender": { "type": "keyword" },
        "name": { "type": "text" }
      }
    }
  }
}
```

2장의 다이내믹 매핑과 달리 `name`에 `.keyword` 하위 필드가 없습니다. 직접 정한 대로만 만들어집니다.

## 3. 인덱스 템플릿 만들기

> 📘 개념 [C3. 인덱스 템플릿](concept.md#c3-인덱스-템플릿)

이름이 `test_`로 시작하는 인덱스를 새로 만들 때 쓸 규칙 `test_template`을 등록합니다. 주 샤드 3개, 복제본 1개로 설정하고 `name`·`age`·`gender`의 형식을 정합니다.

```http Kibana
PUT _index_template/test_template
{
  "index_patterns": [
    "test_*"
  ],
  "template": {
    "settings": {
      "number_of_shards": 3,
      "number_of_replicas": 1
    },
    "mappings": {
      "properties": {
        "name": {
          "type": "text"
        },
        "age": {
          "type": "short"
        },
        "gender": {
          "type": "keyword"
        }
      }
    }
  }
}
```

`{"acknowledged": true}`가 나오면 등록된 것입니다. `GET _index_template/test_template`으로 다시 볼 수 있습니다.

### 패턴에 맞는 인덱스

`test_index1`에 문서를 넣어 인덱스를 만들고, 설정과 매핑을 봅니다.

```http Kibana
PUT test_index1/_doc/1
{
  "name": "kim",
  "age": 10,
  "gender": "male"
}

GET test_index1
```

```text
{
  "test_index1": {
    "aliases": {},
    "mappings": {
      "properties": {
        "age": { "type": "short" },
        "gender": { "type": "keyword" },
        "name": { "type": "text" }
      }
    },
    "settings": {
      "index": {
        "routing": { … },
        "number_of_shards": "3",
        …
        "number_of_replicas": "1",
        …
```

`age`는 다이내믹 매핑의 `long`이 아니라 템플릿이 정한 `short`이고, 주 샤드는 3개입니다. 샤드가 어디에 놓였는지 봅니다.

```http Kibana
GET _cat/shards/test_index1?v
```

```text
index       shard prirep state      docs store dataset ip        node
test_index1 0     p      STARTED       0    0b      0b 127.0.0.1 my-computer
test_index1 0     r      UNASSIGNED
test_index1 1     p      STARTED       0    0b      0b 127.0.0.1 my-computer
test_index1 1     r      UNASSIGNED
test_index1 2     p      STARTED       0  227b    227b 127.0.0.1 my-computer
test_index1 2     r      UNASSIGNED
```

주 샤드(`p`) 3개는 내 노드에 놓였고, 복제본(`r`) 3개는 둘 노드가 없어 `UNASSIGNED`입니다. `node` 열에는 각자의 컴퓨터 이름이 나옵니다. 문서 1건은 세 주 샤드 중 하나(여기서는 2번)에 들어갔습니다(`docs` 열은 새로 고침 뒤에 1이 됩니다).

### 패턴에 맞지 않는 인덱스

```http Kibana
PUT train_index1/_doc/1
{
  "name": "kim",
  "age": 10,
  "gender": "male"
}

GET train_index1/_mapping
```

`train_index1`은 `test_*` 패턴에 맞지 않으므로 템플릿이 적용되지 않습니다. 매핑은 2장처럼 `age: long`, `name`·`gender`는 text + keyword입니다.

## 4. 정해진 형식과 다른 값 넣기

> 📘 개념 [C3. 인덱스 템플릿](concept.md#c3-인덱스-템플릿) · [C2. 필드 형식](concept.md#c2-필드-형식)

두 인덱스에 숫자로 바꿀 수 없는 `age`를 넣어 봅니다.

```http Kibana
PUT test_index1/_doc/2
{
  "name": "lee",
  "age": "19 years"
}

PUT train_index1/_doc/2
{
  "name": "lee",
  "age": "19 years"
}
```

둘 다 400 오류입니다. 메시지의 형식 이름을 비교합니다.

```text
test_index1:  failed to parse field [age] of type [short] …
              Preview of field's value: '19 years'
train_index1: failed to parse field [age] of type [long] …
              Preview of field's value: '19 years'
```

`test_index1`은 **템플릿이 정한** `short` 때문에, `train_index1`은 **첫 문서가 정한** `long` 때문에 거절됩니다. 원인은 다르지만 「이미 정해진 형식과 맞지 않는 값은 거절된다」는 규칙은 같습니다.

## 5. 템플릿 우선순위

> 📘 개념 [C4. 템플릿 우선순위](concept.md#c4-템플릿-우선순위)

패턴이 겹치는 템플릿 두 개를 만듭니다. `multi_data_*`는 `multi_*`에도 맞습니다.

```http Kibana
PUT _index_template/multi_template1
{
  "index_patterns": "multi_*",
  "priority": 1,
  "template": {
    "mappings": {
      "properties": {
        "age": { "type": "integer" },
        "name": { "type": "text" }
      }
    }
  }
}

PUT _index_template/multi_template2
{
  "index_patterns": "multi_data_*",
  "priority": 2,
  "template": {
    "mappings": {
      "properties": {
        "name": { "type": "keyword" }
      }
    }
  }
}
```

두 템플릿에 모두 맞는 인덱스와, 첫 템플릿에만 맞는 인덱스를 만들고 매핑을 비교합니다.

```http Kibana
PUT multi_data_index

GET multi_data_index/_mapping

PUT multi_user_index

GET multi_user_index/_mapping
```

```text
multi_data_index → "properties": { "name": { "type": "keyword" } }
multi_user_index → "properties": { "age": { "type": "integer" }, "name": { "type": "text" } }
```

`multi_data_index`에는 priority가 큰 `multi_template2`만 적용되어 `age` 필드가 **없습니다.** 두 템플릿의 매핑은 합쳐지지 않습니다.

### 만들기 전에 미리 보기

인덱스를 만들지 않고 어떤 템플릿이 적용될지 볼 수 있습니다.

```http Kibana
POST _index_template/_simulate_index/multi_data_index2
```

```text
{
  "template": {
    …
    "mappings": { "properties": { "name": { "type": "keyword" } } },
    "aliases": {}
  },
  "overlapping": [
    { "name": "multi_template1", "index_patterns": [ "multi_*" ] }
  ]
}
```

`template`은 이 이름으로 만들면 적용될 설정과 매핑입니다. `overlapping`에는 **적용된 템플릿과 패턴이 겹치는 다른 템플릿**이 나옵니다. 여기서는 `multi_template1`(`multi_*`)도 이 이름에 맞았지만 priority가 낮아 밀렸습니다.

> [!NOTE]
> 패턴이 겹치는 템플릿에 같은 priority를 주면 만드는 단계에서 거절됩니다. 예를 들어 `multi_data_*` 패턴, priority 2인 템플릿을 하나 더 만들면 `… that have the same priority [2], multiple index templates may not match during index creation, please use a different priority` 오류가 납니다.

## 6. 템플릿 지우기

> 📘 개념 [C3. 인덱스 템플릿](concept.md#c3-인덱스-템플릿)

`test_template`을 지우고, 이미 있던 `test_index1`과 새로 만드는 `test_index2`를 비교합니다.

```http Kibana
DELETE _index_template/test_template

GET test_index1/_mapping

PUT test_index2/_doc/1
{
  "name": "kim",
  "age": 10,
  "gender": "male"
}

GET test_index2/_mapping
```

| 인덱스 | `age` 형식 | 까닭 |
| --- | --- | --- |
| `test_index1` | `short` | 템플릿이 있을 때 만들어졌고, 템플릿을 지워도 바뀌지 않음 |
| `test_index2` | `long` | 템플릿을 지운 뒤 만들어져 다이내믹 매핑을 따름 |

## 7. 다이내믹 템플릿

> 📘 개념 [C5. 다이내믹 템플릿](concept.md#c5-다이내믹-템플릿)

### 문자열은 모두 keyword로

```http Kibana
PUT dynamic_index1
{
  "mappings": {
    "dynamic_templates": [
      {
        "my_string_fields": {
          "match_mapping_type": "string",
          "mapping": {
            "type": "keyword"
          }
        }
      }
    ]
  }
}

PUT dynamic_index1/_doc/1
{
  "name": "mr.kim",
  "age": 40
}

GET dynamic_index1/_mapping
```

```text
"properties": {
  "age": { "type": "long" },
  "name": { "type": "keyword" }
}
```

응답에는 앞에서 정한 `dynamic_templates`가 먼저 나오고, 그 아래 `properties`에 실제로 만들어진 필드가 나옵니다. 문자열인 `name`은 규칙에 따라 `keyword` 하나로, 숫자인 `age`는 규칙에 맞지 않아 보통의 다이내믹 매핑대로 `long`이 되었습니다.

### 이름으로 고르기 — match와 unmatch

```http Kibana
PUT dynamic_index2
{
  "mappings": {
    "dynamic_templates": [
      {
        "my_long_fields": {
          "match": "long_*",
          "unmatch": "*_text",
          "mapping": {
            "type": "long"
          }
        }
      }
    ]
  }
}

PUT dynamic_index2/_doc/1
{
  "long_num": "5",
  "long_text": "170"
}

GET dynamic_index2/_mapping
```

```text
"properties": {
  "long_num": { "type": "long" },
  "long_text": {
    "type": "text",
    "fields": {
      "keyword": { "type": "keyword", "ignore_above": 256 }
    }
  }
}
```

| 필드 | `match: long_*` | `unmatch: *_text` | 결과 |
| --- | --- | --- | --- |
| `long_num` | 맞음 | 해당 없음 | 규칙 적용 → `long` (`"5"`는 숫자 5로 색인) |
| `long_text` | 맞음 | 걸림 | 규칙 건너뜀 → text + keyword |

## 8. 분석기 비교하기

> 📘 개념 [C6. 분석기의 구조](concept.md#c6-분석기의-구조) · [C7. 내장 분석기와 _analyze](concept.md#c7-내장-분석기와-_analyze)

### 내장 분석기

영어 문장 하나를 `stop` 분석기로 나눠 봅니다.

```http Kibana
POST _analyze
{
  "analyzer": "stop",
  "text": "The 10 most loving dog breeds"
}
```

```text
{
  "tokens": [
    { "token": "most", "start_offset": 7, "end_offset": 11, "type": "word", "position": 1 },
    { "token": "loving", "start_offset": 12, "end_offset": 18, "type": "word", "position": 2 },
    { "token": "dog", "start_offset": 19, "end_offset": 22, "type": "word", "position": 3 },
    { "token": "breeds", "start_offset": 23, "end_offset": 29, "type": "word", "position": 4 }
  ]
}
```

`The`(불용어)와 `10`(글자가 아님)이 사라졌습니다. `"analyzer"`를 `standard`, `whitespace`, `simple`, `keyword`로 바꿔 가며 실행해 결과를 비교합니다.

| 분석기 | 결과 |
| --- | --- |
| `standard` | `the` `10` `most` `loving` `dog` `breeds` |
| `whitespace` | `The` `10` `most` `loving` `dog` `breeds` |
| `simple` | `the` `most` `loving` `dog` `breeds` |
| `stop` | `most` `loving` `dog` `breeds` |
| `keyword` | `The 10 most loving dog breeds` |

### 단계별로 보기 — explain

`stop` 분석기는 `lowercase` 토크나이저와 `stop` 토큰 필터를 묶은 것입니다. 두 부품을 직접 조합하고 `"explain": true`를 주면 단계마다 결과를 보여 줍니다.

```http Kibana
POST _analyze
{
  "tokenizer": "lowercase",
  "filter": ["stop"],
  "text": "The 10 most loving dog breeds",
  "explain": true
}
```

```text
"detail": {
  "custom_analyzer": true,
  "charfilters": [],
  "tokenizer": {
    "name": "lowercase",
    "tokens": [ { "token": "the", … }, { "token": "most", … }, { "token": "loving", … }, { "token": "dog", … }, { "token": "breeds", … } ]
  },
  "tokenfilters": [
    {
      "name": "stop",
      "tokens": [ { "token": "most", … }, { "token": "loving", … }, { "token": "dog", … }, { "token": "breeds", … } ]
    }
  ]
}
```

토크나이저 단계에서 `10`이 빠지고 `the`가 소문자가 되며, stop 필터 단계에서 `the`가 버려집니다. 부품 대신 `{"analyzer": "stop", "explain": true}`처럼 내장 분석기 이름을 주면 단계 구분 없이 `"analyzer": {"name": "stop", "tokens": […]}` 한 덩어리로 최종 결과만 나옵니다.

### 토크나이저 바꿔 보기

이메일 주소를 standard 토크나이저와 `uax_url_email` 토크나이저로 나눠 봅니다.

```http Kibana
POST _analyze
{
  "tokenizer": "uax_url_email",
  "text": "email: elastic@elk-company.example.com"
}

POST _analyze
{
  "tokenizer": "standard",
  "text": "email: elastic@elk-company.example.com"
}
```

| 토크나이저 | 결과 |
| --- | --- |
| `uax_url_email` | `email` `elastic@elk-company.example.com` |
| `standard` | `email` `elastic` `elk` `company.example.com` |

이메일로 검색해야 하는 필드라면 `uax_url_email`이 알맞습니다.

### 토큰 필터 더해 보기

```http Kibana
POST _analyze
{
  "tokenizer": "standard",
  "filter": ["uppercase"],
  "text": "The 10 most loving dog breeds."
}
```

결과는 `THE` `10` `MOST` `LOVING` `DOG` `BREEDS`입니다. 토크나이저가 자른 토큰을 필터가 대문자로 바꿨습니다.

이번에는 소문자 필터 뒤에 낱말을 어간으로 줄이는 `stemmer` 필터를 더합니다.

```http Kibana
POST _analyze
{
  "tokenizer": "standard",
  "filter": ["lowercase", "stemmer"],
  "text": "The 10 most loving dog breeds"
}
```

결과는 `the` `10` `most` `love` `dog` `breed`입니다. `loving`이 `love`로, `breeds`가 `breed`로 줄었습니다. 이 필터를 쓴 필드는 검색어도 같이 줄이므로 `love`로 찾아도 `loving`이 든 문서가 나옵니다.

## 9. 커스텀 분석기

> 📘 개념 [C8. 커스텀 분석기](concept.md#c8-커스텀-분석기)

`lions`를 불용어로 버리는 분석기 `my_analyzer`를 정의한 인덱스 `customer_analyzer`를 만듭니다.

```http Kibana
PUT customer_analyzer
{
  "settings": {
    "analysis": {
      "filter": {
        "my_stopwords": {
          "type": "stop",
          "stopwords": [
            "lions"
          ]
        }
      },
      "analyzer": {
        "my_analyzer": {
          "type": "custom",
          "char_filter": [],
          "tokenizer": "standard",
          "filter": [
            "lowercase",
            "my_stopwords"
          ]
        }
      }
    }
  }
}
```

이 인덱스의 `_analyze`로 분석기를 시험합니다.

```http Kibana
GET customer_analyzer/_analyze
{
  "analyzer": "my_analyzer",
  "text": "Cats Lions Dogs"
}
```

```text
{
  "tokens": [
    { "token": "cats", "start_offset": 0, "end_offset": 4, "type": "<ALPHANUM>", "position": 0 },
    { "token": "dogs", "start_offset": 11, "end_offset": 15, "type": "<ALPHANUM>", "position": 2 }
  ]
}
```

`Lions`가 소문자 `lions`가 된 뒤 불용어로 버려졌습니다. 버려진 자리(위치 1)는 비어 있고 `dogs`는 위치 2 그대로입니다.

> [!NOTE]
> 인덱스 없이 `POST _analyze`에 `"analyzer": "my_analyzer"`를 주면 `failed to find global analyzer [my_analyzer]` 오류가 납니다. 커스텀 분석기는 정의한 인덱스 안에서만 쓸 수 있습니다.

### 필터 순서 바꾸기

같은 인덱스에서 필터 순서만 바꿔 시험합니다. 인덱스의 분석기를 고치지 않고 부품을 즉석에서 조합합니다.

```http Kibana
GET customer_analyzer/_analyze
{
  "tokenizer": "standard",
  "filter": ["lowercase", "my_stopwords"],
  "text": "Cats Lions Dogs"
}

GET customer_analyzer/_analyze
{
  "tokenizer": "standard",
  "filter": ["my_stopwords", "lowercase"],
  "text": "Cats Lions Dogs"
}
```

| 필터 순서 | 결과 |
| --- | --- |
| `lowercase` → `my_stopwords` | `cats` `dogs` |
| `my_stopwords` → `lowercase` | `cats` `lions` `dogs` |

둘째 순서에서는 불용어 검사 때 아직 `Lions`(대문자)라서 `lions`와 같지 않으므로 버려지지 않았습니다.

## 10. Nori로 한국어 나누기

> 📘 개념 [C9. 한국어 분석기 Nori](concept.md#c9-한국어-분석기-nori)

### standard와 nori 비교

```http Kibana
POST _analyze
{
  "analyzer": "standard",
  "text": "국민대학교에서 검색 엔진을 배웠습니다"
}

POST _analyze
{
  "analyzer": "nori",
  "text": "국민대학교에서 검색 엔진을 배웠습니다"
}
```

| 분석기 | 결과 |
| --- | --- |
| `standard` | `국민대학교에서` `검색` `엔진을` `배웠습니다` |
| `nori` | `국민` `대` `학교` `검색` `엔진` `배우` |

standard는 띄어쓰기 단위로만 자릅니다. nori는 형태소로 자른 뒤 조사(`에서`, `을`)와 어미(`었`, `습니다`)를 버리고, 동사는 어간(`배우`)만 남깁니다.

### 토크나이저만 써 보기

`nori` 분석기 안의 토크나이저만 쓰면 품사 필터가 없어 조사·어미까지 모두 보입니다. 두 요청을 실행한 뒤, 둘째 요청의 `"mixed"`를 `"none"`으로 바꿔 한 번 더 실행합니다.

```http Kibana
POST _analyze
{
  "tokenizer": "nori_tokenizer",
  "text": "국민대학교에서 검색 엔진을 배웠습니다"
}
```

```http Kibana
POST _analyze
{
  "tokenizer": {
    "type": "nori_tokenizer",
    "decompound_mode": "mixed"
  },
  "text": "국민대학교에서 검색 엔진을 배웠습니다"
}
```

| 토크나이저 설정 | 결과 |
| --- | --- |
| 기본(`discard`) | `국민` `대` `학교` `에서` `검색` `엔진` `을` `배우` `었` `습니다` |
| `none` | `국민` `대학교` `에서` `검색` `엔진` `을` `배웠` `습니다` |
| `mixed` | `국민` `대학교` `대` `학교` `에서` `검색` `엔진` `을` `배웠` `배우` `었` `습니다` |

`decompound_mode`를 주지 않으면 `discard`입니다. 여기에 품사 필터 `nori_part_of_speech`를 더하면 조사·어미가 빠집니다.

```http Kibana
POST _analyze
{
  "tokenizer": "nori_tokenizer",
  "filter": ["nori_part_of_speech"],
  "text": "국민대학교에서 검색 엔진을 배웠습니다"
}
```

결과는 `국민` `대` `학교` `검색` `엔진` `배우`로, 앞의 `nori` 분석기와 같습니다.

### Nori 분석기로 색인하고 검색하기

`mixed` 토크나이저와 품사 필터, 소문자 필터를 묶은 분석기 `korean`을 만들고, `contents` 필드에 지정합니다. 비교를 위해 standard로 분석하는 하위 필드 `contents.std`도 둡니다.

```http Kibana
PUT nori_index
{
  "settings": {
    "analysis": {
      "tokenizer": {
        "nori_mixed": {
          "type": "nori_tokenizer",
          "decompound_mode": "mixed"
        }
      },
      "analyzer": {
        "korean": {
          "type": "custom",
          "tokenizer": "nori_mixed",
          "filter": ["nori_part_of_speech", "lowercase"]
        }
      }
    }
  },
  "mappings": {
    "properties": {
      "contents": {
        "type": "text",
        "analyzer": "korean",
        "fields": {
          "std": {
            "type": "text",
            "analyzer": "standard"
          }
        }
      }
    }
  }
}
```

필드에 지정한 분석기를 확인합니다.

```http Kibana
POST nori_index/_analyze
{
  "field": "contents",
  "text": "국민대학교에서 Elasticsearch를 배웠습니다"
}
```

결과는 `국민` `대학교` `대` `학교` `elasticsearch` `배웠` `배우`입니다. `배웠`이 보이는 것은 mixed 모드가 나누기 전의 원래 모양도 남기기 때문입니다. 문서 세 개를 넣습니다.

```http Kibana
POST nori_index/_bulk?refresh=true
{"index":{"_id":"1"}}
{"contents":"국민대학교에서 Elasticsearch를 배웠습니다"}
{"index":{"_id":"2"}}
{"contents":"서울에는 대학교가 많습니다"}
{"index":{"_id":"3"}}
{"contents":"초등학교 운동장에서 뛰었습니다"}
```

`학교`로 두 필드를 검색해 비교합니다.

```http Kibana
GET nori_index/_search
{
  "query": {
    "match": {
      "contents.std": "학교"
    }
  }
}
```

```http Kibana
GET nori_index/_search
{
  "query": {
    "match": {
      "contents": "학교"
    }
  }
}
```

| 검색 | 결과 | 까닭 |
| --- | --- | --- |
| `contents.std`에 `학교` | 0건 | 용어가 `국민대학교에서`, `대학교가`, `초등학교`처럼 덩어리 |
| `contents`에 `학교` | 3건 (2·1·3번) | 세 문서 모두 `학교`로 나뉘어 색인됨 |

`"대학교"`로 바꿔 `contents`를 검색하면 1·2번 두 건만 나옵니다. 검색어도 `대학교` `대` `학교`로 분석되지만, Elasticsearch는 이 세 용어를 「`대학교`, 또는 `대` 바로 뒤에 `학교`」로 찾습니다. 「초등학교」에는 `학교`만 있고 `대학교`도 `대`도 없어 맞지 않습니다. `"elasticsearch"`나 `"ELASTICSEARCH"`로 찾으면 소문자 필터 덕분에 1번 문서가 나옵니다.

## 11. Python으로 분석기 비교하기

> 📘 개념 [C9. 한국어 분석기 Nori](concept.md#c9-한국어-분석기-nori) · [C7. 내장 분석기와 _analyze](concept.md#c7-내장-분석기와-_analyze)

문장 하나를 여러 분석기로 한 번에 나눠 보는 도구입니다. Dev Tools에서 요청을 하나씩 바꿔 실행하던 일을 한꺼번에 합니다. `es.indices.analyze()`가 Dev Tools의 `POST _analyze`와 같습니다.

접속 부분(`.env` 읽기, `localhost` 확인, `verify_certs=False`)은 2장 9절의 코드와 같습니다. 인증서 확인을 끄는 코드라 `.env`의 `ES_URL`이 `localhost`가 아니면 접속하지 않고 멈춥니다. 다른 컴퓨터의 서버에 접속할 때는 `ca_certs`로 인증서를 확인합니다(1장 C13).

```python file=labs/03_mapping_analyzer/analyze_text.py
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
        print(f"[{name}] 실패: {reason}. Nori가 설치됐는지 1장 8절을 확인하세요.")
        continue
    tokens = [t["token"] for t in resp["tokens"]]
    print(f"[{name}]")
    print("  " + " | ".join(tokens))

es.close()
```

Elasticsearch를 켜 둔 채, VS Code 터미널이 교재 저장소 폴더(`rag-search-textbook`)인지 확인하고(2장 9절) 실행합니다. 명령은 Windows와 macOS에서 같습니다. 문장을 주지 않으면 기본 문장을 분석합니다.

```bat
uv run labs/03_mapping_analyzer/analyze_text.py
```

```text
분석할 문장: 국민대학교에서 Elasticsearch를 배웠습니다

[standard]
  국민대학교에서 | elasticsearch를 | 배웠습니다
[whitespace]
  국민대학교에서 | Elasticsearch를 | 배웠습니다
[nori]
  국민 | 대 | 학교 | elasticsearch | 배우
[nori_tokenizer (discard)]
  국민 | 대 | 학교 | 에서 | Elasticsearch | 를 | 배우 | 었 | 습니다
[nori_tokenizer (none)]
  국민 | 대학교 | 에서 | Elasticsearch | 를 | 배웠 | 습니다
[nori_tokenizer (mixed)]
  국민 | 대학교 | 대 | 학교 | 에서 | Elasticsearch | 를 | 배웠 | 배우 | 었 | 습니다
[nori_tokenizer + 품사 필터]
  국민 | 대 | 학교 | Elasticsearch | 배우
```

명령 뒤에 큰따옴표로 묶은 문장을 주면 그 문장을 분석합니다. 따옴표 없이 주면 띄어 쓴 첫 낱말(`초등학교`)만 분석합니다.

```bat
uv run labs/03_mapping_analyzer/analyze_text.py "초등학교 운동장에서 뛰었습니다"
```

```text
분석할 문장: 초등학교 운동장에서 뛰었습니다

[standard]
  초등학교 | 운동장에서 | 뛰었습니다
…
[nori_tokenizer (none)]
  초등 | 학교 | 운동장 | 에서 | 뛰 | 었 | 습니다
[nori_tokenizer (mixed)]
  초등 | 학교 | 운동장 | 운동 | 장 | 에서 | 뛰 | 었 | 습니다
…
```

첫 실행 결과에서 `nori` 분석기는 `Elasticsearch`를 소문자로 바꾸지만, `nori_tokenizer`만 쓰면 대문자가 그대로입니다. `nori` 분석기 안에 `lowercase` 필터가 들어 있기 때문입니다.

문장에 `!`가 있으면 macOS에서는 큰따옴표 대신 **작은따옴표**로 감쌉니다. macOS 터미널(zsh)은 큰따옴표 안의 `!`도 특수 문자로 봅니다. 그래서 `"Beautiful Day!"`로 주면 `dquote>`가 나오며 멈춥니다. 이때는 `Ctrl`+`C`로 빠져나옵니다. Windows 명령 프롬프트는 작은따옴표를 따옴표로 인식하지 않으므로 큰따옴표를 그대로 씁니다. 결과 첫 줄이 `분석할 문장: Beautiful Day!`이면 문장이 제대로 전달된 것입니다.

```bat Windows
uv run labs/03_mapping_analyzer/analyze_text.py "Beautiful Day!"
```

```bash macOS
uv run labs/03_mapping_analyzer/analyze_text.py 'Beautiful Day!'
```

## 12. 실습 인덱스와 템플릿 지우기

> 📘 개념 [C3. 인덱스 템플릿](concept.md#c3-인덱스-템플릿)

**「직접 해보기」를 마친 뒤** 이 장에서 만든 것을 지웁니다. 「직접 해보기」 1번이 5절의 두 템플릿을 쓰기 때문입니다. 템플릿까지 지우지 않으면 나중에 같은 이름의 인덱스를 다시 만들 때 템플릿이 또 적용됩니다.

```http Kibana
DELETE _index_template/multi_template1,multi_template2

DELETE index3,test_index1,test_index2,train_index1,nori_index?ignore_unavailable=true

DELETE multi_data_index,multi_user_index,customer_analyzer?ignore_unavailable=true

DELETE dynamic_index1,dynamic_index2,dynamic_index3,html_index?ignore_unavailable=true
```

첫 요청은 5절의 두 템플릿을 지웁니다. 템플릿도 이름을 쉼표로 이어 여러 개를 한 번에 지울 수 있습니다. 다만 목록 중 하나라도 없으면 아무것도 지우지 않고 `index_template_missing_exception`(404)을 냅니다. 인덱스 삭제와 달리 `ignore_unavailable` 옵션도 받지 않습니다. 그래서 6절에서 이미 지운 `test_template`은 넣지 않았습니다.

나머지 세 요청은 인덱스 열두 개를 읽기 쉽게 나눠 지웁니다. 「직접 해보기」의 `dynamic_index3`, `html_index`도 함께 넣었습니다. 풀이에서 이미 지웠더라도 `ignore_unavailable=true` 덕분에 오류 없이 넘어갑니다. 네 요청 모두 `{"acknowledged": true}`가 나오면 끝입니다. `GET _cat/indices/*,-.*?v`로 남은 인덱스를 확인합니다.

## 직접 해보기

> 📘 개념 [C4. 템플릿 우선순위](concept.md#c4-템플릿-우선순위) · [C5. 다이내믹 템플릿](concept.md#c5-다이내믹-템플릿) · [C8. 커스텀 분석기](concept.md#c8-커스텀-분석기) · [C9. 한국어 분석기 Nori](concept.md#c9-한국어-분석기-nori)

1. 5절의 두 템플릿이 있을 때 `multi_data_2026`, `multi_log`, `data_multi_1` 세 이름으로 인덱스를 만들면 각각 어떤 매핑이 되는지 먼저 예상하고, `_simulate_index`로 확인해 보세요. 12절을 먼저 실행해 템플릿이 없다면 5절의 두 `PUT _index_template` 요청을 다시 실행합니다.
2. 새로 들어오는 문자열 필드를 모두 **Nori로 분석하는 text**(하위 필드 `keyword` 포함)로 만드는 다이내믹 템플릿을 정해 인덱스 `dynamic_index3`을 만듭니다. 그다음 `{"title": "국민대학교 도서관"}`을 넣고 `title`에 `match "학교"`로 검색해 보세요.
3. HTML 태그를 지우고(`html_strip` 캐릭터 필터), standard로 자르고, 소문자로 바꾸는 커스텀 분석기 `html_analyzer`를 정의한 인덱스 `html_index`를 만듭니다. 이 분석기로 `"<p>Elastic &amp; <b>Kibana</b></p>"`를 분석해 보세요.
4. `analyze_text.py`로 `"엘라스틱서치를 배웠다"`를 분석해 보세요. `엘라스틱서치`가 어떻게 잘리나요? 한 낱말로 남기려면 어떻게 해야 할까요?

<details>
<summary>1번 풀이</summary>

```http Kibana
POST _index_template/_simulate_index/multi_data_2026

POST _index_template/_simulate_index/multi_log

POST _index_template/_simulate_index/data_multi_1
```

| 인덱스 이름 | 맞는 템플릿 | 결과 |
| --- | --- | --- |
| `multi_data_2026` | 1, 2 | `multi_template2` → `name: keyword`만 |
| `multi_log` | 1 | `multi_template1` → `age: integer`, `name: text` |
| `data_multi_1` | 없음 | `{}` (빈 응답) — `multi_`로 **시작하지** 않아 다이내믹 매핑을 따름 |

`multi_log`의 `overlapping`에 나오는 `multi_template2`는 두 템플릿의 패턴(`multi_*`, `multi_data_*`)이 서로 겹친다는 뜻일 뿐, `multi_log`에 맞았다는 뜻은 아닙니다.

</details>

<details>
<summary>2번 풀이</summary>

```http Kibana
PUT dynamic_index3
{
  "mappings": {
    "dynamic_templates": [
      {
        "korean_strings": {
          "match_mapping_type": "string",
          "mapping": {
            "type": "text",
            "analyzer": "nori",
            "fields": { "keyword": { "type": "keyword", "ignore_above": 256 } }
          }
        }
      }
    ]
  }
}

PUT dynamic_index3/_doc/1?refresh=true
{ "title": "국민대학교 도서관" }

GET dynamic_index3/_mapping

GET dynamic_index3/_search
{ "query": { "match": { "title": "학교" } } }
```

매핑에서 `title`이 `"analyzer": "nori"`인 text와 `title.keyword`로 만들어지고, `학교` 검색에 1건이 나옵니다. 다 보았으면 `DELETE dynamic_index3`으로 지웁니다.

</details>

<details>
<summary>3번 풀이</summary>

```http Kibana
PUT html_index
{
  "settings": {
    "analysis": {
      "analyzer": {
        "html_analyzer": {
          "type": "custom",
          "char_filter": ["html_strip"],
          "tokenizer": "standard",
          "filter": ["lowercase"]
        }
      }
    }
  }
}

GET html_index/_analyze
{
  "analyzer": "html_analyzer",
  "text": "<p>Elastic &amp; <b>Kibana</b></p>"
}
```

결과는 `elastic` `kibana`입니다. 캐릭터 필터가 태그를 지우고 `&amp;`를 `&`로 바꾼 뒤, standard 토크나이저가 `&`를 문장 부호로 보고 버렸습니다. 다 보았으면 `DELETE html_index`로 지웁니다.

</details>

<details>
<summary>4번 풀이</summary>

```bat
uv run labs/03_mapping_analyzer/analyze_text.py "엘라스틱서치를 배웠다"
```

`nori` 결과는 `엘라스틱` `서치` `배우`입니다. Nori 사전에 「엘라스틱서치」가 없어 두 낱말로 잘렸습니다. `nori_tokenizer`의 `user_dictionary_rules`에 낱말을 더하면 한 낱말로 남습니다.

```http Kibana
POST _analyze
{
  "tokenizer": {
    "type": "nori_tokenizer",
    "user_dictionary_rules": ["엘라스틱서치"]
  },
  "filter": ["nori_part_of_speech"],
  "text": "엘라스틱서치를 배웠다"
}
```

결과는 `엘라스틱서치` `배우`입니다. 실제 인덱스에서는 10절의 `nori_index`처럼 `settings.analysis.tokenizer`에 이 설정으로 토크나이저를 정의해 씁니다.

</details>

네 문제를 다 풀었으면 12절의 요청을 모두 실행해 이 장에서 만든 인덱스와 템플릿을 지웁니다. 12절을 먼저 했더라도 1번에서 템플릿을 다시 만들었다면 한 번 더 실행합니다.

## 완료 확인

- [ ] `index3`에서 새 필드 추가는 되고, `age` 형식 변경과 범위를 넘는 값은 거절되는 것을 확인했다.
- [ ] `test_template`을 만들고, `test_index1`의 `age`가 `short`, 주 샤드가 3개인 것을 확인했다.
- [ ] `train_index1`은 템플릿이 적용되지 않아 `age`가 `long`인 것을 확인했다.
- [ ] `multi_data_index`에 priority가 큰 템플릿 하나만 적용된 것을 확인했다.
- [ ] 템플릿을 지운 뒤에도 `test_index1`의 매핑이 그대로이고, 새 `test_index2`는 다이내믹 매핑인 것을 확인했다.
- [ ] `dynamic_index1`, `dynamic_index2`에서 다이내믹 템플릿 규칙대로 형식이 정해진 것을 확인했다.
- [ ] 필터 순서를 바꾸면 `lions`가 남는 것을 확인했다.
- [ ] `nori_index`에서 `학교` 검색이 `contents.std`는 0건, `contents`는 3건인 것을 확인했다.
- [ ] `analyze_text.py`를 실행해 분석기별 결과를 비교했다.
- [ ] 실습 인덱스와 템플릿을 지웠다.

## 정리

- 매핑은 인덱스를 만들 때 정합니다. 필드는 나중에 더할 수 있지만 이미 정한 형식은 바꿀 수 없습니다.
- 인덱스 템플릿은 이름 패턴이 맞는 인덱스가 **새로 만들어질 때** 적용되고, 여러 개가 맞으면 priority가 가장 큰 하나만 씁니다.
- 다이내믹 템플릿은 값의 종류와 필드 이름으로 새 필드의 형식을 정합니다.
- 분석기는 캐릭터 필터 → 토크나이저 → 토큰 필터 순서로 동작하며, `_analyze`로 미리 시험합니다.
- 한국어 필드에는 Nori 분석기를 지정해야 「학교」 같은 낱말로 찾을 수 있습니다.

## 문제가 생겼을 때

> 📘 개념 [C1. 매핑 — 다이내믹 매핑과 명시적 매핑](concept.md#c1-매핑--다이내믹-매핑과-명시적-매핑) · [C4. 템플릿 우선순위](concept.md#c4-템플릿-우선순위) · [C8. 커스텀 분석기](concept.md#c8-커스텀-분석기) · [C9. 한국어 분석기 Nori](concept.md#c9-한국어-분석기-nori)

| 증상 | 확인할 것 |
| --- | --- |
| `resource_already_exists_exception` | 같은 이름의 인덱스가 이미 있습니다. 실습을 다시 하는 중이면 `DELETE 인덱스이름`으로 지우고 다시 만듭니다. |
| `DELETE _index_template/…`에서 `index_template [이름] missing`(404) | 적은 템플릿 중 하나가 이미 없어서 나머지도 지워지지 않았습니다. `GET _index_template/multi_*`로 남은 템플릿을 보고, 남은 이름만 적어 다시 지웁니다. |
| `mapper [필드] cannot be changed from type [A] to [B]` | 정해진 형식은 바꿀 수 없습니다. 인덱스를 지우고 새 매핑으로 다시 만듭니다(데이터가 있으면 `_reindex`). |
| 템플릿을 만들었는데 인덱스 매핑이 다이내믹 매핑이다 | 인덱스가 템플릿보다 먼저 만들어졌거나, 이름이 패턴과 맞지 않습니다. `_simulate_index`로 확인하고 인덱스를 지운 뒤 다시 만듭니다. |
| 템플릿을 만들 때 `same priority … multiple index templates may not match` | 패턴이 겹치는 템플릿이 같은 priority를 갖고 있습니다. priority를 다르게 줍니다. |
| `failed to find global analyzer [my_analyzer]` | 커스텀 분석기를 인덱스 없이 불렀습니다. `GET 인덱스이름/_analyze`로 부릅니다. |
| `failed to find global analyzer [nori]`, `failed to find global tokenizer under [nori_tokenizer]`, `Unknown tokenizer type [nori_tokenizer]` | Nori가 설치되지 않았습니다. Elasticsearch를 `Ctrl`+`C`로 끄고(Windows에서 `(Y/N)?`가 나오면 `Y`) 1장 8절 「한국어 분석기(Nori) 설치」를 따라 설치한 뒤 다시 켭니다. `GET _cat/plugins?v`에 `analysis-nori`가 보여야 합니다. |
| 클러스터 상태가 `yellow` | 노드가 하나라 복제본을 둘 곳이 없을 뿐입니다(1장 C15). 실습에는 문제없습니다. |
| `_bulk`에서 `Malformed action/metadata line` 오류 | 동작 줄(`{"index":{"_id":"1"}}`)과 문서 줄이 짝을 이루지 않습니다. 동작 줄 다음에 문서 줄이 하나씩 있는지 확인합니다(2장 「문제가 생겼을 때」). |
| `uv run`에서 `Failed to spawn: labs/…` | 교재 저장소 폴더(`rag-search-textbook`) 밖에서 실행했습니다. 터미널 줄 앞의 경로가 그 폴더 이름으로 끝나는지 보고, 아니면 2장 9절처럼 그 폴더로 옮긴 뒤 다시 실행합니다. |
| `analyze_text.py`에서 `연결 실패`·`인증 실패`·`내 컴퓨터(localhost)에만 접속합니다` | 1장 「문제가 생겼을 때」의 `check_es.py` 항목과 같습니다. Elasticsearch가 켜져 있는지, `.env`의 `ES_URL`이 `https://localhost:9200`이고 `ES_PASSWORD`가 맞는지 확인합니다. |
| `analyze_text.py`가 문장의 첫 낱말만 분석한다 | 문장을 따옴표로 감싸지 않았습니다. 띄어 쓴 문장은 큰따옴표로 감쌉니다(11절). |
| macOS에서 `dquote>`가 나오며 멈추거나, `zsh: event not found`·`zsh: no matches found`가 나온다 | zsh는 큰따옴표 안의 `!`와 따옴표 밖의 `?`·`*`를 특수 문자로 봅니다. `Ctrl`+`C`로 빠져나와 문장 전체를 작은따옴표로 감싸 다시 실행합니다(11절). |
| `nori_index`에서 `학교` 검색이 `contents`도 0건 | `PUT nori_index` 요청을 건너뛰고 문서부터 넣어 `contents`가 다이내믹 매핑(standard 분석기)으로 만들어졌을 수 있습니다. `GET nori_index/_mapping`에 `"analyzer": "korean"`이 없으면 `DELETE nori_index`로 지우고 10절의 `PUT nori_index`부터 다시 합니다. |
