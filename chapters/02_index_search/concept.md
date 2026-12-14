# 2장 개념 정리 · 색인과 검색 기초

2장 실습에서 인덱스와 문서를 다루고 검색할 때 **무슨 일이 일어나는지** 정리합니다. 따라 할 순서는 [실습](lab.md)에 있고, 실습의 각 단계에는 여기의 개념 번호(C1, C2…)가 📘 표시로 적혀 있습니다.

## C1. 클러스터·인덱스·문서·필드

Elasticsearch의 데이터는 네 단계로 담깁니다. 큰 상자 안에 작은 상자가 들어 있는 모양입니다.

```mermaid
flowchart LR
    C["클러스터<br/>Elasticsearch 전체"] --> I1["인덱스 index2<br/>회원 정보"]
    C --> I2["인덱스 orders<br/>주문 정보"]
    I1 --> D1["문서 _id=1<br/>{name, age, gender}"]
    I1 --> D2["문서 _id=2"]
    D1 --> F["필드<br/>name: mike"]
```

| 단위 | 뜻 | 관계형 DB에 빗대면 |
| --- | --- | --- |
| 클러스터 | Elasticsearch 서버 전체. 이 교재에서는 내 컴퓨터의 노드 하나 | 데이터베이스 서버 |
| 인덱스(index) | 성격이 같은 문서를 모아 두는 이름 붙은 묶음 | 테이블 |
| 문서(document) | 저장의 기본 단위. JSON 객체 하나. 인덱스 안에서 `_id`로 구별 | 행(row) |
| 필드(field) | 문서 안의 `이름: 값` 한 쌍 | 열(column) |

한 프로젝트는 보통 클러스터 하나를 쓰고, 그 안에 데이터 성격에 따라 인덱스를 여러 개 만듭니다.

### 인덱스를 나누는 기준

- **스키마(필드 구성)가 다르면 나눕니다.** 회원 정보(이름·나이)와 장바구니(상품명·날짜)는 필드가 전혀 다르므로 한 인덱스에 섞지 않습니다.
- **관리하기 좋게 나눕니다.** 인덱스 하나에 문서를 아주 많이 넣을 수 있지만, 너무 커지면 검색할 때 살펴볼 데이터가 많아져 느려지고 관리도 어려워집니다. 그래서 운영할 때는 인덱스 크기에 기준을 두고, 로그처럼 계속 쌓이는 데이터는 날짜별로 인덱스를 나누기도 합니다(3장의 인덱스 템플릿이 이때 쓰입니다).

### 인덱스 이름 규칙

| 규칙 | 예 |
| --- | --- |
| 대문자는 쓸 수 없음 (영어는 소문자로) | `index2` ○ · `Index2` ✕ |
| `\` `/` `*` `?` `"` `<` `>` `#` `,` `:` 세로 막대, 공백은 쓸 수 없음 | `my index` ✕ |
| `-` `_` `+`로 시작할 수 없음 | `_test` ✕ |
| 255바이트 이하 | — |

한글 이름도 만들 수는 있지만, 주소창·명령줄에서 다루기 쉽도록 영어 소문자·숫자·`-`·`_`로 짓는 것이 안전합니다.

`.`으로 시작하는 이름(`.kibana`, `.internal.alerts-…`)은 Kibana와 Elasticsearch가 내부용으로 쓰는 인덱스입니다. 직접 만들거나 지우지 않습니다.

## C2. REST 요청으로 하는 CRUD

문서를 저장(Create)·읽기(Read)·수정(Update)·삭제(Delete)하는 네 가지 동작을 **CRUD**라고 합니다. Elasticsearch에서는 모두 1장에서 본 REST 요청(메서드 + 경로)으로 합니다. 경로의 `_doc`, `_update`처럼 `_`로 시작하는 부분은 Elasticsearch가 정해 둔 **예약어**이고, 나머지(인덱스 이름, 문서 아이디)는 사용자가 정합니다.

| 하는 일 | 요청 | 결과 |
| --- | --- | --- |
| 인덱스 만들기 | `PUT index1` | 빈 인덱스 생성 |
| 인덱스 정보 보기 | `GET index1` | 설정(settings)·매핑(mappings) |
| 인덱스 지우기 | `DELETE index1` | 인덱스와 안의 문서가 **모두** 사라짐 |
| 문서 넣기(아이디 지정) | `PUT index2/_doc/1` + 본문 | 없으면 만들고(`created`), 있으면 **통째로 덮어씀**(`updated`) |
| 문서 넣기(아이디 자동) | `POST index2/_doc` + 본문 | Elasticsearch가 겹치지 않는 `_id`를 만들어 붙임 |
| 문서 읽기 | `GET index2/_doc/1` | `_source`에 저장한 JSON 그대로 |
| 일부 필드만 고치기 | `POST index2/_update/1` + `{"doc": {…}}` | 적은 필드만 바뀌고 나머지는 유지 |
| 문서 지우기 | `DELETE index2/_doc/2` | `deleted` |

없는 인덱스에 문서를 넣으면 Elasticsearch가 **인덱스를 자동으로 만들고** 필드 형식도 알아서 정합니다(C5).

### 응답에서 볼 항목

```json
{
  "_index": "index2",
  "_id": "1",
  "_version": 2,
  "result": "updated",
  "_shards": { "total": 2, "successful": 1, "failed": 0 }
}
```

| 항목 | 뜻 |
| --- | --- |
| `_index`, `_id` | 어느 인덱스의 어느 문서인지 |
| `_version` | 문서의 버전 번호. 만들면 1, 덮어쓰거나 고치거나 지울 때마다 1씩 늘어남 |
| `result` | `created` · `updated` · `deleted` · `not_found`. `_update`로 이미 같은 값을 보내면 아무것도 바꾸지 않고 `noop`(`_version`도 그대로) |
| `_shards` | 몇 개의 샤드(주 샤드 + 복제본)에 써야 했고 몇 개에 썼는지. 노드가 하나라 복제본을 못 써서 `total: 2`, `successful: 1`이 정상(1장 C15) |
| `found` | 읽기(`GET _doc`)에서 문서가 있는지. 없으면 HTTP `404`와 `"found": false` |

요청이 실패했을 때 오는 오류 응답은 C10에서 봅니다.

### 수정은 사실 「새로 쓰기」

Elasticsearch가 문서를 담는 저장 구조는 한 번 쓰면 바꾸지 않습니다. `_update`도 안에서는 기존 문서를 읽어 고친 뒤 **새 문서로 다시 쓰고** 옛것을 지운 것으로 표시합니다. 그래서 수정이 잦은 데이터에는 비용이 크고, 로그처럼 쌓기만 하는 데이터에 잘 맞습니다. 개별 문서를 자주 고쳐야 하는 업무라면 관계형 DB 같은 다른 저장소를 함께 쓰는 편이 낫습니다.

## C3. 아이디 조회와 검색 — 새로 고침

문서를 읽는 길은 두 가지입니다.

| 방법 | 요청 | 특징 |
| --- | --- | --- |
| 아이디로 조회 | `GET index2/_doc/1` | 아이디를 알아야 함. 저장 **즉시** 읽힘 |
| 검색 | `GET index2/_search` + 쿼리 | 조건으로 찾음. **새로 고침 뒤에야** 찾아짐 |

검색은 역색인(C7)을 거칩니다. 새로 저장한 문서를 역색인에 반영해 검색할 수 있게 만드는 작업을 **새로 고침(refresh)**이라고 합니다. 새로 고침은 기본으로 **1초마다** 자동으로 일어납니다. 그래서 문서를 넣자마자(1초 안에) 검색하면 방금 넣은 문서가 빠질 수 있습니다. Dev Tools에서 손으로 실행할 때는 거의 보이지 않지만, 프로그램으로 넣고 곧바로 검색하면 자주 겪습니다. 덧붙여, 30초 넘게 검색 요청이 없던 인덱스는 자동 새로 고침을 쉬었다가 다음 검색이 들어올 때 새로 고칩니다.

| 해결 방법 | 하는 일 |
| --- | --- |
| 저장 요청에 `?refresh=true` | 그 요청 직후 바로 새로 고침. 실습·테스트용 |
| 저장 요청에 `?refresh=wait_for` | 다음 자동 새로 고침까지 기다렸다가 응답. 새로 고침을 따로 더 하지 않음 |
| `POST 인덱스/_refresh` | 지금 바로 새로 고침 |

새로 고침은 비용이 드는 작업이라, 문서를 많이 넣을 때 매번 `refresh=true`를 붙이면 느려집니다. 실습에서는 「넣고 바로 확인」하기 위해 씁니다.

## C4. 벌크 API — 여러 동작을 한 번에

문서 100개를 넣으려고 요청을 100번 보내면 왕복 시간이 쌓입니다. **벌크(bulk) API**는 여러 동작을 요청 하나에 담아 보냅니다.

```text
POST _bulk
{"index":{"_index":"index2","_id":"4"}}        ← 동작 줄: 무엇을, 어디에
{"name":"park","age":30,"gender":"female"}     ← 문서 줄: 저장할 내용
{"delete":{"_index":"index2","_id":"2"}}       ← delete는 동작 줄만
```

| 동작 | 줄 수 | 뜻 |
| --- | --- | --- |
| `index` | 2줄 | 넣기. 같은 아이디가 있으면 덮어씀 |
| `create` | 2줄 | 새로 넣기. 같은 아이디가 있으면 그 줄만 실패 |
| `update` | 2줄 | 둘째 줄에 `{"doc": {…}}` |
| `delete` | 1줄 | 지우기 |

- 형식은 **NDJSON**(줄마다 JSON 하나)입니다. JSON 하나를 **한 줄에** 쓰고, 줄 사이에 쉼표를 넣지 않으며, 중간에 빈 줄을 두지 않습니다. 마지막 줄 끝에도 줄바꿈이 있어야 합니다.
- Kibana Dev Tools는 보내기 전에 본문을 정리해 줍니다. 여러 줄로 펼친 JSON은 한 줄로 합치고, 빈 줄은 빼고, 끝의 줄바꿈도 붙입니다. curl이나 Python으로 벌크 파일을 그대로 보낼 때는 이 규칙을 직접 지켜야 합니다.
- 경로에 인덱스를 쓰면(`POST index2/_bulk`) 동작 줄의 `_index`를 생략할 수 있습니다.
- 벌크는 읽기를 하지 않습니다. 넣기·고치기·지우기만 합니다.
- 일부 동작이 실패해도 나머지는 실행됩니다. 응답 맨 위의 **`"errors": false`**를 먼저 확인하고, `true`면 `items`에서 `status`가 400대인 줄을 찾습니다.

## C5. 매핑과 다이내믹 매핑

**매핑(mapping)**은 필드마다 「어떤 형식으로 저장하고 어떻게 검색할지」를 정한 설정입니다. 관계형 DB의 스키마에 해당합니다. 매핑을 미리 정하지 않고 문서를 넣으면, Elasticsearch가 처음 들어온 값을 보고 형식을 정합니다. 이렇게 자동으로 정하는 방식을 **다이내믹 매핑(dynamic mapping)**이라고 합니다.

| JSON 값 | 정해지는 형식 |
| --- | --- |
| `25` (정수) | `long` |
| `1.5` (소수) | `float` |
| `true` | `boolean` |
| `"2026-11-26"` 처럼 날짜 모양 문자열 | `date` |
| 그 밖의 문자열 `"mike"` | `text` + 하위 필드 `keyword` (C6) |
| `{ … }` (객체) | `object` — 안의 필드마다 다시 정함 (`geoip.city_name`처럼 점으로 이어 부름) |

- 형식은 **처음 들어온 값으로 정해지고, 그 뒤로는 바뀌지 않습니다.** `age`가 `long`으로 정해진 뒤 `"20"`(따옴표 속 숫자)을 넣으면 숫자로 바꿔 받아 줍니다. 그러나 `"twenty"`처럼 숫자로 바꿀 수 없는 값은 `document_parsing_exception` 오류로 거절합니다.
- 숫자로 바꿔 받아 준 경우에도 `_source`에는 **보낸 그대로**(`"20"`) 남습니다. 검색과 집계는 바뀐 숫자로 합니다.
- 새 필드는 언제든 추가됩니다. 다른 문서에 `country` 필드가 처음 나오면 그때 매핑에 더해집니다.

다이내믹 매핑은 편하지만, 처음 값이 우연히 엉뚱하면 형식도 엉뚱하게 굳습니다. 그래서 실제 서비스에서는 매핑을 직접 정합니다(3장).

## C6. text와 keyword — 문자열을 담는 두 방법

다이내믹 매핑은 문자열을 두 가지로 동시에 저장합니다.

```json
"name": {
  "type": "text",
  "fields": {
    "keyword": { "type": "keyword", "ignore_above": 256 }
  }
}
```

| | `text` (`name`) | `keyword` (`name.keyword`) |
| --- | --- | --- |
| 저장 방법 | 분석기로 **용어 여러 개로 나눠** 저장 | 값 **전체를 용어 하나로** 저장 |
| `"Beautiful Day!"`의 용어 | `beautiful`, `day` | `Beautiful Day!` |
| 잘하는 일 | 낱말로 나눠 찾기(전문 검색, full-text search) | 값이 정확히 같은지 찾기, 집계, 정렬 |
| 어울리는 데이터 | 제목, 본문, 상품명 | 국가 코드, 요일, 상태, 아이디 |
| 집계·정렬 | 기본으로 안 됨 (오류) | 됨 |

- 필드 하나를 두 방식으로 저장하는 것을 **멀티 필드(multi-field)**라고 합니다. 원래 필드는 `name`, 하위 필드는 `name.keyword`로 부릅니다. 문서에는 `name` 하나만 넣었지만 색인은 두 벌 생깁니다.
- `ignore_above: 256`은 256자보다 긴 문자열은 keyword로 색인하지 않는다는 뜻입니다. 긴 본문은 통째로 같은지 비교할 일이 드물기 때문입니다.
- text 필드로 집계하면 `Fielddata is disabled on [contents]` 오류가 납니다. text는 용어로 나뉘어 있어 「값 하나」가 없고, 집계·정렬이 읽는 열 저장소(doc values, 4장 C1)도 만들지 않기 때문입니다. 집계·정렬은 `.keyword`로 합니다.

## C7. 역색인과 분석

1장 C8에서 본 **역색인(inverted index)**은 「용어 → 그 용어가 든 문서」 목록입니다. text 필드는 저장할 때 **분석기(analyzer)**가 글을 용어로 나눠 이 목록에 넣습니다. 매핑에서 분석기를 정하지 않으면 **standard 분석기**를 씁니다.

```mermaid
flowchart LR
    S["Beautiful Day!"] --> T["standard 분석기<br/>낱말로 나누고<br/>소문자로 바꾸고<br/>문장 부호 버림"]
    T --> R1["beautiful · 위치 0"]
    T --> R2["day · 위치 1"]
    R1 --> IX[("contents 역색인")]
    R2 --> IX
```

text 필드의 역색인에는 용어만 있는 것이 아니라, 용어가 문서의 **몇 번째 낱말(position)**인지도 함께 기록됩니다. 위치 정보는 「낱말 순서까지 맞는지」 보는 `match_phrase`(C8)가 씁니다. keyword 필드는 값 전체가 용어 하나라 위치를 기록하지 않습니다.

```text
contents (text 역색인)
├─ beautiful → 문서 1, 위치 0
└─ day       → 문서 1, 위치 1

contents.keyword (keyword 역색인)
└─ Beautiful Day! → 문서 1
```

분석기는 나눈 낱말(토큰)마다 원문에서 몇 번째 글자에서 시작하고 끝나는지(**offset**, `start_offset`·`end_offset`)도 알려 줍니다. `beautiful`은 0에서 시작해 9 바로 앞에서 끝납니다(끝 번호는 포함하지 않음). 이 글자 위치는 기본 설정에서는 역색인에 저장되지 않고, 아래 두 API가 그때그때 분석해 보여 줍니다.

### 분석 결과를 눈으로 보는 두 API

| API | 무엇을 보여 주나 |
| --- | --- |
| `POST 인덱스/_analyze` + `{"field": …, "text": …}` | 그 필드의 분석기가 **아무 문장**을 어떻게 나누는지 (저장하지 않음) |
| `GET 인덱스/_termvectors/아이디` | **저장된 문서 하나**가 실제로 어떤 용어로 색인됐는지 |

분석기의 속 구조(캐릭터 필터·토크나이저·토큰 필터)와 한국어 분석기 Nori는 3장에서 다룹니다.

## C8. match와 term — 검색어를 나누느냐, 그대로 쓰느냐

검색 쿼리는 크게 두 갈래입니다. 글을 낱말로 나눠 찾는 **전문 쿼리**(full-text query, 전문은 「글 전체」라는 뜻)와, 값을 나누지 않고 그대로 찾는 **용어 수준 쿼리**(term-level query)입니다.

| | 전문 쿼리 `match` | 용어 수준 쿼리 `term` |
| --- | --- | --- |
| 검색어 처리 | 필드의 분석기로 **검색어도 나눔** | 검색어를 **그대로** 용어 하나로 씀 |
| `"Beautiful Day"`로 찾으면 | `beautiful`, `day` 중 하나라도 있는 문서 | 역색인에 `Beautiful Day`라는 용어가 있는 문서 |
| 대소문자·문장 부호 | 분석기가 정리해 주므로 무관 | 한 글자라도 다르면 못 찾음 |
| 어울리는 필드 | `text` | `keyword`, 숫자, 날짜 |
| 비유 | 인터넷 검색창 | SQL의 `WHERE country = 'KR'` |

같은 문서(`contents: "beautiful day"`)에 보낸 결과입니다.

| 쿼리 | 검색어가 찾는 용어 | `contents` 역색인 | 결과 |
| --- | --- | --- | --- |
| `match contents "beautiful day"` | `beautiful` 또는 `day` | 둘 다 있음 | 1건 |
| `term contents "day"` | `day` | 있음 | 1건 |
| `term contents "Day"` | `Day` | 없음 (`day`만 있음) | 0건 |
| `term contents "beautiful day"` | `beautiful day` (한 덩어리) | 없음 (나뉘어 있음) | 0건 |
| `term contents.keyword "beautiful day"` | `beautiful day` | keyword 역색인에 있음 | 1건 |
| `term contents.keyword "day"` | `day` | 없음 (`beautiful day` 통째뿐) | 0건 |

**text 필드에는 match, keyword 필드에는 term**을 쓰면 헷갈릴 일이 없습니다. text 필드에 term을 쓰면 분석된 모양(소문자 낱말)을 정확히 맞혀야만 찾힙니다. keyword 필드에 match를 쓰면, keyword는 나누지 않으므로 결국 term처럼 값이 통째로 같아야 찾힙니다.

### match의 두 가지 변형

- **`operator: "and"`**: match는 기본으로 나눈 용어 중 **하나라도**(OR) 있으면 찾습니다. `"operator": "and"`를 주면 **모두** 있어야 찾습니다.
- **`match_phrase`**: 용어가 모두 있고 **순서와 간격까지** 검색어와 같아야 찾습니다. C7의 위치 정보를 씁니다. 「빨간색 바지」처럼 낱말이 붙어 있어야 뜻이 되는 구(phrase)를 찾을 때 씁니다.

| 쿼리 | `beautiful day` 문서 |
| --- | --- |
| `match "day night"` | 찾음 (`day`가 있음) |
| `match "day night"` + `operator: and` | 못 찾음 (`night`가 없음) |
| `match_phrase "beautiful day"` | 찾음 |
| `match_phrase "day beautiful"` | 못 찾음 (순서가 다름) |

## C9. 검색 응답 읽기

```json
{
  "took": 6,
  "timed_out": false,
  "hits": {
    "total": { "value": 1, "relation": "eq" },
    "max_score": 0.5753642,
    "hits": [
      { "_index": "term_match_index", "_id": "1", "_score": 0.5753642,
        "_source": { "contents": "beautiful day" } }
    ]
  }
}
```

| 항목 | 뜻 |
| --- | --- |
| `took` | 검색에 걸린 시간(밀리초) |
| `hits.total.value` | 조건에 맞는 **전체** 문서 수. `relation`이 `eq`면 정확한 값, `gte`면 「적어도 이만큼」(기본으로 10,000까지만 정확히 셈) |
| `hits.hits` | 실제로 돌려준 문서들. 기본 **10건**까지만 오고, 더 받으려면 `size`를 줌 |
| `_score` | 검색어와 얼마나 관련 있는지(관련도) 나타내는 점수. 높을수록 위에 옴 |
| `max_score` | 가장 높은 `_score`. 찾은 문서가 없으면 `null` |
| `_source` | 저장할 때 보낸 원본 JSON |

`_score`는 **BM25**라는 공식으로 계산합니다. 검색어 낱말이 문서에 자주 나올수록, 다른 문서에는 드문 낱말일수록, 필드가 짧을수록 높습니다. `match "beautiful day"`(0.575)가 `match "day"`(0.288)보다 높은 것은 맞은 낱말이 둘이기 때문입니다. BM25는 13장에서 자세히 봅니다. `term`도 점수를 매기지만, 조건에 맞는지만 볼 때는 점수를 계산하지 않는 필터로 쓰기도 합니다(6장 C3).

## C10. 오류 응답 읽기

요청이 실패하면 응답 본문에 `error`와 `status`(HTTP 상태 코드)가 옵니다. 없는 인덱스를 읽으면(`GET index5`) 다음과 같습니다.

```json
{
  "error": {
    "root_cause": [ … ],
    "type": "index_not_found_exception",
    "reason": "no such index [index5]",
    …
  },
  "status": 404
}
```

| 항목 | 뜻 |
| --- | --- |
| `error.type` | 오류의 종류. `index_not_found_exception`, `document_parsing_exception` 등 |
| `error.reason` | 무엇이 잘못됐는지 알려 주는 설명. **가장 먼저 읽을 곳** |
| `error.root_cause` | Elasticsearch가 골라 준 실제 원인. 검색 오류는 `error.reason`이 `all shards failed`뿐이라 `root_cause`의 `reason`을 읽음 |
| `error.caused_by` | 이 오류를 일으킨 안쪽 오류. 더 자세한 까닭이 있을 수 있음 (예: `For input string: "twenty"`) |
| `status` | HTTP 상태 코드 |

1장 C12의 상태 코드에 이 장부터 만날 수 있는 것을 더해 정리합니다.

| 상태 코드 | 뜻 | 할 일 |
| --- | --- | --- |
| `200` · `201` | 성공 (`201`은 새로 만듦) | — |
| `400` | 요청 본문이나 값이 틀림 | `error.reason`을 읽고 고침 |
| `404` | 인덱스나 문서가 없음 | 이름과 아이디를 확인 |
| `405` | 그 경로에 쓸 수 없는 메서드 (예: `PUT index2/_search`) | 메서드를 확인 (`_search`는 `GET`·`POST`만 받음) |
| `429` | 요청이 너무 많아 서버가 바쁨 | 잠시 뒤 다시 보냄 |
| `5xx` | 서버 쪽 오류 | Elasticsearch 터미널에 찍힌 로그를 확인 |

## 핵심 정리

- 클러스터 안에 인덱스, 인덱스 안에 JSON 문서, 문서 안에 필드가 있습니다. 필드 구성이 다른 데이터는 인덱스를 나눕니다(C1).
- 문서는 `PUT 인덱스/_doc/아이디`로 넣고(같은 아이디면 덮어씀), `_update`로 일부만 고치고, `DELETE`로 지웁니다. `_version`과 `result`로 무슨 일이 일어났는지 확인합니다(C2).
- 아이디 조회는 즉시 되지만 검색은 새로 고침(기본 1초) 뒤에 됩니다(C3).
- 벌크 API는 NDJSON 형식으로 여러 동작을 한 번에 보내고, 응답의 `errors`부터 확인합니다(C4).
- 다이내믹 매핑은 처음 들어온 값으로 형식을 정하고, 정해진 형식에 맞지 않는 값은 거절합니다(C5).
- 문자열은 낱말로 나눈 `text`와 통째로 둔 `keyword`(`.keyword`) 두 벌로 색인됩니다(C6·C7).
- `match`는 검색어도 분석해 낱말로 찾고, `term`은 검색어를 그대로 찾습니다. text에는 match, keyword에는 term을 씁니다(C8).
- 검색 응답의 `hits.total`은 전체 건수, `hits.hits`는 돌려준 문서(기본 10건), `_score`는 관련도입니다(C9). 요청이 실패하면 `status`와 `error.reason`부터 읽습니다(C10).

## 확인 질문

1. `PUT index2/_doc/1`을 같은 본문으로 두 번 실행하면 두 번째 응답의 `result`와 `_version`은 무엇인가요?
2. `age`가 `long`으로 매핑된 인덱스에 `"age": "20"`과 `"age": "twenty"`를 각각 넣으면 어떻게 되나요?
3. `contents`에 `"Beautiful Day!"`를 넣었습니다. `term contents "Beautiful"`과 `match contents "BEAUTIFUL"`의 결과는 각각 몇 건이고, 왜 그런가요?
4. 국가 코드별 주문 수를 세려고 합니다. `country`와 `country.keyword` 중 무엇으로 집계해야 하고, 다른 쪽을 쓰면 어떻게 되나요?
5. 프로그램에서 문서를 넣고 곧바로 `_search`를 했더니 0건이 나왔습니다. 그런데 `GET _doc/아이디`로는 보입니다. 이유와 해결 방법은 무엇인가요?

<details>
<summary>확인 질문 풀이</summary>

1. 같은 아이디가 이미 있으므로 통째로 덮어써 `result`는 `updated`, `_version`은 2입니다. 내용이 같아도 새로 쓴 것으로 칩니다.
2. `"20"`은 숫자로 바꿀 수 있어 저장됩니다(`_source`에는 `"20"` 그대로 남음). `"twenty"`는 바꿀 수 없어 `document_parsing_exception`(400)으로 거절됩니다.
3. `term "Beautiful"`은 0건입니다. 역색인에는 소문자 `beautiful`만 있는데 term은 검색어를 그대로 찾기 때문입니다. `match "BEAUTIFUL"`은 검색어도 분석해 `beautiful`로 바꾸므로 1건입니다.
4. `country.keyword`로 집계합니다. text인 `country`로 집계하면 `Fielddata is disabled` 오류가 납니다.
5. 검색은 새로 고침(기본 1초마다) 뒤에야 새 문서를 찾고, 아이디 조회는 즉시 읽기 때문입니다. 넣을 때 `refresh=true`(또는 `wait_for`)를 주거나, 검색 전에 `_refresh`를 호출합니다.

</details>
