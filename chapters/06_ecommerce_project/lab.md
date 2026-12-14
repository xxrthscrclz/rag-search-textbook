# 6장 실습 · 종합 실습: 주문 데이터 검색과 분석

Kibana의 샘플 주문 데이터로 주문을 검색하고, 통계를 계산하고, 결과를 검증합니다. 문제마다 요구사항과 출력 형식을 읽고 필요한 Elasticsearch 요청을 직접 작성한 뒤, **Kibana Dev Tools**와 **Python**에서 각각 실행해 결과를 비교합니다.

> 📘 개념 [C1. 원본은 그대로, 실습 인덱스에서 고친다](concept.md#c1-원본은-그대로-실습-인덱스에서-고친다)

### 진행 방법

- 문제마다 먼저 스스로 요청을 작성해 실행하고, 그다음 풀이 상자와 비교합니다. 요구사항을 만족하면 풀이와 다른 방법도 좋습니다.
- AI 도구가 제안한 요청도 직접 실행해 요구사항을 만족하는지, 결과가 맞는지 확인합니다. AI 도구에 코드나 오류 메시지를 붙여 넣을 때 `.env`의 비밀번호는 넣지 않습니다.
- 대시보드는 Kibana에서 만들고, 파일 저장과 가공은 Python으로 합니다.

| 이 장에서 쓰는 것 | 이름 |
| --- | --- |
| 원본 인덱스 (조회만) | `kibana_sample_data_ecommerce` (4장 1절에서 넣은 샘플 데이터) |
| 인덱스 템플릿 | `orders-template` |
| 실습 인덱스 | `orders-001`, `orders-002`, `orders-003` (직접 해보기 3번은 `orders-004`) |
| Kibana 대시보드 | `주문 분석` |
| 실습 코드 | `labs/06_ecommerce_project/` 의 `es.py`, `ex1_…` ~ `ex6_…` |
| 만들어지는 파일 | `labs/06_ecommerce_project/output/` 의 `targets_3_1.csv`, `orders.jsonl`, `order_products.csv` |

템플릿과 실습 인덱스는 11절에서 지웁니다. 원본 인덱스는 지우지 않습니다.

### 연습문제 한눈에 보기

연습문제는 1번부터 6번까지(작은 문제 12개)입니다. 앞 문제에서 만든 것을 이어 쓰는 곳은 <span class="nwt">1-1 → 1-2</span>(같은 템플릿), <span class="nwt">5-1 → 5-2</span>(같은 대시보드), <span class="nwt">6-1 → 6-2</span>(`orders.jsonl`) 세 군데입니다. 2번부터 6번까지는 모두 1절의 공통 분석 기간을 씁니다.

| 절 · 문제 | 연습할 것 | 개념 | 실습 코드 |
| --- | --- | --- | --- |
| 2 · 1-1 | 템플릿으로 인덱스 만들기, 벌크 복사, 수정·삭제·다시 넣기 | C1 | `ex1_copy_orders.py` |
| 3 · 1-2 | 다이내믹 템플릿으로 `*_id` 필드를 keyword로 | C2 | (Dev Tools만) |
| 4 · 2-1, 2-2 | `bool` 쿼리(`filter`·`must`·`should`), 정렬, `_name` | C3·C5 | `ex2_search_orders.py` |
| 5 · 3-1, 3-2 | 조건을 더하며 건수 세기, `filters` 집계로 교집합·합집합 | C4·C7 | `ex3_condition_counts.py` |
| 6 · 4-1, 4-2 | `terms` 집계로 국가 순위, 두 순위 비교 | C8 | `ex4_country_rank.py` |
| 7 · 5-1 | `date_histogram` 일별 표, 기간 비교, Lens 대시보드 | C9·C10 | `ex5_daily_compare.py` |
| 8 · 5-2 | 금액 변화와 비중(%p) 변화 구분, 대시보드 필터 | C9·C10 | `ex5_daily_compare.py` |
| 9 · 6-1 | PIT + `search_after`로 전체 추출, 파일과 집계 비교 | C6·C11 | `ex6_export_orders.py` |
| 10 · 6-2 | 주문을 상품 행으로 펼치기, 중복 합계 피하기 | C12 | `ex6_flatten_products.py` |

## 1. 공통 준비

> 📘 개념 [C4. 기간 조건과 날짜 경계](concept.md#c4-기간-조건과-날짜-경계) · [C11. 결과 검증 — 색인된 값과 원본 값](concept.md#c11-결과-검증--색인된-값과-원본-값)

### 데이터 확인

```http Kibana
GET kibana_sample_data_ecommerce/_count
```

`"count": 4675`가 나오면 됩니다. 인덱스가 없다는 오류가 나면 4장 1절을 보고 샘플 데이터를 넣습니다.

### Python 예제 실행

`es.py`는 Elasticsearch 접속을 확인하고 샘플 주문 10건을 검색합니다. 접속 정보는 1장에서 만든 `.env`에서 읽으므로 코드에 비밀번호를 적지 않습니다.

```python file=labs/06_ecommerce_project/es.py
"""6장 실습: Elasticsearch 접속을 확인하고 샘플 주문을 검색한다.

교재 저장소 폴더에서 실행:
    uv run labs/06_ecommerce_project/es.py

아래 query 값을 바꾸면 다른 검색 조건을 실행할 수 있습니다.
"""

import json
import os
import sys
from urllib.parse import urlparse

from dotenv import load_dotenv
from elasticsearch import AuthenticationException, Elasticsearch
from elasticsearch import ConnectionError as ESConnectionError

INDEX = "kibana_sample_data_ecommerce"

load_dotenv()  # .env 파일의 값을 환경 변수로 읽어 온다 (비밀번호를 코드에 적지 않는다)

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

# 1. 접속 확인
try:
    info = es.info()
except AuthenticationException:
    sys.exit("인증 실패: .env의 ES_USERNAME, ES_PASSWORD를 확인하세요.")
except ESConnectionError:
    sys.exit(f"연결 실패: Elasticsearch가 켜져 있는지, 주소({os.environ['ES_URL']})가 맞는지 확인하세요.")
print("클러스터:", info["cluster_name"])
print("서버 버전:", info["version"]["number"])

# 2. 검색: query를 바꾸면서 연습문제를 풉니다.
query = {"match_all": {}}
response = es.search(
    index=INDEX,
    query=query,
    size=10,                 # 이번 요청으로 가져올 최대 문서 수
    track_total_hits=True,   # 10,000건이 넘어도 전체 건수를 정확히 센다
)

print("조건에 맞는 전체 주문 수:", response["hits"]["total"]["value"])
print("이번에 가져온 주문 수:", len(response["hits"]["hits"]))

# 3. 검색 결과 출력: 한 줄 요약, 그리고 첫 문서는 전체 내용
for hit in response["hits"]["hits"]:
    src = hit["_source"]
    print(
        f"  {src['order_id']}  {src['order_date']}  {src['geoip']['country_iso_code']}"
        f"  {src['taxful_total_price']:>8}  상품 {len(src['products'])}개"
    )

if response["hits"]["hits"]:
    first = response["hits"]["hits"][0]
    print("\n첫 문서 ID:", first["_id"])
    print(json.dumps(first["_source"], ensure_ascii=False, indent=2))

es.close()
```

교재 저장소 폴더(`rag-search-textbook`)에서 실행합니다. 이 장의 `uv run` 명령은 모두 Windows와 macOS에서 같습니다.

```bat
uv run labs/06_ecommerce_project/es.py
```

```text
클러스터: elasticsearch
서버 버전: 8.19.21
조건에 맞는 전체 주문 수: 4675
이번에 가져온 주문 수: 10
  584677  2026-12-21T09:28:48+00:00  EG     36.98  상품 2개
  584021  2026-12-20T21:59:02+00:00  AE     53.98  상품 2개
  …
첫 문서 ID: In0oY6IBpTgRPSaJe_Vk
{
  "category": [
…
```

- `query` 값을 바꾸면 다른 검색 조건을 실행할 수 있습니다. 예: `query = {"term": {"geoip.country_iso_code": "US"}}`.
- `size=10`은 이번 요청으로 가져올 최대 문서 수이고, 조건에 맞는 전체 주문 수는 `track_total_hits=True` 덕분에 따로 정확히 나옵니다.
- 주문 날짜와 첫 문서 ID(`_id`)는 샘플 데이터를 넣을 때 정해지므로 컴퓨터마다 다릅니다. 주문번호와 금액은 같습니다.
- 접속 부분(`.env` 읽기, `localhost` 확인, `verify_certs=False`)은 1장 `check_es.py`와 같고, 이 장에서 Elasticsearch에 접속하는 다른 스크립트에도 똑같이 들어 있습니다. 인증서 확인을 끄는 코드라 `.env`의 `ES_URL`이 `localhost`가 아니면 접속하지 않고 멈춥니다. 다른 컴퓨터의 서버에 접속할 때는 `ca_certs`로 인증서를 확인합니다(1장 C13).

### 필드 참고표

원본 문서와 매핑을 살펴보고, 문제를 풀 때 아래 표에서 필드 이름을 찾아 씁니다.

| 의미 | 원본 필드 | 형식 | 실습에서의 용도 |
| --- | --- | --- | --- |
| 주문번호 | `order_id` | keyword | 주문 식별, 중복 확인, 정렬 |
| 고객 ID | `customer_id` | keyword | 특정 고객의 주문 조회 또는 제외 |
| 국가 코드 | `geoip.country_iso_code` | keyword | 국가 조건, 국가별 집계 |
| 주문일 | `order_date` | date | 기간 조건, 일별 집계, 대시보드 시간 필드 |
| 주문 전체 금액 | `taxful_total_price` | **half_float** | 금액 조건, 합계, 평균 |
| 총상품 수량 | `total_quantity` | integer | 다량 주문 조건 |
| 상품 목록 | `products` | 객체 배열 | 주문에 들어 있는 상품들 |
| 상품명 | `products.product_name` | text (english 분석기) | 상품명 검색 |
| 상품 ID | `products.product_id` | long | 상품 행 단위 표의 상품 식별 |

> [!WARNING]
> `taxful_total_price`는 `half_float`라서 검색 조건·정렬·집계가 **반올림된 값**(예: 99.98 → 100)으로 계산됩니다. 2~5번 문제는 우선 이 필드를 그대로 써서 풀고, 9절(6-1)에서 원본 값과 비교해 차이를 확인합니다.

### 공통 분석 조건

다음 요청으로 가장 이른 주문일을 구합니다.

```http Kibana
GET kibana_sample_data_ecommerce/_search
{
  "size": 0,
  "aggs": {
    "first_order_date": {
      "min": {
        "field": "order_date",
        "format": "yyyy-MM-dd"
      }
    }
  }
}
```

```text
"aggregations": {
  "first_order_date": {
    "value": 1795651459000,
    "value_as_string": "2026-11-26"
  }
}
```

`value`는 1970년 1월 1일부터 센 밀리초라 사람이 읽기 어렵습니다. `format`을 준 덕분에 `value_as_string`에 날짜가 나오고, 이 날짜가 **기준일**입니다(UTC 기준). 연습문제 2~6은 아래 기간을 씁니다.

| 조건 | 정한 값 | 교재의 날짜 |
| --- | --- | --- |
| 분석 기간 | 기준일 00:00부터 14일 뒤 00:00까지 | 2026-11-26 이상 2026-12-10 미만 |
| 기간 A | 기준일 00:00부터 7일 뒤 00:00까지 | 2026-11-26 이상 2026-12-03 미만 |
| 기간 B | 기준일 7일 뒤 00:00부터 14일 뒤 00:00까지 | 2026-12-03 이상 2026-12-10 미만 |
| 날짜 경계 | UTC 기준, 시작 시각 포함, 끝 시각 제외 | `gte`, `lt`, `"time_zone": "UTC"` |

> [!IMPORTANT]
> 샘플 데이터의 날짜는 **넣은 날**에 따라 달라집니다. Dev Tools 요청의 날짜는 자기 기준일로 바꿔 씁니다. Python 스크립트는 기준일을 스스로 구하므로 고칠 필요가 없습니다. Kibana는 샘플 날짜를 요일과 시각을 지킨 채 주 단위로 옮기므로, 기준일부터 센 건수와 금액은 교재와 같게 나옵니다.

연습문제 1은 실습 인덱스를 쓰고, 2~6은 원본 인덱스에 위 기간을 적용해 씁니다.

## 2. 연습문제 1-1 · 두 인덱스에 같은 저장 규칙 적용하기

> 📘 개념 [C1. 원본은 그대로, 실습 인덱스에서 고친다](concept.md#c1-원본은-그대로-실습-인덱스에서-고친다)

주문 데이터 10건을 두 실습 인덱스에 복사합니다. 두 인덱스에는 같은 인덱스 템플릿이 적용되어야 합니다.

| 필드 | 요구 형식 |
| --- | --- |
| `order_id` | `keyword` |
| `customer_id` | `keyword` |
| `order_date` | `date` |
| `taxful_total_price` | `double` |
| `total_quantity` | `integer` |
| `geoip.country_iso_code` | `keyword` |
| `products.product_name` | `text` |

템플릿의 `index_patterns`는 `orders-*`로 하고, `template.mappings`에 위 7개 필드의 형식을 정합니다. `settings`와 `aliases`는 기본값을 씁니다. 표에 없는 필드도 원본 그대로 저장하고, 그 형식은 기본 다이내믹 매핑에 맡깁니다. 원본 인덱스의 매핑을 통째로 복사하는 것이 아닙니다.

#### 템플릿 만들기

1. 위 표의 형식을 정한 인덱스 템플릿을 등록합니다. 적용할 인덱스 이름은 `orders-*`입니다.
2. `orders-001`과 `orders-002`를 만듭니다.
3. 두 인덱스의 매핑을 조회해 위 표와 같은지 확인합니다.

#### 주문 복사하기

4. `kibana_sample_data_ecommerce`에서 주문 10건을 조회합니다.
5. 조회한 주문마다 `_source` 전체를 두 실습 인덱스에 각각 벌크로 넣습니다. 문서의 `_id`는 그 주문의 `order_id` 값으로 합니다.
6. 인덱스마다 주문이 10건씩 들어갔는지 확인합니다.

#### 주문 금액 수정하기

7. 복사한 10건 중 주문 하나를 고릅니다. 그 주문의 `order_id`와 지금의 `taxful_total_price` 값을 적어 둡니다.
8. `orders-001`에서 그 주문의 `taxful_total_price`만 기존 값보다 10 크게 고칩니다. 예: 80이면 90.
9. 같은 문서 ID로 조회해 금액이 10 늘었고 다른 필드는 그대로인지 확인합니다.
10. 금액을 7번에서 적어 둔 값으로 되돌리고, 다시 조회해 원래 금액인지 확인합니다.

#### 주문 삭제 후 다시 넣기

11. `orders-002`에서 7번에 고른 주문을 조회하고, 응답의 `_source` 전체를 따로 복사해 둡니다.
12. 그 문서 ID의 주문을 삭제합니다.
13. 같은 문서 ID로 다시 조회합니다. HTTP 상태 코드가 `404`이고 `found`가 `false`인지 확인합니다.
14. 11번에서 복사한 `_source`를 같은 문서 ID로 다시 넣습니다.
15. 같은 문서 ID로 조회해 `found`가 `true`이고 `_source`가 11번에서 복사한 내용과 같은지 확인합니다.

마지막 문서 수와 필드 형식을 아래 표와 비교합니다.

| 인덱스 | 최종 문서 수 | 필드 형식 일치 여부 |
| --- | ---: | --- |
| `orders-001` | 10 | 실행 결과 기록 |
| `orders-002` | 10 | 실행 결과 기록 |

<details>
<summary>1-1 풀이</summary>

#### 1~3. 템플릿과 인덱스

`geoip.country_iso_code`처럼 점이 들어간 필드는 객체 안의 `properties`로 씁니다.

```http Kibana
PUT _index_template/orders-template
{
  "index_patterns": ["orders-*"],
  "template": {
    "mappings": {
      "properties": {
        "order_id": { "type": "keyword" },
        "customer_id": { "type": "keyword" },
        "order_date": { "type": "date" },
        "taxful_total_price": { "type": "double" },
        "total_quantity": { "type": "integer" },
        "geoip": { "properties": { "country_iso_code": { "type": "keyword" } } },
        "products": { "properties": { "product_name": { "type": "text" } } }
      }
    }
  }
}
```

```http Kibana
PUT orders-001
```

```http Kibana
PUT orders-002
```

```http Kibana
GET orders-001,orders-002/_mapping
```

```text
"orders-001": {
  "mappings": {
    "properties": {
      "customer_id": { "type": "keyword" },
      "geoip": { "properties": { "country_iso_code": { "type": "keyword" } } },
      "order_date": { "type": "date" },
      "order_id": { "type": "keyword" },
      "products": { "properties": { "product_name": { "type": "text" } } },
      "taxful_total_price": { "type": "double" },
      "total_quantity": { "type": "integer" }
    }
  }
},
"orders-002": { … 같은 내용 … }
```

#### 4~6. 복사 (Python)

주문번호가 작은 순서로 10건을 골라 누가 실행해도 같은 주문이 복사되게 했습니다.

```python file=labs/06_ecommerce_project/ex1_copy_orders.py
"""6장 연습문제 1-1: 샘플 주문 10건을 orders-001, orders-002에 복사한다.

교재 저장소 폴더에서 실행 (먼저 Dev Tools에서 orders-template과 두 인덱스를 만든다):
    uv run labs/06_ecommerce_project/ex1_copy_orders.py

- 주문번호(order_id)가 작은 순서로 10건을 고른다 (누가 실행해도 같은 10건).
- 문서의 _id는 order_id로 정한다. 다시 실행해도 같은 _id를 덮어쓰므로 10건 그대로다.
"""

import os
import sys
from urllib.parse import urlparse

from dotenv import load_dotenv
from elasticsearch import AuthenticationException, Elasticsearch
from elasticsearch import ConnectionError as ESConnectionError

SOURCE = "kibana_sample_data_ecommerce"
TARGETS = ["orders-001", "orders-002"]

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

# 0) 두 인덱스가 템플릿으로 먼저 만들어져 있어야 한다
try:
    for index in TARGETS:
        if not es.indices.exists(index=index):
            sys.exit(f"{index} 인덱스가 없습니다. Dev Tools에서 orders-template을 등록하고 PUT {index}로 먼저 만드세요.")
except AuthenticationException:
    sys.exit("인증 실패: .env의 ES_USERNAME, ES_PASSWORD를 확인하세요.")
except ESConnectionError:
    sys.exit(f"연결 실패: Elasticsearch가 켜져 있는지, 주소({os.environ['ES_URL']})가 맞는지 확인하세요.")

# 1) 원본에서 주문 10건 조회 (4번)
resp = es.search(index=SOURCE, size=10, sort=[{"order_id": "asc"}])
orders = [hit["_source"] for hit in resp["hits"]["hits"]]
print(f"원본에서 주문 {len(orders)}건을 읽었습니다: {[o['order_id'] for o in orders]}")

# 2) _source 전체를 두 인덱스에 벌크로 넣기 (5번). 동작 줄 + 문서 줄을 번갈아 쌓는다
operations = []
for index in TARGETS:
    for order in orders:
        operations.append({"index": {"_index": index, "_id": str(order["order_id"])}})
        operations.append(order)

result = es.bulk(operations=operations, refresh="wait_for")
print(f"벌크 요청: 동작 {len(result['items'])}개, errors={result['errors']}")
if result["errors"]:
    first = next(item for item in result["items"] if "error" in item["index"])
    sys.exit(f"일부 문서가 들어가지 않았습니다: {first['index']['error']}")

# 3) 인덱스마다 10건인지 확인 (6번)
for index in TARGETS:
    print(f"{index}: {es.count(index=index)['count']}건")

# 7번에서 쓸 주문: 첫 번째 주문의 번호와 금액
pick = orders[0]
print(f"\n7번에서 고를 주문 예: order_id={pick['order_id']}, taxful_total_price={pick['taxful_total_price']}")

es.close()
```

```bat
uv run labs/06_ecommerce_project/ex1_copy_orders.py
```

```text
원본에서 주문 10건을 읽었습니다: [550375, 550385, 550405, 550412, 550425, 550428, 550452, 550466, 550471, 550472]
벌크 요청: 동작 20개, errors=False
orders-001: 10건
orders-002: 10건

7번에서 고를 주문 예: order_id=550375, taxful_total_price=35.98
```

이 스크립트가 보내는 `_bulk` 본문은 2장 6절과 같은 모양입니다. 동작 줄 `{"index": {"_index": "orders-001", "_id": "550375"}}` 다음에 원본 `_source` 한 줄이 옵니다.

#### 7~10. 금액 수정과 되돌리기

주문 550375의 금액은 35.98입니다. `_update`의 `doc`에는 바꿀 필드만 씁니다.

```http Kibana
POST orders-001/_update/550375
{
  "doc": {
    "taxful_total_price": 45.98
  }
}
```

```text
{
  "_index": "orders-001",
  "_id": "550375",
  "_version": 2,
  "result": "updated",
  …
}
```

```http Kibana
# 보여 줄 필드만 골라 조회
GET orders-001/_doc/550375?_source_includes=order_id,customer_id,order_date,total_quantity,taxful_total_price
```

```text
"_version": 2,
"found": true,
"_source": {
  "customer_id": 19,
  "order_date": "2026-11-26T00:04:19+00:00",
  "order_id": 550375,
  "taxful_total_price": 45.98,
  "total_quantity": 2
}
```

`_source_includes`는 응답에 보여 줄 필드만 고르는 옵션입니다. 이 옵션을 빼고 조회하면 다른 필드가 모두 그대로인 것을 확인할 수 있습니다. 같은 방법으로 `"taxful_total_price": 35.98`을 보내 되돌리면 `_version`이 3이 되고 금액은 35.98입니다.

#### 11~15. 삭제 후 다시 넣기

```http Kibana
GET orders-002/_doc/550375
```

응답에서 `"_source":` 바로 뒤의 `{`부터 그 짝인 `}`까지를 복사해 둡니다. `"_source":`라는 이름은 빼고, 중괄호는 포함합니다. 14번에서 이 내용을 그대로 본문으로 씁니다.

```http Kibana
DELETE orders-002/_doc/550375
```

```http Kibana
GET orders-002/_doc/550375
```

```text
{
  "_index": "orders-002",
  "_id": "550375",
  "found": false
}
```

Dev Tools 오른쪽 응답 창의 오른쪽 아래에 `404 - Not Found`가 표시됩니다. 이제 복사해 둔 `_source`를 본문으로 넣습니다.

```http Kibana
PUT orders-002/_doc/550375
{
  "category": [
    "Men's Clothing"
  ],
  "currency": "EUR",
  … 11번에서 복사한 _source의 나머지 내용 전체 …
}
```

응답은 `"result": "created"`(201)입니다. 다시 `GET orders-002/_doc/550375`로 조회하면 `"found": true`이고 `_source`가 11번과 같습니다. 바로 `GET orders-002/_count`를 하면 9가 나올 수 있습니다. 1초쯤 뒤 새로 고침이 끝나면 10입니다(개념 C1).

| 인덱스 | 최종 문서 수 | 필드 형식 일치 여부 |
| --- | ---: | --- |
| `orders-001` | 10 | 일치 |
| `orders-002` | 10 | 일치 |

7~15번을 Python으로 하면 다음과 같습니다.

| Dev Tools | Python |
| --- | --- |
| `POST orders-001/_update/550375` + `{"doc": {…}}` | `es.update(index="orders-001", id="550375", doc={"taxful_total_price": 45.98})` |
| `GET orders-002/_doc/550375` | `es.get(index="orders-002", id="550375")["_source"]` |
| `DELETE orders-002/_doc/550375` | `es.delete(index="orders-002", id="550375")` |
| 삭제 뒤 조회 (404) | `es.get(...)`가 `NotFoundError`를 냄 |
| `PUT orders-002/_doc/550375` + `_source` | `es.index(index="orders-002", id="550375", document=source)` |

</details>

## 3. 연습문제 1-2 · 필드 이름에 따라 형식 정하기

> 📘 개념 [C2. 템플릿 고치기와 다이내믹 템플릿](concept.md#c2-템플릿-고치기와-다이내믹-템플릿)

`orders-template`의 `template.mappings`에 다음 규칙을 더합니다. 이번 문제에서는 `mappings`만 고치면 됩니다.

| 새로 들어오는 필드 | 저장할 형식 |
| --- | --- |
| 이름이 `_id`로 끝나고 값이 문자열인 필드 | `keyword` |
| 그 밖의 문자열 필드 | 기본 다이내믹 매핑 (`text`와 `.keyword`) |

이 규칙은 `campaign_id`, `seller_id`뿐 아니라 앞으로 더할 `shipping_id` 같은 필드에도 적용되어야 합니다.

1. `orders-template`을 고칩니다.
2. 고친 템플릿이 적용될 새 인덱스 `orders-003`을 만듭니다.
3. 아래 문서를 `orders-003`에 넣습니다.

   ```json
   {
     "campaign_id": "SUMMER-01",
     "seller_id": "SELLER-01",
     "campaign_name": "Summer Special Sale"
   }
   ```

4. 매핑을 조회해 `campaign_id`와 `seller_id`는 `keyword`, `campaign_name`은 `text`이고 `campaign_name.keyword`도 있는지 확인합니다.
5. 아래 결과가 나오도록 검색 요청을 각각 작성합니다.

| 검색할 필드 | 검색 조건 | 예상 검색 건수 |
| --- | --- | ---: |
| `campaign_id` | 전체 값이 `SUMMER-01`과 같음 | 1 |
| `campaign_id` | 전체 값이 `SUMMER`와 같음 | 0 |
| `campaign_name` | `special`이라는 단어 포함 | 1 |

6. 같은 인덱스에 `{"shipping_id": "SHIP-01"}`을 넣고, `shipping_id`도 `keyword`로 매핑되는지 확인합니다.

<details>
<summary>1-2 풀이 — 템플릿 고치기</summary>

#### 1. 템플릿 고치기

1-1의 `properties`를 그대로 두고 `dynamic_templates`를 더한 **전체**를 다시 보냅니다(개념 C2).

```http Kibana
PUT _index_template/orders-template
{
  "index_patterns": ["orders-*"],
  "template": {
    "mappings": {
      "dynamic_templates": [
        {
          "ids_as_keyword": {
            "match_mapping_type": "string",
            "match": "*_id",
            "mapping": { "type": "keyword" }
          }
        }
      ],
      "properties": {
        "order_id": { "type": "keyword" },
        "customer_id": { "type": "keyword" },
        "order_date": { "type": "date" },
        "taxful_total_price": { "type": "double" },
        "total_quantity": { "type": "integer" },
        "geoip": { "properties": { "country_iso_code": { "type": "keyword" } } },
        "products": { "properties": { "product_name": { "type": "text" } } }
      }
    }
  }
}
```

</details>

<details>
<summary>1-2 풀이 — 새 인덱스와 확인</summary>

#### 2~4. 새 인덱스와 문서

```http Kibana
PUT orders-003
```

```http Kibana
POST orders-003/_doc?refresh=wait_for
{
  "campaign_id": "SUMMER-01",
  "seller_id": "SELLER-01",
  "campaign_name": "Summer Special Sale"
}
```

`?refresh=wait_for`는 새로 고침이 끝날 때까지 기다렸다가 응답하라는 뜻이라, 바로 검색해도 결과에 나옵니다.

```http Kibana
GET orders-003/_mapping
```

```text
"campaign_id": { "type": "keyword" },
"campaign_name": {
  "type": "text",
  "fields": { "keyword": { "type": "keyword", "ignore_above": 256 } }
},
…
"seller_id": { "type": "keyword" },
```

#### 5. 검색

전체 값이 같은지는 `term`, 단어 포함은 `match`입니다.

```http Kibana
GET orders-003/_count
{
  "query": { "term": { "campaign_id": "SUMMER-01" } }
}
```

```http Kibana
GET orders-003/_count
{
  "query": { "term": { "campaign_id": "SUMMER" } }
}
```

```http Kibana
GET orders-003/_count
{
  "query": { "match": { "campaign_name": "special" } }
}
```

결과는 차례로 `"count": 1`, `0`, `1`입니다. `campaign_id`는 keyword라 `SUMMER-01` 전체가 토큰 하나이므로 `SUMMER`로는 찾을 수 없습니다. `campaign_name`은 text라 `Special`이 소문자 `special`로 색인되어 찾을 수 있습니다.

#### 6. shipping_id

```http Kibana
POST orders-003/_doc?refresh=wait_for
{
  "shipping_id": "SHIP-01"
}
```

```http Kibana
GET orders-003/_mapping/field/shipping_id
```

```text
"shipping_id": {
  "full_name": "shipping_id",
  "mapping": { "shipping_id": { "type": "keyword" } }
}
```

처음 보는 필드도 이름 규칙에 맞으면 keyword가 됩니다. `orders-001`, `orders-002`의 매핑은 바뀌지 않습니다. 템플릿은 인덱스를 만들 때만 적용되기 때문입니다.

</details>

## 4. 연습문제 2 · 검색 결과 구성

> 📘 개념 [C3. bool 쿼리로 조건 조합하기](concept.md#c3-bool-쿼리로-조건-조합하기) · [C5. 정렬과 가져올 필드](concept.md#c5-정렬과-가져올-필드)

### 2-1. 여러 조건을 만족하는 주문 상세 조회

사용할 필드: 국가 `geoip.country_iso_code`, 금액 `taxful_total_price`, 상품명 `products.product_name`, 주문번호 `order_id`, 주문일 `order_date`.

고객 지원 담당자가 상품명에 `basic`과 `shirt`가 모두 들어 있는 주문을 찾고 있습니다. 두 단어는 주문에 든 상품명들 전체에서 찾으며, 같은 상품 하나에 함께 있어야 한다는 조건은 두지 않습니다.

- 공통 분석 기간의 주문 중 국가 코드가 `US`인 주문만 대상으로 합니다.
- 주문 전체 금액은 50 이상 200 미만입니다.
- 금액이 큰 순서로 정렬하고, 금액이 같으면 주문번호 오름차순으로 정렬합니다.
- 최대 10건을 출력합니다.
- 출력 필드는 주문번호, 국가, 주문일, 주문 전체 금액, 상품명 목록입니다.

검색된 주문마다 요구 조건을 만족하는지 확인합니다.

### 2-2. 검색어 일부만 맞는 주문까지 넓히기

사용할 필드: 국가 `geoip.country_iso_code`, 금액 `taxful_total_price`, 상품명 `products.product_name`, 주문번호 `order_id`, 검색 점수 `_score`.

공통 분석 기간에서 국가 코드가 `US`이고 주문 금액이 50 이상 200 미만인 주문을 대상으로, 상품명에 `basic` 또는 `shirt` 중 하나 이상이 있는 주문을 검색합니다. 두 단어가 모두 있는 주문에는 더 높은 검색 점수를 주도록 구성합니다.

- 검색 점수가 높은 순서로 최대 10건을 출력합니다.
- 행마다 주문번호, 상품명 목록, 검색 점수, 일치한 검색어 수를 표시합니다.
- 2-1의 조건을 만족하는 **전체** 주문번호 집합과 이번 조건의 **전체** 주문번호 집합을 구합니다. 상위 10건만으로 비교하지 않습니다.

두 결과 집합의 공통 주문 수와 이번에 추가된 주문 수를 구합니다. 점수를 높이려고 쓴 조건을 설명하고, 상품명과 문서별 점수 차이도 관찰합니다.

<details>
<summary>2-1 풀이</summary>

기간·국가·금액은 예/아니오 조건이라 `filter`에, 상품명은 `must`의 `match`(`operator: and`)에 둡니다.

```http Kibana
GET kibana_sample_data_ecommerce/_search
{
  "size": 10,
  "track_total_hits": true,
  "query": {
    "bool": {
      "filter": [
        { "range": { "order_date": { "gte": "2026-11-26", "lt": "2026-12-10", "time_zone": "UTC" } } },
        { "term": { "geoip.country_iso_code": "US" } },
        { "range": { "taxful_total_price": { "gte": 50, "lt": 200 } } }
      ],
      "must": [
        {
          "match": {
            "products.product_name": {
              "query": "basic shirt",
              "operator": "and"
            }
          }
        }
      ]
    }
  },
  "sort": [
    { "taxful_total_price": "desc" },
    { "order_id": "asc" }
  ],
  "_source": ["order_id", "geoip.country_iso_code", "order_date", "taxful_total_price", "products.product_name"]
}
```

`hits.total.value`는 9입니다. 조건에 맞는 주문이 9건뿐이라 9건이 모두 나옵니다. 첫 문서의 끝부분은 다음과 같습니다.

```text
"_score": null,
"_source": {
  "order_date": "2026-12-02T05:25:26+00:00",
  "order_id": 730517,
  "products": [ … "Basic T-shirt - dark red" … ],
  "taxful_total_price": 166.96,
  "geoip": { "country_iso_code": "US" }
},
"sort": [ 167, "730517" ]
```

필드로 정렬했으므로 `_score`는 `null`입니다. `sort`의 금액이 166.96이 아니라 `167`인 것은 색인된 `half_float` 값으로 정렬했기 때문입니다(개념 C11).

</details>

<details>
<summary>2-2 풀이</summary>

`should`에 단어마다 `match`를 하나씩 두면 맞는 조건 수만큼 점수가 더해져, 두 단어가 모두 있는 주문의 점수가 높아집니다. `minimum_should_match: 1`로 적어도 하나는 맞게 하고, `_name`으로 맞은 조건을 표시합니다.

```http Kibana
GET kibana_sample_data_ecommerce/_search
{
  "size": 10,
  "query": {
    "bool": {
      "filter": [
        { "range": { "order_date": { "gte": "2026-11-26", "lt": "2026-12-10", "time_zone": "UTC" } } },
        { "term": { "geoip.country_iso_code": "US" } },
        { "range": { "taxful_total_price": { "gte": 50, "lt": 200 } } }
      ],
      "should": [
        { "match": { "products.product_name": { "query": "basic", "_name": "basic" } } },
        { "match": { "products.product_name": { "query": "shirt", "_name": "shirt" } } }
      ],
      "minimum_should_match": 1
    }
  },
  "_source": ["order_id", "products.product_name"]
}
```

```text
"hits": {
  "total": { "value": 58, "relation": "eq" },
  "max_score": 4.6007643,
  "hits": [
    {
      "_score": 4.6007643,
      "_source": { "order_id": 550921, "products": [ … ] },
      "matched_queries": [ "shirt", "basic" ]
    },
    …
```

같은 일을 Python으로 하고, 두 결과의 **전체** 집합을 비교합니다.

```python file=labs/06_ecommerce_project/ex2_search_orders.py
"""6장 연습문제 2-1, 2-2: 여러 조건으로 주문을 찾고, 두 검색의 결과 집합을 비교한다.

교재 저장소 폴더에서 실행:
    uv run labs/06_ecommerce_project/ex2_search_orders.py
"""

import os
import sys
from datetime import date, timedelta
from urllib.parse import urlparse

from dotenv import load_dotenv
from elasticsearch import AuthenticationException, Elasticsearch
from elasticsearch import ConnectionError as ESConnectionError

INDEX = "kibana_sample_data_ecommerce"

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

# 공통 분석 기간: 가장 이른 주문일(기준일) 00:00부터 14일 뒤 00:00까지 (UTC, 끝은 제외)
try:
    first = es.search(index=INDEX, size=0, aggs={"first": {"min": {"field": "order_date", "format": "yyyy-MM-dd"}}})
except AuthenticationException:
    sys.exit("인증 실패: .env의 ES_USERNAME, ES_PASSWORD를 확인하세요.")
except ESConnectionError:
    sys.exit(f"연결 실패: Elasticsearch가 켜져 있는지, 주소({os.environ['ES_URL']})가 맞는지 확인하세요.")
base = date.fromisoformat(first["aggregations"]["first"]["value_as_string"])
start, end = base.isoformat(), (base + timedelta(days=14)).isoformat()
period = {"range": {"order_date": {"gte": start, "lt": end, "time_zone": "UTC"}}}
print(f"공통 분석 기간: {start} 00:00 ~ {end} 00:00 (UTC, 끝 제외)\n")

# 2-1과 2-2가 함께 쓰는 거르기 조건 (점수와 상관없으므로 filter에 둔다)
common_filters = [
    period,
    {"term": {"geoip.country_iso_code": "US"}},
    {"range": {"taxful_total_price": {"gte": 50, "lt": 200}}},
]

# 2-1: 상품명에 basic과 shirt가 모두 있는 주문
query_and = {
    "bool": {
        "filter": common_filters,
        "must": [{"match": {"products.product_name": {"query": "basic shirt", "operator": "and"}}}],
    }
}

# 2-2: basic 또는 shirt. 맞는 should 조건이 많을수록 점수가 더해진다. _name으로 어느 조건이 맞았는지 표시
query_or = {
    "bool": {
        "filter": common_filters,
        "should": [
            {"match": {"products.product_name": {"query": "basic", "_name": "basic"}}},
            {"match": {"products.product_name": {"query": "shirt", "_name": "shirt"}}},
        ],
        "minimum_should_match": 1,
    }
}


def names(src):
    """상품명 목록을 한 줄로 줄인다."""
    return " / ".join(p["product_name"].strip() for p in src["products"])


def all_order_ids(query):
    """조건에 맞는 주문번호 전체를 집합으로 돌려준다 (상위 10건이 아니라 전부)."""
    resp = es.search(index=INDEX, query=query, size=10000, source=["order_id"], track_total_hits=True)
    if resp["hits"]["total"]["value"] > 10000:
        sys.exit("10,000건이 넘어 한 번에 가져올 수 없습니다. 6-1의 search_after를 쓰세요.")
    return {str(hit["_source"]["order_id"]) for hit in resp["hits"]["hits"]}


# ---- 2-1 ----
resp = es.search(
    index=INDEX,
    query=query_and,
    size=10,
    sort=[{"taxful_total_price": "desc"}, {"order_id": "asc"}],  # 금액 큰 순, 같으면 주문번호 순
    source=["order_id", "geoip.country_iso_code", "order_date", "taxful_total_price", "products.product_name"],
    track_total_hits=True,
)
print(f"[2-1] basic과 shirt 모두: 전체 {resp['hits']['total']['value']}건 중 상위 {len(resp['hits']['hits'])}건")
for hit in resp["hits"]["hits"]:
    s = hit["_source"]
    print(f"  {s['order_id']}  {s['geoip']['country_iso_code']}  {s['order_date'][:19]}  {s['taxful_total_price']:>7}  {names(s)}")

# ---- 2-2 ----
resp = es.search(index=INDEX, query=query_or, size=10, source=["order_id", "products.product_name"], track_total_hits=True)
print(f"\n[2-2] basic 또는 shirt: 전체 {resp['hits']['total']['value']}건 중 점수 상위 {len(resp['hits']['hits'])}건")
for hit in resp["hits"]["hits"]:
    s = hit["_source"]
    matched = hit.get("matched_queries", [])
    print(f"  {s['order_id']}  점수 {hit['_score']:.4f}  일치 {len(matched)}개 {sorted(matched)}  {names(s)}")

# ---- 두 결과 집합 비교 ----
set_and = all_order_ids(query_and)
set_or = all_order_ids(query_or)
print(f"\n2-1 전체 {len(set_and)}건, 2-2 전체 {len(set_or)}건")
print(f"공통 주문 {len(set_and & set_or)}건, 2-2에서 새로 추가된 주문 {len(set_or - set_and)}건")
print(f"2-1에만 있는 주문 {len(set_and - set_or)}건 (0이어야 한다: 2-1의 주문은 모두 2-2 조건에도 맞으므로)")

es.close()
```

```bat
uv run labs/06_ecommerce_project/ex2_search_orders.py
```

```text
공통 분석 기간: 2026-11-26 00:00 ~ 2026-12-10 00:00 (UTC, 끝 제외)

[2-1] basic과 shirt 모두: 전체 9건 중 상위 9건
  730517  US  2026-12-02T05:25:26   166.96  Rucksack - taupe / Ankle boots - cognac / Basic T-shirt - dark red / Long sleeved top - grey multicolor
  714241  US  2026-12-01T20:06:43   144.96  Briefcase - black / Basic T-shirt - navy / Watch - brown / Trainers - black
  550921  US  2026-11-26T09:47:31   121.98  Suit - navy / Basic T-shirt - blue
  …
  555584  US  2026-11-29T20:39:50    53.98  Rucksack - khaki / Basic T-shirt - red

[2-2] basic 또는 shirt: 전체 58건 중 점수 상위 10건
  550921  점수 4.6008  일치 2개 ['basic', 'shirt']  Suit - navy / Basic T-shirt - blue
  555584  점수 4.6008  일치 2개 ['basic', 'shirt']  Rucksack - khaki / Basic T-shirt - red
  565161  점수 4.3389  일치 2개 ['basic', 'shirt']  Basic T-shirt - oliv / Light jacket - navy
  …
  730517  점수 2.9813  일치 2개 ['basic', 'shirt']  Rucksack - taupe / Ankle boots - cognac / Basic T-shirt - dark red / Long sleeved top - grey multicolor
  553689  점수 1.7108  일치 1개 ['shirt']  Shirt - grey / Trousers - black

2-1 전체 9건, 2-2 전체 58건
공통 주문 9건, 2-2에서 새로 추가된 주문 49건
2-1에만 있는 주문 0건 (0이어야 한다: 2-1의 주문은 모두 2-2 조건에도 맞으므로)
```

관찰할 점:

- 두 단어가 모두 맞은 9건이 점수 2.98~4.60으로 위에 오고, 한 단어만 맞은 주문은 1.71 이하입니다. 맞은 `should` 조건의 점수가 더해졌기 때문입니다.
- 두 단어가 모두 맞아도 점수가 다릅니다. 상품명이 짧고 상품 수가 적은 주문(`Suit - navy / Basic T-shirt - blue`)일수록 점수가 높습니다. 필드가 짧을수록 단어 하나의 무게가 커지는 BM25 점수의 성질입니다(2장 C9).
- `Sweatshirt`만 있는 주문은 shirt로 찾을 수 없습니다. 영어 분석기가 `sweatshirt`를 한 단어로 두기 때문입니다(개념 C3).
- 점수의 합으로 순서를 정하므로, 데이터에 따라서는 한 단어만 맞은 주문이 위로 올 수도 있습니다. 두 단어가 모두 맞은 주문을 더 확실히 위에 두려면 `should`에 `{"match": {"products.product_name": {"query": "basic shirt", "operator": "and", "boost": 3}}}`처럼 두 단어 모두를 요구하는 조건을 하나 더 넣어 가산점을 줍니다.

</details>

## 5. 연습문제 3 · 조건별 대상 비교

> 📘 개념 [C7. 조건별 건수와 집합 — filters 집계](concept.md#c7-조건별-건수와-집합--filters-집계) · [C4. 기간 조건과 날짜 경계](concept.md#c4-기간-조건과-날짜-경계)

### 3-1. 조건이 더해질 때 대상 건수 확인

사용할 필드: 국가 `geoip.country_iso_code`, 금액 `taxful_total_price`, 고객 `customer_id`, 주문번호 `order_id`.

국가 코드가 `US`, `GB`, `DE` 중 하나이고 주문 금액이 100 이상인 주문을 찾습니다. 고객 ID가 `22`인 주문은 뺍니다. 공통 분석 기간을 적용한 뒤 아래 순서로 조건을 하나씩 더합니다.

| 단계 | 누적 조건 | 주문 수 |
| --- | --- | ---: |
| 1 | 공통 분석 기간 | 실행 결과 |
| 2 | 단계 1 + 국가 코드가 `US`, `GB`, `DE` 중 하나 | 실행 결과 |
| 3 | 단계 2 + 주문 금액 100 이상 | 실행 결과 |
| 4 | 단계 3 + 고객 ID가 `22`인 주문 제외 | 실행 결과 |

최종 대상 전체를 주문번호, 고객 ID, 국가, 금액 열로 구성해 CSV로 저장합니다. 단계가 진행될수록 건수가 늘지 않는지, CSV 행 수가 마지막 단계의 건수와 같은지 확인합니다.

### 3-2. 두 대상의 교집합과 합집합 비교

사용할 필드: 금액 `taxful_total_price`, 상품 수량 `total_quantity`.

공통 분석 기간에서 아래 조건에 해당하는 주문 건수를 각각 구합니다.

| 대상 | 주문 수 |
| --- | ---: |
| 주문 금액이 100 이상인 주문 | 실행 결과 |
| 상품 수량이 3 이상인 주문 | 실행 결과 |
| 주문 금액이 100 이상이고 상품 수량이 3 이상인 주문 | 실행 결과 |
| 주문 금액이 100 이상이거나 상품 수량이 3 이상인 주문 | 실행 결과 |
| 주문 금액이 100 이상이고 상품 수량이 3 미만인 주문 | 실행 결과 |
| 상품 수량이 3 이상이고 주문 금액이 100 미만인 주문 | 실행 결과 |

네 번째 행의 건수가 세 번째, 다섯 번째, 여섯 번째 행의 건수를 더한 값과 같은지 확인합니다.

<details>
<summary>3-1 풀이</summary>

단계마다 `filter`에 조건을 하나씩 더해 `_count`로 셉니다. 마지막 단계의 요청은 다음과 같습니다.

```http Kibana
GET kibana_sample_data_ecommerce/_count
{
  "query": {
    "bool": {
      "filter": [
        { "range": { "order_date": { "gte": "2026-11-26", "lt": "2026-12-10", "time_zone": "UTC" } } },
        { "terms": { "geoip.country_iso_code": ["US", "GB", "DE"] } },
        { "range": { "taxful_total_price": { "gte": 100 } } }
      ],
      "must_not": [
        { "term": { "customer_id": "22" } }
      ]
    }
  }
}
```

`"count": 160`입니다. 여러 값 중 하나와 맞는지는 `terms`로, 빼기는 `must_not`으로 씁니다. `customer_id`는 keyword라 문자열 `"22"`로 찾습니다.

</details>

<details>
<summary>3-2 풀이</summary>

여섯 대상을 `filters` 집계 한 번으로 셉니다. 버킷 이름은 마음대로 정합니다.

```http Kibana
GET kibana_sample_data_ecommerce/_search
{
  "size": 0,
  "query": {
    "range": { "order_date": { "gte": "2026-11-26", "lt": "2026-12-10", "time_zone": "UTC" } }
  },
  "aggs": {
    "targets": {
      "filters": {
        "filters": {
          "1_big": { "range": { "taxful_total_price": { "gte": 100 } } },
          "2_many": { "range": { "total_quantity": { "gte": 3 } } },
          "3_big_and_many": {
            "bool": {
              "filter": [
                { "range": { "taxful_total_price": { "gte": 100 } } },
                { "range": { "total_quantity": { "gte": 3 } } }
              ]
            }
          },
          "4_big_or_many": {
            "bool": {
              "should": [
                { "range": { "taxful_total_price": { "gte": 100 } } },
                { "range": { "total_quantity": { "gte": 3 } } }
              ],
              "minimum_should_match": 1
            }
          },
          "5_big_not_many": {
            "bool": {
              "filter": [ { "range": { "taxful_total_price": { "gte": 100 } } } ],
              "must_not": [ { "range": { "total_quantity": { "gte": 3 } } } ]
            }
          },
          "6_many_not_big": {
            "bool": {
              "filter": [ { "range": { "total_quantity": { "gte": 3 } } } ],
              "must_not": [ { "range": { "taxful_total_price": { "gte": 100 } } } ]
            }
          }
        }
      }
    }
  }
}
```

```text
"targets": {
  "buckets": {
    "1_big": { "doc_count": 431 },
    "2_many": { "doc_count": 162 },
    "3_big_and_many": { "doc_count": 112 },
    "4_big_or_many": { "doc_count": 481 },
    "5_big_not_many": { "doc_count": 319 },
    "6_many_not_big": { "doc_count": 50 }
  }
}
```

3-1과 3-2를 Python으로 한 번에 실행하고, 3-1의 최종 대상을 CSV로 저장합니다.

```python file=labs/06_ecommerce_project/ex3_condition_counts.py
"""6장 연습문제 3-1, 3-2: 조건을 하나씩 더하며 건수를 세고, 최종 대상을 CSV로 저장한다.
두 조건의 교집합·합집합·차집합 건수도 한 번의 요청(filters 집계)으로 구한다.

교재 저장소 폴더에서 실행:
    uv run labs/06_ecommerce_project/ex3_condition_counts.py

결과 파일: labs/06_ecommerce_project/output/targets_3_1.csv
"""

import csv
import os
import sys
import unicodedata
from datetime import date, timedelta
from pathlib import Path
from urllib.parse import urlparse

from dotenv import load_dotenv
from elasticsearch import AuthenticationException, Elasticsearch
from elasticsearch import ConnectionError as ESConnectionError

INDEX = "kibana_sample_data_ecommerce"
OUTPUT = Path(__file__).with_name("output") / "targets_3_1.csv"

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


def pad(text, width):
    """한글은 화면에서 두 칸을 차지하므로, 화면 너비를 세어 오른쪽을 공백으로 채운다."""
    shown = sum(2 if unicodedata.east_asian_width(ch) in "WF" else 1 for ch in text)
    return text + " " * max(width - shown, 0)


# 공통 분석 기간: 가장 이른 주문일(기준일) 00:00부터 14일 뒤 00:00까지 (UTC, 끝은 제외)
try:
    first = es.search(index=INDEX, size=0, aggs={"first": {"min": {"field": "order_date", "format": "yyyy-MM-dd"}}})
except AuthenticationException:
    sys.exit("인증 실패: .env의 ES_USERNAME, ES_PASSWORD를 확인하세요.")
except ESConnectionError:
    sys.exit(f"연결 실패: Elasticsearch가 켜져 있는지, 주소({os.environ['ES_URL']})가 맞는지 확인하세요.")
base = date.fromisoformat(first["aggregations"]["first"]["value_as_string"])
start, end = base.isoformat(), (base + timedelta(days=14)).isoformat()
period = {"range": {"order_date": {"gte": start, "lt": end, "time_zone": "UTC"}}}
print(f"공통 분석 기간: {start} 00:00 ~ {end} 00:00 (UTC, 끝 제외)\n")

# ---- 3-1: 조건을 하나씩 누적 ----
country = {"terms": {"geoip.country_iso_code": ["US", "GB", "DE"]}}
amount = {"range": {"taxful_total_price": {"gte": 100}}}
customer_22 = {"term": {"customer_id": "22"}}

steps = [
    ("공통 분석 기간", {"bool": {"filter": [period]}}),
    ("+ 국가 US, GB, DE", {"bool": {"filter": [period, country]}}),
    ("+ 주문금액 100 이상", {"bool": {"filter": [period, country, amount]}}),
    ("+ 고객 22 제외", {"bool": {"filter": [period, country, amount], "must_not": [customer_22]}}),
]

print("[3-1] 단계 " + pad("조건", 22) + "주문 수")
counts = []
for i, (label, query) in enumerate(steps, 1):
    n = es.count(index=INDEX, query=query)["count"]
    counts.append(n)
    print(f"      {i}   {pad(label, 22)}{n:>6}")
print(f"      단계가 진행될수록 건수가 늘지 않는가: {all(a >= b for a, b in zip(counts, counts[1:]))}")

# 최종 대상 전체를 CSV로 (10,000건 이하이므로 한 번에 가져온다)
final_query = steps[-1][1]
resp = es.search(
    index=INDEX,
    query=final_query,
    size=10000,
    sort=[{"order_id": "asc"}],
    source=["order_id", "customer_id", "geoip.country_iso_code", "taxful_total_price"],
)
OUTPUT.parent.mkdir(exist_ok=True)
with OUTPUT.open("w", newline="", encoding="utf-8-sig") as f:  # utf-8-sig: 엑셀에서 한글이 깨지지 않게
    writer = csv.writer(f)
    writer.writerow(["주문번호", "고객 ID", "국가", "금액"])
    for hit in resp["hits"]["hits"]:
        s = hit["_source"]
        writer.writerow(
            [s["order_id"], s["customer_id"], s["geoip"]["country_iso_code"], s["taxful_total_price"]]
        )

with OUTPUT.open(encoding="utf-8-sig") as f:
    rows = sum(1 for _ in csv.reader(f)) - 1  # 머리글 한 줄 제외
print(
    f"      CSV 저장: output/{OUTPUT.name}, {rows}행"
    f" (마지막 단계 {counts[-1]}건과 같은가: {rows == counts[-1]})\n"
)

# ---- 3-2: 여섯 가지 대상을 filters 집계 한 번으로 ----
big = {"range": {"taxful_total_price": {"gte": 100}}}
many = {"range": {"total_quantity": {"gte": 3}}}
targets = {
    "1 금액 100 이상": big,
    "2 수량 3 이상": many,
    "3 금액 100 이상 그리고 수량 3 이상": {"bool": {"filter": [big, many]}},
    "4 금액 100 이상 또는 수량 3 이상": {"bool": {"should": [big, many], "minimum_should_match": 1}},
    "5 금액 100 이상, 수량 3 미만": {"bool": {"filter": [big], "must_not": [many]}},
    "6 수량 3 이상, 금액 100 미만": {"bool": {"filter": [many], "must_not": [big]}},
}
resp = es.search(
    index=INDEX,
    size=0,
    query=period,
    aggs={"targets": {"filters": {"filters": targets}}},
)
buckets = resp["aggregations"]["targets"]["buckets"]
print("[3-2] " + pad("대상", 36) + "주문 수")
for name in targets:
    print(f"      {pad(name, 36)}{buckets[name]['doc_count']:>6}")

n = {name[0]: b["doc_count"] for name, b in buckets.items()}
print(
    f"      4번 = 3번 + 5번 + 6번: {n['4']} = {n['3']} + {n['5']} + {n['6']}"
    f" → {n['4'] == n['3'] + n['5'] + n['6']}"
)

es.close()
```

```bat
uv run labs/06_ecommerce_project/ex3_condition_counts.py
```

```text
공통 분석 기간: 2026-11-26 00:00 ~ 2026-12-10 00:00 (UTC, 끝 제외)

[3-1] 단계 조건                  주문 수
      1   공통 분석 기간          2058
      2   + 국가 US, GB, DE        825
      3   + 주문금액 100 이상      170
      4   + 고객 22 제외           160
      단계가 진행될수록 건수가 늘지 않는가: True
      CSV 저장: output/targets_3_1.csv, 160행 (마지막 단계 160건과 같은가: True)

[3-2] 대상                                주문 수
      1 금액 100 이상                        431
      2 수량 3 이상                          162
      3 금액 100 이상 그리고 수량 3 이상     112
      4 금액 100 이상 또는 수량 3 이상       481
      5 금액 100 이상, 수량 3 미만           319
      6 수량 3 이상, 금액 100 미만            50
      4번 = 3번 + 5번 + 6번: 481 = 112 + 319 + 50 → True
```

출력에 나온 `output/` 폴더는 스크립트가 있는 폴더 안의 `labs/06_ecommerce_project/output/`입니다. 저장소 맨 위 폴더가 아닙니다. 6-1, 6-2의 파일도 같은 곳에 생깁니다. 이 폴더는 저장소의 `.gitignore`에 들어 있어 Git에 기록되지 않습니다. 내보낸 파일에 고객 ID·이름·이메일 같은 고객 정보(샘플이라 가상 값)가 들어가기 때문입니다. 실습 코드를 내 저장소(1장의 `es-rag-practice` 등)로 옮겨 올릴 때도 그 저장소의 `.gitignore`에 `output/`을 적어 결과 파일을 올리지 않습니다. VS Code 왼쪽 탐색기에서 파일을 오른쪽 클릭하고 **Reveal in File Explorer**(macOS는 **Reveal in Finder**)를 누르면, 그 파일이 선택된 채로 폴더가 열립니다. 파일을 `utf-8-sig`로 저장했으므로 엑셀에서 열어도 한글 머리글이 깨지지 않습니다. CSV 앞부분은 다음과 같습니다.

```text
주문번호,고객 ID,국가,금액
550538,27,US,134.98
550921,13,US,121.98
551404,12,US,139.98
```

> [!NOTE]
> 「금액 100 이상」 431건에는 실제 금액이 99.98인 주문들이 들어 있습니다. `half_float`로 색인된 값이 100이기 때문입니다. 원본 값으로 다시 세는 방법은 9절과 직접 해보기 1번에서 다룹니다.

</details>

## 6. 연습문제 4 · 그룹별 지표와 순위

> 📘 개념 [C8. 그룹 순위 매기기](concept.md#c8-그룹-순위-매기기)

### 4-1. 평균 주문 금액 상위 국가 고르기

사용할 필드: 국가 `geoip.country_iso_code`, 금액 `taxful_total_price`.

공통 분석 기간에서 국가별 주문 건수, 주문 전체 금액 합계, 평균 주문 금액을 구합니다.

- 평균 주문 금액이 높은 순서로 최대 5개 국가를 출력합니다.
- 평균이 같으면 국가 코드 오름차순으로 정렬합니다.

| 국가 | 주문 건수 | 주문 금액 합계 | 평균 주문 금액 |
| --- | ---: | ---: | ---: |
| 실행 결과 | 실행 결과 | 실행 결과 | 실행 결과 |

국가별 집계 결과를 충분히 받아 상위 국가가 빠지지 않았는지 확인합니다.

### 4-2. 주문 건수 순위와 주문 금액 순위 비교

사용할 필드: 국가 `geoip.country_iso_code`, 금액 `taxful_total_price`.

같은 기간에서 국가별 주문 건수 상위 5개와 주문 금액 합계 상위 5개를 각각 구합니다. 동률은 국가 코드 오름차순으로 처리합니다.

두 목록을 비교해 공통 국가, 주문 건수 상위에만 있는 국가, 주문 금액 상위에만 있는 국가를 나눕니다. 한 행에 국가, 주문 건수, 주문 금액 합계, 두 순위를 적고, 상위 목록 밖의 순위는 빈칸으로 둡니다. 두 목록의 비교는 Python으로 합니다.

순위 차이가 나타난 국가의 평균 주문 금액을 확인합니다. 두 상위 목록이 같다면 순서 차이를 비교하고, 순서도 같으면 그 사실을 확인합니다.

<details>
<summary>4-1 풀이</summary>

```http Kibana
GET kibana_sample_data_ecommerce/_search
{
  "size": 0,
  "query": {
    "range": { "order_date": { "gte": "2026-11-26", "lt": "2026-12-10", "time_zone": "UTC" } }
  },
  "aggs": {
    "by_country": {
      "terms": {
        "field": "geoip.country_iso_code",
        "size": 100,
        "order": [
          { "avg_price": "desc" },
          { "_key": "asc" }
        ]
      },
      "aggs": {
        "sum_price": { "sum": { "field": "taxful_total_price" } },
        "avg_price": { "avg": { "field": "taxful_total_price" } }
      }
    }
  }
}
```

```text
"by_country": {
  "doc_count_error_upper_bound": 0,
  "sum_other_doc_count": 0,
  "buckets": [
    { "key": "MC", "doc_count": 64, "sum_price": { "value": 5608.71875 }, "avg_price": { "value": 87.63623046875 } },
    { "key": "SA", "doc_count": 126, "sum_price": { "value": 10526.875 }, "avg_price": { "value": 83.54662698412699 } },
    …
```

`size`를 넉넉히(100) 주어 국가 10개가 모두 왔고, `sum_other_doc_count`가 0이라 빠진 국가가 없습니다. 앞의 5개 국가가 답입니다.

| 국가 | 주문 건수 | 주문 금액 합계 | 평균 주문 금액 |
| --- | ---: | ---: | ---: |
| MC | 64 | 5,608.72 | 87.64 |
| SA | 126 | 10,526.88 | 83.55 |
| AE | 311 | 24,846.16 | 79.89 |
| TR | 108 | 8,374.80 | 77.54 |
| US | 553 | 42,331.64 | 76.55 |

</details>

<details>
<summary>4-2 풀이</summary>

4-1의 응답에 모든 국가의 건수와 합계가 있으므로, 요청을 한 번만 보내고 두 순위는 Python에서 정렬해 구합니다.

```python file=labs/06_ecommerce_project/ex4_country_rank.py
"""6장 연습문제 4-1, 4-2: 국가별 주문 건수·금액 합계·평균을 구하고, 두 가지 순위를 비교한다.

교재 저장소 폴더에서 실행:
    uv run labs/06_ecommerce_project/ex4_country_rank.py
"""

import os
import sys
import unicodedata
from datetime import date, timedelta
from urllib.parse import urlparse

from dotenv import load_dotenv
from elasticsearch import AuthenticationException, Elasticsearch
from elasticsearch import ConnectionError as ESConnectionError

INDEX = "kibana_sample_data_ecommerce"
TOP = 5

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


def rpad(text, width):
    """오른쪽 정렬. 한글은 화면에서 두 칸을 차지하므로 화면 너비로 센다."""
    shown = sum(2 if unicodedata.east_asian_width(ch) in "WF" else 1 for ch in text)
    return " " * max(width - shown, 0) + text


# 공통 분석 기간: 가장 이른 주문일(기준일) 00:00부터 14일 뒤 00:00까지 (UTC, 끝은 제외)
try:
    first = es.search(index=INDEX, size=0, aggs={"first": {"min": {"field": "order_date", "format": "yyyy-MM-dd"}}})
except AuthenticationException:
    sys.exit("인증 실패: .env의 ES_USERNAME, ES_PASSWORD를 확인하세요.")
except ESConnectionError:
    sys.exit(f"연결 실패: Elasticsearch가 켜져 있는지, 주소({os.environ['ES_URL']})가 맞는지 확인하세요.")
base = date.fromisoformat(first["aggregations"]["first"]["value_as_string"])
start, end = base.isoformat(), (base + timedelta(days=14)).isoformat()
period = {"range": {"order_date": {"gte": start, "lt": end, "time_zone": "UTC"}}}
print(f"공통 분석 기간: {start} 00:00 ~ {end} 00:00 (UTC, 끝 제외)\n")

# 국가 버킷을 모두 받는다 (size를 국가 수보다 넉넉히). 정렬: 평균 큰 순, 같으면 국가 코드 순
resp = es.search(
    index=INDEX,
    size=0,
    query=period,
    aggs={
        "by_country": {
            "terms": {
                "field": "geoip.country_iso_code",
                "size": 100,
                "order": [{"avg_price": "desc"}, {"_key": "asc"}],
            },
            "aggs": {
                "sum_price": {"sum": {"field": "taxful_total_price"}},
                "avg_price": {"avg": {"field": "taxful_total_price"}},
            },
        }
    },
)
agg = resp["aggregations"]["by_country"]
print(f"국가 버킷 {len(agg['buckets'])}개, "
      f"빠진 문서(sum_other_doc_count) {agg['sum_other_doc_count']}건 → "
      f"모든 국가를 받았는가: {agg['sum_other_doc_count'] == 0}")

rows = [
    {"country": b["key"], "count": b["doc_count"], "sum": b["sum_price"]["value"], "avg": b["avg_price"]["value"]}
    for b in agg["buckets"]
]

# ---- 4-1: 평균 주문금액 상위 5개 (Elasticsearch가 이미 정렬해 줌) ----
print("\n[4-1] 평균 주문금액 상위 국가")
print("  국가" + rpad("주문 건수", 10) + rpad("주문금액 합계", 15) + rpad("평균 주문금액", 15))
for r in rows[:TOP]:
    print(f"  {r['country']:<4} {r['count']:>9} {r['sum']:>14,.2f} {r['avg']:>14.2f}")

# ---- 4-2: 건수 순위와 금액 순위 (Python으로 정렬·비교) ----
by_count = sorted(rows, key=lambda r: (-r["count"], r["country"]))[:TOP]  # 건수 큰 순, 같으면 국가 코드 순
by_sum = sorted(rows, key=lambda r: (-r["sum"], r["country"]))[:TOP]      # 금액 큰 순, 같으면 국가 코드 순
rank_count = {r["country"]: i for i, r in enumerate(by_count, 1)}
rank_sum = {r["country"]: i for i, r in enumerate(by_sum, 1)}

print("\n[4-2] 국가" + rpad("주문 건수", 10) + rpad("주문금액 합계", 15) + rpad("건수 순위", 10) + rpad("금액 순위", 10) + rpad("평균 주문금액", 15))
listed = sorted(set(rank_count) | set(rank_sum), key=lambda c: (rank_count.get(c, 99), rank_sum.get(c, 99), c))
info = {r["country"]: r for r in rows}
for c in listed:
    r = info[c]
    print(
        f"      {c:<4} {r['count']:>9} {r['sum']:>14,.2f} {str(rank_count.get(c, '')):>9}"
        f" {str(rank_sum.get(c, '')):>9} {r['avg']:>14.2f}"
    )

both = set(rank_count) & set(rank_sum)
print(f"\n  공통 국가: {sorted(both)}")
print(f"  건수 상위에만: {sorted(set(rank_count) - both)}")
print(f"  금액 상위에만: {sorted(set(rank_sum) - both)}")
if set(rank_count) == set(rank_sum):
    same_order = [r["country"] for r in by_count] == [r["country"] for r in by_sum]
    print(f"  두 목록의 국가가 같습니다. 순서도 같은가: {same_order}")
moved = [c for c in both if rank_count[c] != rank_sum[c]]
print(f"  순위가 다른 국가: {sorted(moved, key=lambda c: rank_count[c])}")

es.close()
```

```bat
uv run labs/06_ecommerce_project/ex4_country_rank.py
```

```text
공통 분석 기간: 2026-11-26 00:00 ~ 2026-12-10 00:00 (UTC, 끝 제외)

국가 버킷 10개, 빠진 문서(sum_other_doc_count) 0건 → 모든 국가를 받았는가: True

[4-1] 평균 주문금액 상위 국가
  국가 주문 건수  주문금액 합계  평균 주문금액
  MC          64       5,608.72          87.64
  SA         126      10,526.88          83.55
  AE         311      24,846.16          79.89
  TR         108       8,374.80          77.54
  US         553      42,331.64          76.55

[4-2] 국가 주문 건수  주문금액 합계 건수 순위 금액 순위  평균 주문금액
      US         553      42,331.64         1         1          76.55
      AE         311      24,846.16         2         2          79.89
      GB         272      18,167.61         3         3          66.79
      EG         198      15,153.32         4         4          76.53
      MA         180      11,308.08         5                    62.82
      FR         169      11,839.55                   5          70.06

  공통 국가: ['AE', 'EG', 'GB', 'US']
  건수 상위에만: ['MA']
  금액 상위에만: ['FR']
  순위가 다른 국가: []
```

모로코(MA)는 주문이 180건으로 프랑스(169건)보다 많지만 평균 주문 금액이 62.82로 낮아, 금액 합계(11,308)는 프랑스(11,840)보다 적습니다. 그래서 건수 순위에만 듭니다. 공통 국가 네 곳은 두 순위가 같습니다.

</details>

## 7. 연습문제 5-1 · 일별 실적 비교와 대시보드

> 📘 개념 [C9. 날짜별 집계 — date_histogram](concept.md#c9-날짜별-집계--date_histogram) · [C10. Kibana 대시보드와 Lens](concept.md#c10-kibana-대시보드와-lens)

사용할 필드: 주문일 `order_date`, 금액 `taxful_total_price`, 국가 `geoip.country_iso_code`.

기간 A와 기간 B의 일별 주문 건수와 주문 금액 합계를 구합니다. UTC 기준으로 계산하고, 주문이 없는 날도 날짜, 주문 수 0, 금액 0으로 출력합니다.

기간마다 총주문 수, 총주문 금액, 일평균 주문 금액을 계산합니다. 일평균의 분모는 주문이 있었던 날 수가 아니라 기간 전체인 7일입니다.

일별 금액을 더한 값과 기간 전체 금액을 비교해 검증합니다. 기간 A 대비 B의 금액 증감액과 증감률도 계산합니다. A의 금액이 0이면 증감률을 계산할 수 없다고 표시합니다.

Kibana에서 `주문 분석`이라는 대시보드를 만들고 다음 내용을 표시합니다. 샘플에 들어 있는 완성 대시보드 대신 새 대시보드를 만듭니다.

| 표시할 내용 | 차트 종류 | 설정 |
| --- | --- | --- |
| 전체 현황 | Metric (숫자 지표) 3개 | 주문 건수, 주문 금액 합계, 평균 주문 금액을 각각 표시 |
| 일별 추이 | Line (꺾은선 차트) | 가로축은 `order_date`의 1일 간격, 세로축은 `taxful_total_price`의 합계 |
| 국가별 비교 | Bar (가로 막대 차트) | 세로축은 `geoip.country_iso_code`, 가로축은 `taxful_total_price`의 합계. 금액이 큰 국가부터 위에 표시 |

시간 필드는 `order_date`를 쓰고, 날짜 범위는 공통 분석 기간으로 정합니다. 일별 차트의 날짜 구분은 쿼리와 같은 UTC 기준으로 맞춥니다. 차트마다 제목에 무엇을 세거나 더한 값인지 적습니다.

대시보드의 주문 건수와 주문 금액 합계가 같은 기간의 쿼리 결과와 같은지 확인합니다.

<details>
<summary>5-1 풀이 — 쿼리</summary>

기간 A의 요청입니다. 기간 B는 날짜만 바꿉니다(`2026-12-03` 이상 `2026-12-10` 미만, `extended_bounds`의 범위는 `2026-12-03`~`2026-12-09`).

```http Kibana
GET kibana_sample_data_ecommerce/_search
{
  "size": 0,
  "query": {
    "range": { "order_date": { "gte": "2026-11-26", "lt": "2026-12-03", "time_zone": "UTC" } }
  },
  "aggs": {
    "per_day": {
      "date_histogram": {
        "field": "order_date",
        "calendar_interval": "day",
        "time_zone": "UTC",
        "format": "yyyy-MM-dd",
        "min_doc_count": 0,
        "extended_bounds": {
          "min": "2026-11-26",
          "max": "2026-12-02"
        }
      },
      "aggs": {
        "amount": { "sum": { "field": "taxful_total_price" } }
      }
    },
    "total_amount": { "sum": { "field": "taxful_total_price" } }
  }
}
```

```text
"per_day": {
  "buckets": [
    { "key_as_string": "2026-11-26", "key": 1795651200000, "doc_count": 146, "amount": { "value": 10578.53125 } },
    { "key_as_string": "2026-11-27", "key": 1795737600000, "doc_count": 153, "amount": { "value": 10448 } },
    …
  ]
},
"total_amount": { "value": 75198.19921875 }
```

`extended_bounds`의 `max`는 **마지막 날짜**(12-02)입니다. 쿼리의 `lt`(12-03)와 헷갈리지 않도록 합니다. Python으로 두 기간을 계산하고 검증합니다. 5-2도 같은 파일에서 계산합니다.

```python file=labs/06_ecommerce_project/ex5_daily_compare.py
"""6장 연습문제 5-1, 5-2: 일별 주문 건수·금액을 기간 A와 B로 비교하고, 미국 주문의 금액과 비중 변화를 본다.

교재 저장소 폴더에서 실행:
    uv run labs/06_ecommerce_project/ex5_daily_compare.py
"""

import os
import sys
from datetime import date, timedelta
from urllib.parse import urlparse

from dotenv import load_dotenv
from elasticsearch import AuthenticationException, Elasticsearch
from elasticsearch import ConnectionError as ESConnectionError

INDEX = "kibana_sample_data_ecommerce"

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

# 기준일 = 가장 이른 주문일 (UTC)
try:
    first = es.search(index=INDEX, size=0, aggs={"first": {"min": {"field": "order_date", "format": "yyyy-MM-dd"}}})
except AuthenticationException:
    sys.exit("인증 실패: .env의 ES_USERNAME, ES_PASSWORD를 확인하세요.")
except ESConnectionError:
    sys.exit(f"연결 실패: Elasticsearch가 켜져 있는지, 주소({os.environ['ES_URL']})가 맞는지 확인하세요.")
base = date.fromisoformat(first["aggregations"]["first"]["value_as_string"])


def daily(start, days, extra_aggs=None):
    """start부터 days일 동안의 일별 버킷과 기간 전체 합계를 돌려준다. 주문이 없는 날도 0으로 나온다."""
    end = start + timedelta(days=days)
    sub = {"amount": {"sum": {"field": "taxful_total_price"}}}
    sub.update(extra_aggs or {})
    resp = es.search(
        index=INDEX,
        size=0,
        query={"range": {"order_date": {"gte": start.isoformat(), "lt": end.isoformat(), "time_zone": "UTC"}}},
        aggs={
            "per_day": {
                "date_histogram": {
                    "field": "order_date",
                    "calendar_interval": "day",
                    "time_zone": "UTC",
                    "format": "yyyy-MM-dd",
                    "min_doc_count": 0,  # 주문이 없는 날도 버킷을 만든다
                    "extended_bounds": {  # 처음·끝 날짜에 주문이 없어도 그날까지 버킷을 만든다
                        "min": start.isoformat(),
                        "max": (end - timedelta(days=1)).isoformat(),
                    },
                },
                "aggs": sub,
            },
            "total_amount": {"sum": {"field": "taxful_total_price"}},
        },
    )
    return resp["hits"]["total"]["value"], resp["aggregations"]


# ---- 5-1: 기간 A(기준일부터 7일)와 기간 B(그다음 7일) ----
summary = {}
for name, start in [("A", base), ("B", base + timedelta(days=7))]:
    total_orders, agg = daily(start, 7)
    buckets = agg["per_day"]["buckets"]
    total_amount = agg["total_amount"]["value"]
    print(f"[5-1] 기간 {name}: {start} ~ {start + timedelta(days=7)} (끝 제외)")
    print("  날짜         주문 수    주문금액")
    for b in buckets:
        print(f"  {b['key_as_string']}  {b['doc_count']:>8} {b['amount']['value']:>11,.2f}")
    day_sum = sum(b["amount"]["value"] for b in buckets)
    print(f"  총주문 {total_orders}건, 총주문금액 {total_amount:,.2f}, 일평균 {total_amount / 7:,.2f} (7일로 나눔)")
    print(f"  검증: 버킷 {len(buckets)}개, 일별 합 {day_sum:,.2f} = 기간 합 {total_amount:,.2f} → {abs(day_sum - total_amount) < 0.01}\n")
    summary[name] = total_amount

diff = summary["B"] - summary["A"]
rate = f"{diff / summary['A'] * 100:+.2f}%" if summary["A"] else "계산할 수 없음 (A의 금액이 0)"
print(f"  A 대비 B 금액 증감: {diff:+,.2f}, 증감률: {rate}\n")

# ---- 5-2: 14일 동안 전체 금액과 미국 금액, 미국 비중 ----
us_aggs = {"us": {"filter": {"term": {"geoip.country_iso_code": "US"}}, "aggs": {"amount": {"sum": {"field": "taxful_total_price"}}}}}
_, agg = daily(base, 14, us_aggs)

print("[5-2] 날짜         전체 금액   미국 금액   미국 비중  미국 증감액   비중 증감")
prev = None
found = []
for b in agg["per_day"]["buckets"]:
    total = b["amount"]["value"]
    us = b["us"]["amount"]["value"]
    share = us / total * 100 if total else None  # 전체가 0이면 비중은 빈칸
    us_change = share_change = None
    if prev is not None:  # 첫날은 전일 비교 값을 비운다
        us_change = us - prev["us"]
        if share is not None and prev["share"] is not None:
            share_change = share - prev["share"]
    if us_change is not None and share_change is not None and us_change < 0 and share_change > 0:
        found.append(b["key_as_string"])

    def show(value, fmt, unit, width):
        """값이 없으면 빈칸, 있으면 단위를 붙여 오른쪽 정렬한다."""
        return " " * width if value is None else f"{format(value, fmt)}{unit}".rjust(width)

    print(
        f"      {b['key_as_string']} {total:>11,.2f} {us:>11,.2f} {show(share, '.2f', '%', 10)}"
        f" {show(us_change, '+,.2f', '', 12)} {show(share_change, '+.2f', '%p', 10)}"
    )
    prev = {"us": us, "share": share}

print(f"\n  미국 금액은 줄었는데 비중은 늘어난 날: {len(found)}건 {found}")

es.close()
```

```bat
uv run labs/06_ecommerce_project/ex5_daily_compare.py
```

```text
[5-1] 기간 A: 2026-11-26 ~ 2026-12-03 (끝 제외)
  날짜         주문 수    주문금액
  2026-11-26       146   10,578.53
  2026-11-27       153   10,448.00
  2026-11-28       143   10,283.48
  2026-11-29       140   10,145.52
  2026-11-30       139   12,012.61
  2026-12-01       157   11,009.46
  2026-12-02       145   10,720.59
  총주문 1023건, 총주문금액 75,198.20, 일평균 10,742.60 (7일로 나눔)
  검증: 버킷 7개, 일별 합 75,198.20 = 기간 합 75,198.20 → True

[5-1] 기간 B: 2026-12-03 ~ 2026-12-10 (끝 제외)
  날짜         주문 수    주문금액
  2026-12-03       152   11,185.37
  2026-12-04       163   13,560.14
  2026-12-05       141    9,884.78
  2026-12-06       151   11,075.66
  2026-12-07       143   10,323.85
  2026-12-08       143   10,369.55
  2026-12-09       142   11,711.89
  총주문 1035건, 총주문금액 78,111.23, 일평균 11,158.75 (7일로 나눔)
  검증: 버킷 7개, 일별 합 78,111.23 = 기간 합 78,111.23 → True

  A 대비 B 금액 증감: +2,913.04, 증감률: +3.87%
```

이 데이터에는 주문이 없는 날이 없어 0건 행이 나오지 않지만, `min_doc_count`와 `extended_bounds` 덕분에 그런 날이 있어도 7개 버킷이 모두 나옵니다.

</details>

### 대시보드 만들기

아래 순서와 그림은 Kibana 8.19 기준입니다. 그림의 주황색 테두리가 누르거나 입력할 곳입니다.

#### ① 시간대를 UTC로 맞추기

Kibana는 기본으로 브라우저의 시간대(한국은 UTC+9)로 날짜를 나눕니다. 쿼리와 같은 숫자를 보려면 먼저 바꿉니다(개념 C10).

1. **☰ → Management → Stack Management**를 엽니다.
2. 왼쪽 메뉴 아래쪽 **Kibana** 묶음의 **Advanced Settings**를 누릅니다.
3. 오른쪽 위 검색 칸에 `dateFormat:tz`를 입력합니다. 아래에 **Time zone** 항목 하나만 남습니다.
4. **Time zone**의 값 상자(처음에는 `Browser`)를 눌러 `UTC`를 고릅니다. 목록이 길므로, 목록을 연 채 키보드로 `UTC`를 빠르게 치면 그 항목으로 갑니다.
5. 화면 아래에 검은 막대(**1 unsaved setting**)가 나타납니다. 오른쪽의 **Save changes**를 누릅니다.

![Advanced Settings — 검색어 dateFormat:tz, Time zone을 UTC로 바꾸고 Save changes](images/advanced-settings-timezone.png)

6. 오른쪽 아래에 「One or more settings require you to reload the page to take effect.」 안내가 뜹니다. **Reload page**를 눌러 페이지를 새로 고칩니다.

![저장 뒤 나오는 안내 — Reload page](images/advanced-settings-reload.png "75%")

새로 고친 뒤에도 **Time zone**이 `UTC`이고 그 아래에 `Default: Browser`가 보이면 바뀐 것입니다.

#### ② 새 대시보드와 기간

1. **☰ → Analytics → Dashboards**를 엽니다. 목록에 샘플의 `[eCommerce] Revenue Dashboard`가 있지만 쓰지 않습니다.
2. 오른쪽 위 **Create dashboard**를 누릅니다. 빈 대시보드가 편집 상태(**Editing New Dashboard**)로 열립니다.
3. 오른쪽 위 시간 선택기의 `Last 15 minutes` 글자를 누릅니다. 시작과 끝 두 칸으로 나뉘고, 시작 칸의 창이 열립니다.
4. 창 위쪽의 **Absolute** 탭을 누릅니다. 맨 아래 **Start date** 칸의 내용을 지우고 자기 기준일의 00:00을 입력한 뒤 `Enter`를 누릅니다. 교재의 기준일이면 `Nov 26, 2026 @ 00:00:00.000`입니다.
5. 오른쪽 끝 칸(`now`)을 누르고, 같은 방법으로 **Absolute** 탭의 **End date** 칸에 기준일 + 13일의 `23:59:59.999`를 넣고 `Enter`를 누릅니다. 교재에서는 `Dec 9, 2026 @ 23:59:59.999`입니다.
6. 맨 오른쪽 버튼이 **Update**로 바뀌어 있습니다. 눌러서 기간을 적용합니다. 적용되면 버튼 이름이 다시 **Refresh**가 됩니다.

![시간 선택기 — 시작·끝 칸, Absolute 탭, End date 입력, Update](images/time-picker-absolute.png "55%")

> [!IMPORTANT]
> 시간 선택기의 끝 시각은 **포함**됩니다. 끝을 `Dec 10, 2026 @ 00:00:00.000`으로 두면 그 시각의 주문까지 들어갑니다. 쿼리의 「12-10 미만」과 맞추려면 전날 `23:59:59.999`로 둡니다.

#### ③ 전체 현황 — Metric 3개

1. 왼쪽 위 **Create visualization**을 누르면 Lens 편집기가 열립니다.
2. 왼쪽 위 **Data view**가 `Kibana Sample Data eCommerce`인지 확인합니다. 다른 이름이면 눌러서 목록에서 `Kibana Sample Data eCommerce`를 고릅니다.
3. 오른쪽 위의 차트 종류 상자(처음에는 **Bar**)를 눌러 목록에서 **Metric**을 고릅니다.

![Lens 편집기 — 왼쪽 위 Data view, 오른쪽 위 차트 종류 목록의 Metric](images/lens-data-view-chart-type.png)

4. 오른쪽 **Primary metric** 아래의 **Add or drag-and-drop a field**를 누릅니다. 오른쪽에 설정 창이 열립니다.
5. **Functions**에서 **Count**를 누르고, 아래 **Appearance**의 **Name**을 `주문 건수`로 바꿉니다. 가운데 미리 보기에 `2,058`이 나옵니다.
6. 설정 창 아래의 **Close**를 누르고, 오른쪽 위 **Save and return**을 눌러 대시보드로 돌아옵니다.

![Primary metric 설정 — Count, Name, 오른쪽 위 Save and return](images/lens-metric-count.png "70%")

7. 같은 방법으로 Metric을 두 개 더 만듭니다. 함수를 누른 뒤 그 아래 **Field** 상자에서 `taxful_total_price`를 고릅니다.
   - 함수 **Sum**, 필드 `taxful_total_price`, 이름 `주문금액 합계`
   - 함수 **Average**, 필드 `taxful_total_price`, 이름 `평균 주문금액`
8. 패널 제목을 붙입니다. 패널에 마우스를 올리면 패널 오른쪽 위에 작은 아이콘 네 개가 나타납니다. 톱니바퀴(**Settings**)를 누르면 오른쪽에 **Settings** 창이 열립니다. **Title**에 제목을 적고 **Apply**를 누릅니다. 세 패널의 제목은 `주문 건수 (Count)`, `주문금액 합계 (Sum of taxful_total_price)`, `평균 주문금액 (Average of taxful_total_price)`입니다.

![패널 제목 붙이기 — 톱니바퀴(Settings)를 누르고 Title을 적은 뒤 Apply](images/dashboard-panel-settings.png "80%")

#### ④ 일별 추이 — Line

1. **Create visualization**을 누르고, 오른쪽 위 차트 종류 상자에서 **Line**을 고릅니다.
2. **Horizontal axis** 아래 칸을 눌러 함수 **Date histogram**을 고르고, **Field**에서 `order_date`를 고릅니다.
3. **Minimum interval** 상자(처음에는 `Auto (12h)`처럼 Auto로 되어 있습니다)를 눌러 **Day**를 고르고 **Close**를 누릅니다. Auto로 두면 12시간처럼 하루보다 잘게 나뉘어 쿼리의 일별 값과 비교할 수 없습니다.

![Horizontal axis 설정 — Date histogram, order_date, Minimum interval을 Day로](images/lens-line-interval-day.png "40%")

4. **Vertical axis** 아래 칸을 눌러 함수 **Sum**, 필드 `taxful_total_price`를 고르고 **Close**를 누릅니다. 가운데에 11월 26일부터 12월 9일까지 점 14개짜리 꺾은선이 그려집니다.
5. **Save and return** 뒤 패널 제목을 `일별 주문금액 합계 (Sum of taxful_total_price, 1일 간격, UTC)`로 정합니다.

#### ⑤ 국가별 비교 — 가로 막대

Kibana 8.19의 차트 종류 목록에는 가로 막대가 따로 없습니다. **Bar**를 고른 뒤 막대 방향을 가로(**Horizontal**)로 바꿉니다.

1. **Create visualization**을 누릅니다. 차트 종류는 처음부터 **Bar**이므로 그대로 둡니다.
2. 가운데 차트 위 도구 막대의 맨 왼쪽 붓 모양 아이콘(**Appearance**)을 누르고, **Bar orientation**을 **Horizontal**로 바꿉니다. 오른쪽 칸 이름이 **Vertical axis**(위)·**Horizontal axis**(아래) 순서로 바뀝니다.

![막대 방향 — Appearance에서 Bar orientation을 Horizontal로](images/lens-bar-orientation.png)

3. **Vertical axis** 아래 칸을 눌러 함수 **Top values**, 필드 `geoip.country_iso_code`를 고릅니다. **Number of values**는 기본이 `5`이므로 `10`으로 바꿔 모든 국가가 보이게 합니다(이 기간의 국가는 10개입니다). **Close**를 누릅니다.
4. **Horizontal axis** 아래 칸을 눌러 함수 **Sum**, 필드 `taxful_total_price`를 고르고 **Close**를 누릅니다.
5. **Vertical axis**의 칸(`Top 10 values of geoip.country_iso_code`)을 다시 눌러 **Rank by**가 `Sum of taxful_total_price`, **Rank direction**이 **Descending**인지 확인합니다. 3단계에서는 금액이 아직 없어 `Alphabetical`로 보이지만, 4단계에서 Sum을 넣으면 금액 순으로 바뀝니다.

![Vertical axis 설정 — Top values, 국가 필드, 10개, 금액 합계 내림차순](images/lens-bar-top-values.png)

6. 금액이 큰 국가(US)가 맨 위에 오는지 확인하고 **Close** → **Save and return**을 누릅니다. 패널 제목은 `국가별 주문금액 합계 (Sum of taxful_total_price)`로 정합니다.

#### ⑥ 저장

오른쪽 위 **Save**를 누릅니다. **Save as new dashboard** 창의 **Title**에 `주문 분석`을 적고 **Save**를 누릅니다. 같은 창의 **Store time with dashboard**를 켜 두면 다음에 대시보드를 열 때 지금 정한 기간도 함께 열립니다.

저장한 뒤에도 편집 상태가 이어집니다. 오른쪽 위 **Switch to view mode**를 누르면 보기 화면이 됩니다. 편집 상태에서는 패널 오른쪽 아래 모서리를 끌어 크기를, 패널 왼쪽 위에 나타나는 ✥ 손잡이를 끌어 위치를 바꿀 수 있습니다. 아래 그림은 Metric 세 개를 한 줄에 놓고 높이를 줄인 뒤 다시 **Save**한 모습입니다.

![완성된 「주문 분석」 대시보드 — 공통 분석 기간, 시간대 UTC](images/dashboard-complete.png)

#### ⑦ 쿼리 결과와 비교

시간 범위가 공통 분석 기간(14일)일 때 대시보드에 나와야 하는 값입니다.

| 지표 | 쿼리 결과 |
| --- | ---: |
| 주문 건수 | 2,058 |
| 주문금액 합계 | 153,309.43 |
| 평균 주문금액 | 74.49 |
| 일별 차트 첫날(11-26) 합계 | 10,578.53 |
| 국가별 막대 맨 위 | US 42,331.64 |

샘플 데이터 뷰가 금액 필드에 통화 형식을 정해 두어 금액 앞에 `$`가 붙습니다. 꺾은선의 점이나 막대에 마우스를 올리면 그 값이 나옵니다(첫날 점은 `$10,578.53`, US 막대는 `$42,331.64`).

## 8. 연습문제 5-2 · 금액 변화와 비중 변화 구분하기

> 📘 개념 [C9. 날짜별 집계 — date_histogram](concept.md#c9-날짜별-집계--date_histogram) · [C10. Kibana 대시보드와 Lens](concept.md#c10-kibana-대시보드와-lens)

사용할 필드: 주문일 `order_date`, 금액 `taxful_total_price`, 국가 `geoip.country_iso_code`.

공통 분석 기간에서 미국(`US`)의 일별 주문 금액과 전체 국가의 일별 주문 금액을 구하고, 미국의 전체 대비 비중을 계산합니다.

| 날짜 | 전체 금액 | 미국 금액 | 미국 비중 | 미국 금액 전일 대비 증감액 | 비중 전일 대비 증감(%p) |
| --- | ---: | ---: | ---: | ---: | ---: |
| 실행 결과 | 실행 결과 | 실행 결과 | 실행 결과 | 실행 결과 | 실행 결과 |

미국의 금액은 전날보다 줄었지만 비중은 늘어난 날을 찾습니다. 그런 날이 없으면 0건이라고 적습니다. 첫날의 전일 비교 값과 전체 금액이 0인 날의 비중은 빈칸으로 둡니다.

그런 현상이 가능한 이유를 전체 금액과 국가 금액의 관계로 설명합니다.

5-1에서 만든 대시보드로 다음을 확인합니다.

1. 날짜 범위를 기간 A와 기간 B로 각각 바꿉니다. 전체 주문 금액이 앞서 계산한 기간별 합계와 같은지 확인합니다.
2. 날짜 범위를 공통 분석 기간으로 되돌리고 국가 코드가 `US`인 주문만 보이도록 필터를 겁니다. 전체 현황의 숫자와 일별 차트가 미국의 값으로 바뀌는지 확인합니다.
3. 같은 날짜와 국가 조건으로 쿼리를 실행해, 대시보드의 주문 건수와 주문 금액 합계를 쿼리 결과와 비교합니다.
4. 국가 필터를 풀고 전체 국가의 값으로 돌아오는지 확인합니다.

<details>
<summary>5-2 풀이</summary>

날짜 버킷 안에 전체 합계(`amount`)와, 미국만 거른 `filter` 집계(`us`) 안의 합계를 함께 둡니다.

```http Kibana
GET kibana_sample_data_ecommerce/_search
{
  "size": 0,
  "query": {
    "range": { "order_date": { "gte": "2026-11-26", "lt": "2026-12-10", "time_zone": "UTC" } }
  },
  "aggs": {
    "per_day": {
      "date_histogram": {
        "field": "order_date",
        "calendar_interval": "day",
        "time_zone": "UTC",
        "format": "yyyy-MM-dd",
        "min_doc_count": 0,
        "extended_bounds": { "min": "2026-11-26", "max": "2026-12-09" }
      },
      "aggs": {
        "amount": { "sum": { "field": "taxful_total_price" } },
        "us": {
          "filter": { "term": { "geoip.country_iso_code": "US" } },
          "aggs": {
            "amount": { "sum": { "field": "taxful_total_price" } }
          }
        }
      }
    }
  }
}
```

```text
{ "key_as_string": "2026-11-26", "doc_count": 146, "us": { "doc_count": 36, "amount": { "value": 2786.25 } }, "amount": { "value": 10578.53125 } },
…
```

비중과 전일 대비 증감은 `ex5_daily_compare.py`(7절)의 뒷부분이 계산합니다.

```text
[5-2] 날짜         전체 금액   미국 금액   미국 비중  미국 증감액   비중 증감
      2026-11-26   10,578.53    2,786.25     26.34%
      2026-11-27   10,448.00    3,389.03     32.44%      +602.78    +6.10%p
      2026-11-28   10,283.48    2,478.38     24.10%      -910.66    -8.34%p
      2026-11-29   10,145.52    3,121.30     30.77%      +642.93    +6.66%p
      2026-11-30   12,012.61    2,605.27     21.69%      -516.04    -9.08%p
      2026-12-01   11,009.46    3,349.43     30.42%      +744.16    +8.74%p
      2026-12-02   10,720.59    1,812.53     16.91%    -1,536.89   -13.52%p
      2026-12-03   11,185.37    3,658.47     32.71%    +1,845.94   +15.80%p
      2026-12-04   13,560.14    3,413.12     25.17%      -245.34    -7.54%p
      2026-12-05    9,884.78    2,569.50     25.99%      -843.62    +0.82%p
      2026-12-06   11,075.66    3,377.12     30.49%      +807.62    +4.50%p
      2026-12-07   10,323.85    2,643.47     25.61%      -733.66    -4.89%p
      2026-12-08   10,369.55    3,374.31     32.54%      +730.84    +6.94%p
      2026-12-09   11,711.89    3,753.45     32.05%      +379.14    -0.49%p

  미국 금액은 줄었는데 비중은 늘어난 날: 1건 ['2026-12-05']
```

12월 5일에 미국 금액은 3,413.12에서 2,569.50으로 **24.7%** 줄었지만, 전체 금액은 13,560.14에서 9,884.78로 **27.1%** 줄었습니다. 분모(전체)가 분자(미국)보다 더 큰 비율로 줄어 비중은 25.17%에서 25.99%로 0.82%p 올랐습니다. 비중이 올랐다고 그 나라의 매출이 늘었다고 볼 수 없는 이유입니다.

#### 대시보드로 확인하기

1. 시간 선택기를 기간 A(`Nov 26, 2026 @ 00:00:00.000`부터 `Dec 2, 2026 @ 23:59:59.999`까지)로 바꾸면 주문금액 합계가 75,198.20이어야 합니다(화면에는 끝자리 0을 빼고 `$75,198.2`). 기간 B(`Dec 3, 2026 @ 00:00:00.000`부터 `Dec 9, 2026 @ 23:59:59.999`까지)로 바꾸면 78,111.23이어야 합니다.
2. 공통 분석 기간으로 되돌리고 미국만 거릅니다. 방법은 두 가지이고, 어느 쪽이든 결과는 같습니다.
   - 위쪽 검색 막대(`Filter your data using KQL syntax`)에 `geoip.country_iso_code : "US"`를 입력하고 `Enter`를 누릅니다. KQL(Kibana Query Language)은 Kibana 검색 막대에 쓰는 짧은 검색 문법으로, 7장에서 자세히 봅니다.
   - 검색 막대 왼쪽의 **+** 버튼(**Add filter**)을 누릅니다. 첫 칸(필드)에 `geoip.country_iso_code`, 둘째 칸(연산자)에 **is**, 셋째 칸(값)에 `US`를 고르고 **Add filter**를 누릅니다. 검색 막대 아래에 `geoip.country_iso_code: US` 필터가 생깁니다.

![Add filter 창 — 필드, is, US를 고르고 Add filter](images/dashboard-add-filter.png)

3. 주문 건수 553, 주문금액 합계 42,331.64가 되어야 합니다. 일별 차트도 미국 금액으로 바뀌어 첫날 점이 `$2,786.25`가 되고, 국가별 막대는 US 하나만 남습니다.

![US 필터를 건 「주문 분석」 대시보드 — 553건, 42,331.64](images/dashboard-us-filter.png)

같은 조건을 쿼리로 확인합니다.

```http Kibana
GET kibana_sample_data_ecommerce/_search
{
  "size": 0,
  "track_total_hits": true,
  "query": {
    "bool": {
      "filter": [
        { "range": { "order_date": { "gte": "2026-11-26", "lt": "2026-12-10", "time_zone": "UTC" } } },
        { "term": { "geoip.country_iso_code": "US" } }
      ]
    }
  },
  "aggs": {
    "amount": { "sum": { "field": "taxful_total_price" } }
  }
}
```

`hits.total.value`는 553, `amount`는 42331.63671875입니다.

4. 필터 오른쪽의 ✕를 누르거나(검색 막대에 적었다면 비우고 `Enter`) 조건을 풀면 2,058건, 153,309.43으로 돌아옵니다.

</details>

## 9. 연습문제 6-1 · 주문 전체를 나눠 가져와 검증하기

> 📘 개념 [C6. 많은 결과를 나눠 가져오기 — PIT와 search_after](concept.md#c6-많은-결과를-나눠-가져오기--pit와-search_after) · [C11. 결과 검증 — 색인된 값과 원본 값](concept.md#c11-결과-검증--색인된-값과-원본-값)

사용할 필드: 국가 `geoip.country_iso_code`, 주문번호 `order_id`, 금액 `taxful_total_price`.

공통 분석 기간에서 국가 코드가 `US`인 주문 **전체**를 여러 페이지로 나눠 조회합니다. 한 번의 요청으로 가져오는 문서는 최대 100건입니다.

1. Kibana Dev Tools에서 페이지를 나눠 조회하고, 다음 페이지를 가져오는 요청을 확인합니다.
2. Python에서 같은 조회를 반복해 전체 주문을 `orders.jsonl`로 저장합니다. 원본 문서의 필드를 그대로 두고 한 줄에 주문 하나를 기록한 뒤, 파일을 다시 읽어 검증합니다.

Python으로 파일에서 다음 값을 계산하고, Dev Tools에서 같은 조건으로 얻은 집계 결과와 비교합니다.

| 검증 항목 | Elasticsearch 집계 결과 | Python으로 파일에서 계산한 값 |
| --- | ---: | ---: |
| 주문 건수 | 실행 결과 | 실행 결과 |
| 주문 금액 합계 | 실행 결과 | 실행 결과 |

고유 주문번호 수와 중복 주문번호도 따로 출력합니다. 금액 비교에는 절대 오차 `0.01` 이하를 허용합니다. 추출 도중 원본이 바뀌는 상황에서도 일관된 결과를 얻는 방법을 설명합니다.

사용한 페이지 처리 방법과 정렬 기준을 확인합니다. 데이터가 100건 이하이면 페이지 크기를 10건으로 줄여 여러 페이지를 처리합니다.

<details>
<summary>6-1 풀이 — Dev Tools</summary>

#### PIT 열기

지금 시점의 데이터를 5분 동안 고정합니다. Dev Tools에서는 PIT id와 `sort` 값을 손으로 복사해 넣느라 요청 사이가 길어지므로, Python 코드(1분)보다 넉넉하게 잡습니다. 요청을 보낼 때마다 다시 5분으로 늘어납니다.

```http Kibana
POST kibana_sample_data_ecommerce/_pit?keep_alive=5m
```

```text
{
  "id": "iM-bBAEca2liYW5hX3NhbXBsZV9kYXRhX2Vjb21tZXJjZRZuaWFi…(길게 이어짐)…AA==",
  …
}
```

#### 첫 페이지

경로에 인덱스 이름을 쓰지 않고, `pit.id`에 PIT를 열 때 받은 `id`를 붙여 넣습니다.

```http Kibana
GET _search
{
  "size": 100,
  "pit": {
    "id": "여기에 PIT id를 붙여 넣기",
    "keep_alive": "5m"
  },
  "query": {
    "bool": {
      "filter": [
        { "range": { "order_date": { "gte": "2026-11-26", "lt": "2026-12-10", "time_zone": "UTC" } } },
        { "term": { "geoip.country_iso_code": "US" } }
      ]
    }
  },
  "sort": [
    { "order_id": "asc" }
  ],
  "_source": ["order_id", "taxful_total_price"]
}
```

```text
"hits": {
  "total": { "value": 553, "relation": "eq" },
  "hits": [
    { …, "_source": { "order_id": 550405, "taxful_total_price": 71.98 }, "sort": [ "550405", 58 ] },
    …
    { …, "_source": { "order_id": 554533, "taxful_total_price": 57.98 }, "sort": [ "554533", 1392 ] }
  ]
}
```

#### 다음 페이지

첫 페이지 요청을 그대로 두고, `"sort"` 아래에 마지막 문서(응답 맨 아래, 100번째 문서)의 `sort` 값을 통째로 넣은 `search_after` 한 줄만 더해 다시 보냅니다.

```http Kibana
  "sort": [
    { "order_id": "asc" }
  ],
  "search_after": ["554533", 1392],
```

둘째 페이지는 `554556`부터 시작합니다. `sort` 배열의 두 번째 숫자는 PIT가 자동으로 붙인 동점 처리 값입니다(개념 C6). 이 숫자는 컴퓨터마다 다를 수 있으니, 교재의 값이 아니라 **자기 응답의** 마지막 `sort` 값을 복사해 넣습니다. 응답 맨 위의 `pit_id`가 처음 받은 `id`와 다르면 `pit.id`도 그 값으로 바꿉니다(개념 C6). 빈 `hits`가 나올 때까지 반복하면 553건을 모두 가져옵니다. 끝나면 PIT를 닫습니다.

```http Kibana
DELETE _pit
{
  "id": "여기에 PIT id를 붙여 넣기"
}
```

```text
{
  "succeeded": true,
  "num_freed": 1
}
```

비교할 집계 결과입니다. 런타임 필드 `price_exact`는 원본(`_source`)의 금액을 `double`로 읽습니다(개념 C11).

```http Kibana
GET kibana_sample_data_ecommerce/_search
{
  "size": 0,
  "track_total_hits": true,
  "runtime_mappings": {
    "price_exact": {
      "type": "double",
      "script": "emit(((Number) params._source.taxful_total_price).doubleValue())"
    }
  },
  "query": {
    "bool": {
      "filter": [
        { "range": { "order_date": { "gte": "2026-11-26", "lt": "2026-12-10", "time_zone": "UTC" } } },
        { "term": { "geoip.country_iso_code": "US" } }
      ]
    }
  },
  "aggs": {
    "sum_indexed": { "sum": { "field": "taxful_total_price" } },
    "sum_exact": { "sum": { "field": "price_exact" } }
  }
}
```

`hits.total.value`는 553, `sum_indexed`는 42331.63671875, `sum_exact`는 42328.8입니다.

</details>

<details>
<summary>6-1 풀이 — Python과 검증</summary>

```python file=labs/06_ecommerce_project/ex6_export_orders.py
"""6장 연습문제 6-1: 조건에 맞는 주문 전체를 100건씩 나눠 가져와 orders.jsonl로 저장하고 검증한다.

교재 저장소 폴더에서 실행:
    uv run labs/06_ecommerce_project/ex6_export_orders.py

결과 파일: labs/06_ecommerce_project/output/orders.jsonl (한 줄에 주문 하나, 원본 _source 그대로)
"""

import json
import os
import sys
from collections import Counter
from datetime import date, timedelta
from pathlib import Path
from urllib.parse import urlparse

from dotenv import load_dotenv
from elasticsearch import AuthenticationException, Elasticsearch
from elasticsearch import ConnectionError as ESConnectionError

INDEX = "kibana_sample_data_ecommerce"
OUTPUT = Path(__file__).with_name("output") / "orders.jsonl"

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

# 공통 분석 기간: 가장 이른 주문일(기준일) 00:00부터 14일 뒤 00:00까지 (UTC, 끝은 제외)
try:
    first = es.search(index=INDEX, size=0, aggs={"first": {"min": {"field": "order_date", "format": "yyyy-MM-dd"}}})
except AuthenticationException:
    sys.exit("인증 실패: .env의 ES_USERNAME, ES_PASSWORD를 확인하세요.")
except ESConnectionError:
    sys.exit(f"연결 실패: Elasticsearch가 켜져 있는지, 주소({os.environ['ES_URL']})가 맞는지 확인하세요.")
base = date.fromisoformat(first["aggregations"]["first"]["value_as_string"])
start, end = base.isoformat(), (base + timedelta(days=14)).isoformat()
query = {
    "bool": {
        "filter": [
            {"range": {"order_date": {"gte": start, "lt": end, "time_zone": "UTC"}}},
            {"term": {"geoip.country_iso_code": "US"}},
        ]
    }
}
print(f"조건: {start} 00:00 ~ {end} 00:00 (UTC, 끝 제외), 국가 US")

# ---- 1) Elasticsearch 집계: 비교할 기준값 ----
runtime = {  # _source(원본 JSON)의 금액을 double로 읽는 런타임 필드: 색인된 half_float 값과 비교용
    "price_exact": {"type": "double", "script": "emit(((Number) params._source.taxful_total_price).doubleValue())"}
}
check = es.search(
    index=INDEX,
    size=0,
    query=query,
    runtime_mappings=runtime,
    track_total_hits=True,
    aggs={
        "sum_indexed": {"sum": {"field": "taxful_total_price"}},  # 색인된 값(half_float)으로 합계
        "sum_exact": {"sum": {"field": "price_exact"}},           # 원본 값(double)으로 합계
    },
)
es_count = check["hits"]["total"]["value"]
es_sum_indexed = check["aggregations"]["sum_indexed"]["value"]
es_sum_exact = check["aggregations"]["sum_exact"]["value"]

# ---- 2) PIT + search_after로 페이지를 나눠 모두 가져와 파일에 쓰기 ----
page_size = 100 if es_count > 100 else 10  # 100건 이하면 10건씩 나눠 여러 페이지를 연습
pit = es.open_point_in_time(index=INDEX, keep_alive="1m")  # 지금 시점의 데이터를 고정
pit_id = pit["id"]
OUTPUT.parent.mkdir(exist_ok=True)
pages = 0
search_after = None
try:
    with OUTPUT.open("w", encoding="utf-8") as f:
        while True:
            resp = es.search(
                pit={"id": pit_id, "keep_alive": "1m"},  # PIT를 쓰면 index를 따로 주지 않는다
                query=query,
                size=page_size,
                sort=[{"order_id": "asc"}],              # 겹치지 않는 값으로 정렬해야 다음 페이지가 정확하다
                search_after=search_after,
            )
            hits = resp["hits"]["hits"]
            if not hits:
                break
            pages += 1
            for hit in hits:
                f.write(json.dumps(hit["_source"], ensure_ascii=False) + "\n")
            search_after = hits[-1]["sort"]  # 마지막 문서의 정렬 값 = 다음 페이지의 시작점
            pit_id = resp.get("pit_id", pit_id)  # 응답이 새 PIT ID를 줄 수 있다
            print(f"  페이지 {pages}: {len(hits)}건, 다음 시작점 {search_after}")
finally:
    es.close_point_in_time(id=pit_id)  # 다 쓴 PIT는 닫아 서버 자원을 돌려준다

# ---- 3) 파일을 다시 읽어 검증 ----
with OUTPUT.open(encoding="utf-8") as f:
    orders = [json.loads(line) for line in f]

ids = Counter(str(o["order_id"]) for o in orders)
dups = [i for i, n in ids.items() if n > 1]
file_sum = sum(o["taxful_total_price"] for o in orders)

print(f"\n파일: output/{OUTPUT.name}, {pages}페이지, {len(orders)}줄")
print(f"고유 주문번호 {len(ids)}개, 중복 주문번호 {len(dups)}개 {dups[:5]}")
print("\n검증 항목      " + "Elasticsearch 집계".rjust(20) + "파일에서 계산".rjust(10) + "차이".rjust(5))
print(f"주문 건수       {es_count:>18} {len(orders):>15} {len(orders) - es_count:>6}")
print(f"금액 (색인 값)  {es_sum_indexed:>18,.2f} {file_sum:>15,.2f} {file_sum - es_sum_indexed:>+6.2f}")
print(f"금액 (원본 값)  {es_sum_exact:>18,.2f} {file_sum:>15,.2f} {file_sum - es_sum_exact:>+6.2f}")
print(f"\n원본 값 기준 금액 차이가 0.01 이하인가: {abs(file_sum - es_sum_exact) <= 0.01}")
print(f"색인 값 기준 금액 차이가 0.01 이하인가: {abs(file_sum - es_sum_indexed) <= 0.01}  (half_float 반올림 때문)")

es.close()
```

```bat
uv run labs/06_ecommerce_project/ex6_export_orders.py
```

```text
조건: 2026-11-26 00:00 ~ 2026-12-10 00:00 (UTC, 끝 제외), 국가 US
  페이지 1: 100건, 다음 시작점 ['554533', 1392]
  페이지 2: 100건, 다음 시작점 ['558337', 3662]
  페이지 3: 100건, 다음 시작점 ['562247', 431]
  페이지 4: 100건, 다음 시작점 ['565708', 461]
  페이지 5: 100건, 다음 시작점 ['717603', 4148]
  페이지 6: 53건, 다음 시작점 ['740002', 2966]

파일: output/orders.jsonl, 6페이지, 553줄
고유 주문번호 553개, 중복 주문번호 0개 []

검증 항목          Elasticsearch 집계   파일에서 계산   차이
주문 건수                      553             553      0
금액 (색인 값)           42,331.64       42,328.80  -2.84
금액 (원본 값)           42,328.80       42,328.80  +0.00

원본 값 기준 금액 차이가 0.01 이하인가: True
색인 값 기준 금액 차이가 0.01 이하인가: False  (half_float 반올림 때문)
```

정리:

- **건수**는 같고 중복도 없습니다. 페이지 경계에서 빠지거나 겹친 주문이 없다는 뜻입니다.
- **금액**은 그냥 `sum` 집계와 비교하면 2.84 차이로 허용 오차(0.01)를 넘습니다. 집계는 `half_float`로 반올림된 색인 값을, 파일은 원본 값을 더했기 때문입니다. 같은 원본 값(`price_exact`)으로 집계하면 차이가 0.01 이하입니다. 「두 숫자가 다르다」에서 멈추지 않고 「무엇을 더했는가」를 맞춰야 검증이 됩니다.
- **페이지 처리**: PIT + `search_after`, 한 페이지 100건. 553건이라 6페이지입니다.
- **정렬 기준**: `order_id` 오름차순. 주문번호는 주문마다 달라 페이지 경계가 흔들리지 않고, PIT가 동점 처리 값을 덧붙입니다.
- **원본이 바뀌는 경우**: PIT를 열면 그 순간의 데이터만 보므로, 추출 도중 주문이 추가·수정·삭제되어도 553건이 그대로 나옵니다. 집계도 같은 PIT로 실행하면 파일과 같은 시점의 숫자를 얻습니다.

</details>

## 10. 연습문제 6-2 · 주문 단위를 상품 행 단위로 바꾸기

> 📘 개념 [C12. 주문 단위와 상품 단위](concept.md#c12-주문-단위와-상품-단위)

사용할 필드: 주문번호 `order_id`, 고객 `customer_id`, 주문일 `order_date`, 금액 `taxful_total_price`, 상품 목록 `products`.

6-1에서 저장한 `orders.jsonl`을 Python으로 읽습니다. 주문마다 상품 목록을 상품 객체 하나당 한 행으로 펼쳐 `order_products.csv`로 저장합니다.

CSV에는 주문번호, 고객 ID, 주문일, 주문 전체 금액, 상품 ID, 상품명, 상품 수량을 넣습니다. 상품 수량은 원본 상품 객체의 필드를 확인해 쓰고, 그 필드가 없으면 빈칸으로 둡니다.

다음을 계산하고 비교합니다.

1. 분석 대상 주문 수, 펼친 상품 행 수, 펼친 결과의 고유 주문번호 수.
2. 분석 대상 주문에서 더한 주문 전체 금액.
3. 펼친 모든 행에서 주문 전체 금액을 단순히 더한 값.
4. 펼친 결과에서 주문번호마다 주문 전체 금액을 한 번만 반영한 합계.

상품 행 수와 상품 수량 합계의 차이, 상품 행마다 주문 전체 금액을 더했을 때 생기는 문제를 설명합니다. 상품 목록이 빈 주문이 있으면 건수와 처리 방식을 확인합니다.

숫자는 계산하는 동안 원래 정밀도를 유지하고, 표에 보일 때 금액은 소수 둘째 자리까지 반올림합니다. `%`와 `%p`를 구분해 표시합니다.

<details>
<summary>6-2 풀이</summary>

상품 객체의 수량 필드는 `products[].quantity`입니다(`GET kibana_sample_data_ecommerce/_mapping/field/products.quantity`로 확인).

```python file=labs/06_ecommerce_project/ex6_flatten_products.py
"""6장 연습문제 6-2: orders.jsonl(주문 한 줄)을 상품 한 줄씩 펼쳐 order_products.csv로 저장하고 합계를 비교한다.

교재 저장소 폴더에서 실행 (먼저 ex6_export_orders.py로 orders.jsonl을 만든다):
    uv run labs/06_ecommerce_project/ex6_flatten_products.py

Elasticsearch에 접속하지 않고 파일만 읽습니다.
결과 파일: labs/06_ecommerce_project/output/order_products.csv
"""

import csv
import json
import sys
import unicodedata
from pathlib import Path

INPUT = Path(__file__).with_name("output") / "orders.jsonl"
OUTPUT = Path(__file__).with_name("output") / "order_products.csv"

if not INPUT.exists():
    sys.exit(f"{INPUT.name}이 없습니다. 먼저 uv run labs/06_ecommerce_project/ex6_export_orders.py 를 실행하세요.")

with INPUT.open(encoding="utf-8") as f:
    orders = [json.loads(line) for line in f]

# 주문 하나 → 상품 수만큼의 행. 주문 정보는 행마다 똑같이 반복된다
rows = []
empty_orders = []
for o in orders:
    products = o.get("products") or []
    if not products:
        empty_orders.append(o["order_id"])  # 상품 목록이 빈 주문: 행을 만들지 않고 따로 센다
    for p in products:
        rows.append(
            {
                "order_id": o["order_id"],
                "customer_id": o["customer_id"],
                "order_date": o["order_date"],
                "taxful_total_price": o["taxful_total_price"],
                "product_id": p.get("product_id", ""),
                "product_name": p.get("product_name", "").strip(),
                "quantity": p.get("quantity", ""),  # 필드가 없으면 빈칸
            }
        )

with OUTPUT.open("w", newline="", encoding="utf-8-sig") as f:  # utf-8-sig: 엑셀에서 한글이 깨지지 않게
    writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
    writer.writeheader()
    writer.writerows(rows)

# ---- 비교 ----
order_count = len(orders)
unique_in_rows = len({r["order_id"] for r in rows})
order_total = sum(o["taxful_total_price"] for o in orders)       # 2. 주문 단위 합계 (정답)
naive_total = sum(r["taxful_total_price"] for r in rows)         # 3. 상품 행마다 주문 금액을 더함 (중복)
once_per_order = {}
for r in rows:
    once_per_order[r["order_id"]] = r["taxful_total_price"]      # 같은 주문번호는 한 번만 남는다
dedup_total = sum(once_per_order.values())                       # 4. 주문번호별로 한 번만 더함
qty_total = sum(r["quantity"] for r in rows if r["quantity"] != "")

print(f"저장: output/{OUTPUT.name}, {len(rows)}행 (머리글 제외)\n")


def pad(text, width):
    """한글은 화면에서 두 칸을 차지하므로, 화면 너비를 세어 오른쪽을 공백으로 채운다."""
    shown = sum(2 if unicodedata.east_asian_width(ch) in "WF" else 1 for ch in text)
    return text + " " * max(width - shown, 0)


print(pad("1. 분석 대상 주문 수", 30) + f"{order_count:>12}")
print(pad("   펼친 상품 행 수", 30) + f"{len(rows):>12}")
print(pad("   펼친 결과의 고유 주문번호", 30) + f"{unique_in_rows:>12}")
print(pad("2. 주문 단위 금액 합계", 30) + f"{order_total:>12,.2f}")
print(pad("3. 상품 행 단순 합계", 30) + f"{naive_total:>12,.2f}  (2번보다 {naive_total - order_total:,.2f} 많음)")
print(pad("4. 주문번호별 한 번만 합계", 30) + f"{dedup_total:>12,.2f}  (2번과 같은가: {abs(dedup_total - order_total) < 0.01})")
print(f"\n상품 행 수 {len(rows)}, 상품 수량 합계 {qty_total}, 차이 {qty_total - len(rows)}")
print("(수량이 2 이상인 상품 행이 있으면 차이가 생긴다)")
print(f"상품 목록이 빈 주문: {len(empty_orders)}건 {empty_orders[:5]}")
```

```bat
uv run labs/06_ecommerce_project/ex6_flatten_products.py
```

```text
저장: output/order_products.csv, 1220행 (머리글 제외)

1. 분석 대상 주문 수                   553
   펼친 상품 행 수                    1220
   펼친 결과의 고유 주문번호           553
2. 주문 단위 금액 합계           42,328.80
3. 상품 행 단순 합계            100,719.98  (2번보다 58,391.18 많음)
4. 주문번호별 한 번만 합계       42,328.80  (2번과 같은가: True)

상품 행 수 1220, 상품 수량 합계 1220, 차이 0
(수량이 2 이상인 상품 행이 있으면 차이가 생긴다)
상품 목록이 빈 주문: 0건 []
```

```text
order_id,customer_id,order_date,taxful_total_price,product_id,product_name,quantity
550405,12,2026-11-26T00:23:02+00:00,71.98,14517,Trainers - rosa,1
550405,12,2026-11-26T00:23:02+00:00,71.98,14132,Scarf - offwhite,1
550538,27,2026-11-26T02:51:22+00:00,134.98,15047,Handbag - black,1
```

- 주문 553건이 상품 1,220행이 되었습니다. 주문 하나에 상품이 평균 2.2개입니다.
- 상품 행마다 주문 금액을 그냥 더하면 100,719.98로, 실제(42,328.80)의 **2.38배**입니다. 상품이 2개인 주문의 금액은 두 번, 4개인 주문은 네 번 더해졌기 때문입니다. 주문번호마다 한 번만 더하면 실제와 같습니다.
- 이번 대상에서는 모든 상품의 수량이 1이라 상품 행 수와 수량 합계가 같습니다. 전체 데이터에는 수량이 2인 상품 행이 4개 있어, 대상에 따라서는 수량 합계가 행 수보다 커집니다. 「상품 몇 줄」과 「상품 몇 개」는 다른 질문입니다.
- 상품 목록이 빈 주문은 0건입니다. 그런 주문이 있었다면 펼친 결과에서 그 주문이 사라지므로(행이 생기지 않음), 스크립트처럼 따로 세어 출력하거나 상품 칸을 비운 행을 하나 남기는 규칙을 정해야 합니다.
- 금액은 원본 값(`_source`)으로 계산하고, 표시할 때만 소수 둘째 자리로 반올림했습니다.

</details>

## 11. 실습 인덱스와 템플릿 지우기

> 📘 개념 [C1. 원본은 그대로, 실습 인덱스에서 고친다](concept.md#c1-원본은-그대로-실습-인덱스에서-고친다) · [C2. 템플릿 고치기와 다이내믹 템플릿](concept.md#c2-템플릿-고치기와-다이내믹-템플릿)

**직접 해보기를 마친 뒤** 지웁니다. 원본 샘플 데이터(`kibana_sample_data_ecommerce`)는 11장에서 다시 쓰므로 지우지 않습니다.

```http Kibana
DELETE orders-001,orders-002,orders-003,orders-004?ignore_unavailable=true
```

```http Kibana
DELETE _index_template/orders-template
```

두 응답 모두 `"acknowledged": true`입니다. `ignore_unavailable=true`는 목록 중 없는 인덱스(직접 해보기 3번을 하지 않았다면 `orders-004`)가 있어도 나머지를 지우라는 뜻입니다.

- `labs/06_ecommerce_project/output/` 폴더의 파일은 필요 없으면 지웁니다. 스크립트를 다시 실행하면 새로 만들어집니다.
- 대시보드 `주문 분석`은 남겨 두어도 됩니다. 지우려면 **Dashboards** 목록에서 줄 왼쪽 칸을 체크한 뒤 위에 나타나는 **Delete 1 dashboard**를 누르고, 확인 창에서 **Delete**를 누릅니다.
- `dateFormat:tz`는 원래대로 돌립니다. 7장부터는 Kibana 화면이 날짜를 브라우저 시간대(한국 시각)로 보여 준다는 전제로 설명합니다. Advanced Settings의 **Time zone** 아래 **Reset to default**를 누르거나 값을 `Browser`로 바꾼 뒤, **Save changes**와 **Reload page**를 누릅니다.

## 직접 해보기

> 📘 개념 [C11. 결과 검증 — 색인된 값과 원본 값](concept.md#c11-결과-검증--색인된-값과-원본-값) · [C2. 템플릿 고치기와 다이내믹 템플릿](concept.md#c2-템플릿-고치기와-다이내믹-템플릿) · [C7. 조건별 건수와 집합 — filters 집계](concept.md#c7-조건별-건수와-집합--filters-집계)

1. 3-1과 3-2를 원본 금액(런타임 필드 `price_exact`)으로 다시 세어 보세요. 어느 행의 건수가 바뀌나요?
2. 주문 556787의 금액을 `_source`와 색인된 값(`docvalue_fields`)으로 함께 조회해 보세요.
3. 1-2에서 고친 템플릿이 적용되는 새 인덱스 `orders-004`에 주문 550375를 넣고, `products._id` 형식을 `orders-001`과 비교해 보세요.

<details>
<summary>1번 풀이 — 3-1 다시 세기</summary>

`runtime_mappings`로 `price_exact`를 만들고, 금액 조건을 이 필드로 바꿉니다. `_count`는 `runtime_mappings`를 받지 않으므로(`request does not support [runtime_mappings]` 오류) `_search`에 `"size": 0`을 주고 `hits.total`을 봅니다. 3-1의 마지막 단계는 다음과 같습니다.

```http Kibana
GET kibana_sample_data_ecommerce/_search
{
  "size": 0,
  "track_total_hits": true,
  "runtime_mappings": {
    "price_exact": {
      "type": "double",
      "script": "emit(((Number) params._source.taxful_total_price).doubleValue())"
    }
  },
  "query": {
    "bool": {
      "filter": [
        { "range": { "order_date": { "gte": "2026-11-26", "lt": "2026-12-10", "time_zone": "UTC" } } },
        { "terms": { "geoip.country_iso_code": ["US", "GB", "DE"] } },
        { "range": { "price_exact": { "gte": 100 } } }
      ],
      "must_not": [
        { "term": { "customer_id": "22" } }
      ]
    }
  }
}
```

`hits.total.value`가 151입니다.

</details>

<details>
<summary>1번 풀이 — 3-2 다시 세기와 비교</summary>

3-2는 5절의 `filters` 집계 요청 맨 위에 같은 `runtime_mappings`를 넣고, 금액 조건의 필드 이름을 `price_exact`로 바꾸면 됩니다. 모두 세면 다음과 같습니다.

| 대상 | 색인된 값 (풀이) | 원본 값 (런타임 필드) |
| --- | ---: | ---: |
| 3-1 단계 3 (+ 금액 100 이상) | 170 | 159 |
| 3-1 단계 4 (+ 고객 22 제외) | 160 | 151 |
| 3-2 금액 100 이상 | 431 | 402 |
| 3-2 수량 3 이상 | 162 | 162 |
| 3-2 금액 100 이상이고 수량 3 이상 | 112 | 112 |
| 3-2 금액 100 이상이거나 수량 3 이상 | 481 | 452 |
| 3-2 금액 100 이상이고 수량 3 미만 | 319 | 290 |
| 3-2 수량 3 이상이고 금액 100 미만 | 50 | 50 |

금액 조건이 들어간 행만 바뀝니다. 실제 금액이 99.98처럼 100에 아주 가까운 주문 29건이 색인된 값(100)으로는 100 이상에 들어갔던 것입니다. 원본 값으로 세도 「4번 = 3번 + 5번 + 6번」(452 = 112 + 290 + 50)은 그대로 맞습니다.

</details>

<details>
<summary>2번 풀이</summary>

```http Kibana
GET kibana_sample_data_ecommerce/_search
{
  "_source": ["order_id", "taxful_total_price"],
  "query": {
    "term": { "order_id": "556787" }
  },
  "docvalue_fields": ["taxful_total_price"]
}
```

```text
"_source": {
  "order_id": 556787,
  "taxful_total_price": 99.98
},
"fields": {
  "taxful_total_price": [ 100 ]
}
```

`_source`는 넣을 때 보낸 원본(99.98), `fields`는 집계·정렬·범위 조건이 쓰는 색인된 값(100)입니다.

</details>

<details>
<summary>3번 풀이</summary>

`orders-004`는 `orders-*`에 맞으므로, 처음 문서를 넣을 때 고친 템플릿으로 자동으로 만들어집니다.

```http Kibana
POST _reindex?refresh=true
{
  "source": {
    "index": "orders-001",
    "query": { "ids": { "values": ["550375"] } }
  },
  "dest": {
    "index": "orders-004"
  }
}
```

`_reindex`는 한 인덱스의 문서를 다른 인덱스로 복사하는 API입니다. 응답의 `"created": 1`을 확인합니다.

```http Kibana
GET orders-001,orders-004/_mapping/field/products._id
```

```text
"orders-004": {
  "mappings": {
    "products._id": { "full_name": "products._id", "mapping": { "_id": { "type": "keyword" } } }
  }
},
"orders-001": {
  "mappings": {
    "products._id": {
      "full_name": "products._id",
      "mapping": { "_id": { "type": "text", "fields": { "keyword": { "type": "keyword", "ignore_above": 256 } } } }
    }
  }
}
```

`*_id` 규칙은 필드의 마지막 이름만 보므로 상품 안의 `_id`에도 걸렸습니다. 이 필드를 단어로 검색할 일이 없다면 keyword가 오히려 알맞지만, 의도하지 않은 필드가 규칙에 걸리는지 이렇게 실제 문서로 확인해야 합니다. 확인이 끝나면 11절의 요청으로 `orders-004`도 함께 지웁니다.

</details>

## 완료 확인

- [ ] `orders-template`으로 만든 `orders-001`, `orders-002`에 주문이 10건씩 있고, 금액 수정·되돌리기와 삭제·복원을 확인했다.
- [ ] 고친 템플릿으로 만든 `orders-003`에서 `*_id` 필드가 keyword가 되고, 검색 건수가 1·0·1로 나왔다.
- [ ] 2-1(9건)과 2-2(58건)의 전체 집합을 비교해 공통 9건, 추가 49건을 구했다.
- [ ] 3-1의 단계별 건수와 CSV 행 수(160)가 맞고, 3-2에서 「4번 = 3번 + 5번 + 6번」을 확인했다.
- [ ] 국가별 평균 상위 5개와, 건수·금액 순위의 차이(MA와 FR)를 구했다.
- [ ] 기간 A·B의 일별 표와 증감률, 미국 금액은 줄었는데 비중은 오른 날(1건)을 구했다.
- [ ] `주문 분석` 대시보드를 만들고 쿼리 결과(2,058건, 153,309.43)와 숫자를 맞췄다.
- [ ] `orders.jsonl`(553줄)을 만들고, 금액 차이 2.84의 원인을 설명할 수 있다.
- [ ] `order_products.csv`(1,220행)를 만들고, 상품 행에서 주문 금액을 그냥 더하면 안 되는 이유를 설명할 수 있다.
- [ ] 실습 인덱스와 템플릿을 지우고, `dateFormat:tz`를 `Browser`로 되돌렸다.

## 정리

- 원본은 읽기만 하고, 템플릿으로 만든 실습 인덱스에서 복사·수정·삭제를 연습했습니다.
- `filter`로 거르고 `should`로 점수를 더하며, 기간은 UTC 「시작 포함, 끝 제외」로 정했습니다.
- `filters`·`terms`·`date_histogram` 집계로 조건별·국가별·날짜별 숫자를 구하고, 집합 관계·버킷 합계로 스스로 검증했습니다.
- Kibana 대시보드는 같은 집계를 화면으로 보여 주며, 시간대와 끝 시각을 쿼리와 맞춰야 같은 숫자가 나옵니다.
- 6-1에서는 주문 553건을 PIT + `search_after`로 빠짐없이 가져왔고, 파일과 집계를 비교해 `half_float` 반올림을 찾아냈습니다.
- 데이터의 단위(주문·상품)를 바꾸면 합계의 의미가 달라집니다.

## 문제가 생겼을 때

> 📘 개념 [C4. 기간 조건과 날짜 경계](concept.md#c4-기간-조건과-날짜-경계) · [C10. Kibana 대시보드와 Lens](concept.md#c10-kibana-대시보드와-lens) · [C6. 많은 결과를 나눠 가져오기 — PIT와 search_after](concept.md#c6-많은-결과를-나눠-가져오기--pit와-search_after)

| 증상 | 확인할 것 |
| --- | --- |
| 건수가 교재와 다르다 | Dev Tools 요청의 날짜를 자기 기준일로 바꿨는지, `time_zone`이 `UTC`인지 확인합니다. 샘플 데이터를 다시 넣으면 기준일이 바뀝니다. |
| `uv run`에서 `Failed to spawn: labs/…` | 교재 저장소(`rag-search-textbook`) 폴더 밖에서 실행했습니다. 터미널 줄 앞의 경로가 이 이름으로 끝나는지 보고, 아니면 1장 6절처럼 그 폴더로 옮긴 뒤 다시 실행합니다. |
| 실습 코드에서 `연결 실패`·`인증 실패` | 1장 「문제가 생겼을 때」의 `check_es.py` 항목과 같습니다. Elasticsearch가 켜져 있는지, `.env`가 맞는지 확인합니다. |
| `ex1_copy_orders.py`에서 `orders-001 인덱스가 없습니다` | 2절 풀이의 템플릿과 `PUT orders-001`, `PUT orders-002`를 먼저 실행합니다. |
| `PUT orders-001`에서 `resource_already_exists_exception` | 이미 만든 인덱스입니다. 1-1을 처음부터 다시 하려면 11절의 `DELETE` 두 요청을 실행한 뒤 템플릿부터 다시 만듭니다. |
| 다시 넣을 때 `Field [_source] is a metadata field and cannot be added inside a document`(또는 `Field [_index]` …) | `"_source":`라는 이름까지(`[_index]`이면 응답 전체를) 붙여 넣었습니다. `"_source":` 뒤의 `{`부터 짝인 `}`까지만 본문으로 넣습니다. |
| `orders-001`의 `taxful_total_price`가 `double`이 아니라 `float` | 템플릿을 등록하기 **전에** 인덱스를 만들어 다이내믹 매핑이 적용되었습니다. 인덱스를 지우고 템플릿 등록 뒤 다시 만듭니다. |
| 1-2에서 `GET orders-003/_mapping`에 `order_id`, `taxful_total_price` 등 <span class="nwt">1-1</span>의 필드가 없음 | `PUT _index_template`에 `dynamic_templates`만 보냈습니다. `properties`까지 전체를 다시 보냅니다. |
| 다시 넣은 직후 `_count`가 9 | 새로 고침 전입니다. 1초 뒤 다시 셉니다. |
| `request does not support [runtime_mappings]` | `_count`에는 런타임 필드를 쓸 수 없습니다. `_search`에 `"size": 0`, `"track_total_hits": true`를 주고 `hits.total`을 봅니다. |
| `Result window is too large … 10000` | `from + size`가 10,000을 넘었습니다. PIT와 `search_after`를 씁니다. |
| `[indices] cannot be used with point in time` | PIT를 쓰는 검색은 `GET _search`처럼 경로에 인덱스 이름을 쓰지 않습니다. |
| `No search context found for id` | 요청 사이에 PIT의 `keep_alive`(Dev Tools 풀이 5분, Python 코드 1분)가 지났습니다. PIT를 다시 열고 첫 페이지부터 다시 가져옵니다. |
| Lens 왼쪽 필드 목록에 `taxful_total_price`, `order_date`가 없다 | 왼쪽 위 **Data view**가 다른 데이터 뷰로 되어 있습니다. 눌러서 `Kibana Sample Data eCommerce`를 고릅니다. 시간 선택기가 공통 분석 기간인지도 확인합니다. |
| 차트 종류 목록에 가로 막대(Bar horizontal)가 없다 | 8.19에서는 **Bar**를 고르고 도구 막대의 **Appearance**(붓 모양)에서 **Bar orientation**을 **Horizontal**로 바꿉니다. |
| 일별 차트의 점이 14개보다 많다 | **Horizontal axis**의 **Minimum interval**이 Auto(예: 12h)입니다. **Day**로 바꿉니다. |
| 국가별 막대가 알파벳 순서다 | **Vertical axis**의 **Rank by**가 `Alphabetical`입니다. `Sum of taxful_total_price`, **Descending**으로 바꿉니다. |
| 대시보드의 일별 값이 쿼리와 다르다(첫날 값이 훨씬 작다) | `dateFormat:tz`가 `Browser`라 하루를 한국 시각으로 나눴습니다. `UTC`로 바꾸고 새로 고칩니다. |
| 대시보드 건수가 쿼리와 다름 | 시간 선택기의 시작과 끝이 공통 분석 기간과 같은지 확인합니다. 끝은 마지막 날(기준일 + 13일) `23:59:59.999`입니다. 시간대가 `UTC`인지도 확인합니다. |
| 파일 합계와 `sum` 집계가 다름 | 정상입니다. `half_float` 반올림 때문입니다(9절). 런타임 필드로 원본 값을 더해 비교합니다. |
| `ex6_flatten_products.py`가 `orders.jsonl이 없습니다` | `ex6_export_orders.py`를 먼저 실행합니다. |
| CSV를 엑셀에서 열면 한글이 깨짐 | 스크립트가 `utf-8-sig`로 저장했는지 확인합니다. 이 방식은 파일 맨 앞에 표시(BOM)를 붙이고, 엑셀은 이 표시를 보고 UTF-8로 읽습니다. 표시 없이 저장된 파일이면 Windows 엑셀의 **데이터** 탭 → **텍스트/CSV에서**로 파일을 고른 뒤 **파일 원본**에서 UTF-8(65001)을 고릅니다. macOS에서는 Finder에서 파일을 고르고 `Space`를 눌러 훑어보기(Quick Look)로 보면, 표시가 없어도 한글이 바르게 보입니다(Finder로 여는 법은 5절의 **Reveal in Finder**). |
| Windows에서 스크립트가 `PermissionError: [Errno 13] Permission denied`와 CSV 경로를 내고 멈춘다 | 그 CSV를 엑셀에서 열어 둔 채 다시 실행했습니다. Windows의 엑셀은 열고 있는 파일을 다른 프로그램이 덮어쓰지 못하게 잠급니다. 엑셀에서 파일을 닫고 다시 실행합니다. |
