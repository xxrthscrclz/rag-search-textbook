# 4장 실습 · 집계

Kibana에 들어 있는 샘플 주문 데이터(주문 4,675건)를 넣고, 주문을 요일·가격대별로 나눠 세고 더해 봅니다. 요청은 **Kibana Dev Tools**에서 보내고, 마지막에 같은 집계를 **Python**으로 실행해 요일별 보고서를 출력합니다.

> 📘 개념 [C1. 집계 요청과 응답](concept.md#c1-집계-요청과-응답)

| 이 장에서 쓰는 것 | 이름 |
| --- | --- |
| 인덱스 | `kibana_sample_data_ecommerce` (Kibana 샘플 데이터) |
| 실습 코드 | `labs/04_aggregations/weekday_report.py` |

이 장의 요청은 모두 읽기만 하므로 지울 인덱스가 없습니다. 샘플 데이터는 5·6·11장에서 다시 쓰니 지우지 않습니다.

> [!NOTE]
> Elasticsearch와 Kibana를 켜고(1장 8·9절) **☰ → Management → Dev Tools**를 엽니다(1장 10절). 요청은 코드 상자 하나를 통째로 붙여 넣고 `Ctrl`+`Enter`(macOS는 `Cmd`+`Enter`)로 실행합니다.
>
> 샘플 데이터의 주문 날짜는 **넣은 날을 기준으로** 앞뒤 2주쯤에 걸쳐 만들어집니다. 그래서 날짜가 나오는 결과는 교재와 다릅니다. 요일과 시각은 원본 그대로 유지되므로, 날짜와 상관없는 건수·금액은 교재와 같게 나옵니다.

## 1. 샘플 데이터 넣기

Kibana에서 넣는 방법과 명령으로 넣는 방법 중 하나를 고릅니다.

### Kibana 화면에서 넣기

1. 브라우저 주소 창에 `http://localhost:5601/app/home#/tutorial_directory/sampleData`를 입력해 엽니다. 메뉴로 가려면 **☰ → Home**을 누르고, **Get started by adding integrations** 아래의 **Try sample data**를 누릅니다.
2. **More ways to add data** 화면의 **Sample data** 탭이 열립니다. 카드 목록은 처음에 접혀 있으므로, **Explore our live demo environment** 상자 아래의 **Other sample data sets**를 눌러 펼칩니다.
3. 맨 왼쪽 **Sample eCommerce orders** 카드의 **Add data**를 누릅니다. 옆의 flight·web logs 카드는 이 교재에서 쓰지 않습니다.
4. 몇 초 뒤 카드 위에 **INSTALLED** 표시가 붙고, 버튼이 **View data**로 바뀌면(왼쪽에 **Remove**가 생깁니다) 끝입니다.

![Other sample data sets를 펼친 모습 — 넣은 뒤의 eCommerce 카드(INSTALLED, View data)](images/sample-data-ecommerce.png "85%")

그림은 eCommerce 데이터를 넣은 뒤의 화면입니다. 넣기 전에는 eCommerce 카드도 옆의 두 카드처럼 오른쪽 아래에 **Add data** 버튼만 있습니다. **Remove**는 샘플 데이터를 지우는 버튼이니 누르지 않습니다.

### 명령으로 넣기

Elasticsearch·Kibana를 켜 둔 두 터미널은 그대로 두고, 새 터미널(VS Code의 **Terminal → New Terminal** 등)을 열어 Kibana API를 부릅니다. Windows 10 이후와 macOS에는 `curl`이 처음부터 들어 있습니다. 명령은 Windows와 macOS에서 같습니다.

```bat
curl -u elastic -X POST -H "kbn-xsrf: true" http://localhost:5601/api/sample_data/ecommerce
```

```text
Enter host password for user 'elastic':
{"elasticsearchIndicesCreated":{"kibana_sample_data_ecommerce":4675},"kibanaSavedObjectsLoaded":8}
```

`Enter host password for user 'elastic':`가 나오면 1장 10절에서 정한 `elastic` 비밀번호를 입력하고 `Enter`를 누릅니다. 입력하는 동안 화면에 아무것도 표시되지 않는 것이 정상입니다. 비밀번호를 명령에 직접 적지 않고 이렇게 따로 입력하는 이유는 두 가지입니다. 명령에 적은 비밀번호는 화면과 명령 기록(macOS는 `~/.zsh_history` 파일)에 그대로 남습니다. 또 터미널이 비밀번호 속 기호(Windows의 `&`·`^`·`%`, macOS의 `*`·`!` 등)를 명령의 일부로 해석해 실패할 수 있습니다.

응답에 `"kibana_sample_data_ecommerce":4675`가 보이면 성공입니다. macOS에서는 응답 맨 끝에 색이 반전된 `%`가 붙을 수 있습니다. 응답 끝에 줄바꿈이 없다는 표시일 뿐 오류가 아닙니다.

`kbn-xsrf` 머리글은 Kibana API에 「브라우저 밖의 프로그램이 의도적으로 보낸 요청」임을 알리는 표시입니다. 빠지면 400 오류가 납니다. 주소가 9200(Elasticsearch)이 아니라 **5601(Kibana)**인 점에 주의합니다.

> [!WARNING]
> 이미 넣은 샘플 데이터를 다시 넣으면 인덱스를 지우고 새로 만들어, 날짜가 그날 기준으로 다시 정해집니다. 6장 실습 중에는 다시 넣지 않습니다.

### 들어갔는지 확인

Dev Tools에서 문서 수를 셉니다.

```http Kibana
GET kibana_sample_data_ecommerce/_count
```

```text
{
  "count": 4675,
  "_shards": { "total": 1, "successful": 1, "skipped": 0, "failed": 0 }
}
```

주 샤드가 1개(`"total": 1`)인 인덱스입니다. 노드가 하나뿐이라 복제본 1개를 둘 곳이 없어 클러스터 상태는 `yellow`가 됩니다(1장 C15).

## 2. 데이터 모양 보기

> 📘 개념 [C1. 집계 요청과 응답](concept.md#c1-집계-요청과-응답)

주문 하나를 꺼내 필드 몇 개만 봅니다. `_source`에 필드 이름 목록을 주면 그 필드만 돌려받습니다.

```http Kibana
GET kibana_sample_data_ecommerce/_search
{
  "size": 1,
  "_source": [
    "order_id", "order_date", "day_of_week", "customer_full_name", "geoip.country_iso_code",
    "taxful_total_price", "total_quantity", "products.product_name", "products.base_price"
  ]
}
```

```text
"_source": {
  "customer_full_name": "Eddie Underwood",
  "day_of_week": "Monday",
  "order_date": "2026-12-21T09:28:48+00:00",
  "order_id": 584677,
  "products": [
    { "base_price": 11.99, "product_name": "Basic T-shirt - dark blue/white" },
    { "base_price": 24.99, "product_name": "Sweatshirt - grey multicolor" }
  ],
  "taxful_total_price": 36.98,
  "total_quantity": 2,
  "geoip": { "country_iso_code": "EG" }
}
```

고객 이름(`customer_full_name`)은 Kibana가 샘플로 만든 가상 값입니다. `products`는 주문 하나에 든 상품 여러 개를 담은 배열입니다. 집계에 쓸 필드의 형식을 확인합니다.

```http Kibana
GET kibana_sample_data_ecommerce/_mapping/field/day_of_week,taxful_total_price,products.base_price,category
```

응답에서 필드마다 `"type"` 값을 찾아 정리하면 다음과 같습니다. `category`는 `text`이고, 그 아래 `fields`에 집계용 `keyword`(`category.keyword`)가 하나 더 있습니다.

| 필드 | 형식 | 뜻 |
| --- | --- | --- |
| `day_of_week` | keyword | 주문 요일 |
| `taxful_total_price` | half_float | 주문 전체 금액(세금 포함) |
| `products.base_price` | half_float | 상품마다의 기본 가격 (배열) |
| `category` | text + `category.keyword` | 상품 분류 (배열) |

## 3. 평균·백분위·통계

> 📘 개념 [C2. 메트릭 집계](concept.md#c2-메트릭-집계)

### 평균

상품 기본 가격의 평균입니다. 집계 이름 `stats_aggs`는 마음대로 정한 것입니다.

```http Kibana
GET kibana_sample_data_ecommerce/_search
{
  "size": 0,
  "aggs": {
    "stats_aggs": {
      "avg": { "field": "products.base_price" }
    }
  }
}
```

```text
{
  "took": 0,
  "timed_out": false,
  "_shards": { "total": 1, "successful": 1, "skipped": 0, "failed": 0 },
  "hits": {
    "total": { "value": 4675, "relation": "eq" },
    "max_score": null,
    "hits": []
  },
  "aggregations": {
    "stats_aggs": {
      "value": 34.88652318578368
    }
  }
}
```

`"size": 0`이라 `hits.hits`는 비어 있고, 결과는 `aggregations.stats_aggs.value`에 있습니다.

### 25%와 50% 위치의 값

```http Kibana
GET kibana_sample_data_ecommerce/_search
{
  "size": 0,
  "aggs": {
    "stats_aggs": {
      "percentiles": {
        "field": "products.base_price",
        "percents": [25, 50]
      }
    }
  }
}
```

```text
"aggregations": {
  "stats_aggs": {
    "values": {
      "25.0": 17.31900364045424,
      "50.0": 26.826245672018715
    }
  }
}
```

상품 가격의 25%는 약 17.32 이하, 절반은 약 26.83 이하입니다. 평균(34.89)이 중앙값보다 큰 것은 비싼 상품 몇 개가 평균을 끌어올리기 때문입니다.

`percentiles`는 근삿값입니다. 상품 가격 10,087개를 모두 정렬해 정확히 구하면 25% 위치는 16.98, 50% 위치는 25.98입니다. 이 값은 집계가 쓰는 색인된 값(이 절 끝에서 설명) 기준입니다. `_source`의 원본 값으로 구하면 16.99, 25.99입니다. `tdigest`의 `compression`을 기본값 100에서 500으로 올려 다시 구해 봅니다.

```http Kibana
GET kibana_sample_data_ecommerce/_search
{
  "size": 0,
  "aggs": {
    "stats_aggs": {
      "percentiles": {
        "field": "products.base_price",
        "percents": [25, 50],
        "tdigest": { "compression": 500 }
      }
    }
  }
}
```

```text
"values": {
  "25.0": 16.984375,
  "50.0": 26.339980750740207
}
```

25% 위치는 정확한 값과 같아졌고, 50% 위치도 26.83에서 26.34로 정확한 값(25.98)에 가까워졌습니다. 정확도를 높인 만큼 메모리를 더 씁니다.

### 다섯 가지를 한 번에

`stats`는 개수·최소·최대·평균·합계를 한꺼번에 줍니다. 이번에는 주문 전체 금액으로 구합니다.

```http Kibana
GET kibana_sample_data_ecommerce/_search
{
  "size": 0,
  "aggs": {
    "price_stats": {
      "stats": { "field": "taxful_total_price" }
    }
  }
}
```

```text
"aggregations": {
  "price_stats": {
    "count": 4675,
    "min": 6.98828125,
    "max": 2250,
    "avg": 75.05542864304813,
    "sum": 350884.12890625
  }
}
```

`min`이 `6.98828125`처럼 끝자리가 긴 것은 `half_float`로 반올림되어 저장된 값으로 계산했기 때문입니다.

## 4. 고유 값의 수 — cardinality

> 📘 개념 [C3. cardinality — 고유 값 수는 근삿값](concept.md#c3-cardinality--고유-값-수는-근삿값)

요일이 몇 종류인지 셉니다. 집계 이름 `carid_aggs`는 cardinality를 줄여 붙인 이름입니다. 이름은 마음대로 정해도 됩니다.

```http Kibana
GET kibana_sample_data_ecommerce/_search
{
  "size": 0,
  "aggs": {
    "carid_aggs": {
      "cardinality": { "field": "day_of_week", "precision_threshold": 100 }
    }
  }
}
```

결과는 `"value": 7`입니다. 종류가 적으면 정확합니다.

### cardinality는 근삿값이다

주문번호(`order_id`)는 주문마다 달라서 실제로 4,675종류입니다. 정확도 기준을 바꿔 가며 세고, 마지막에는 `terms`로 값마다 버킷을 만들어 정확히 셉니다. 한 요청에 집계를 여러 개 넣을 수 있습니다.

```http Kibana
GET kibana_sample_data_ecommerce/_search
{
  "size": 0,
  "aggs": {
    "cardinality_low": {
      "cardinality": { "field": "order_id", "precision_threshold": 1 }
    },
    "cardinality_default": {
      "cardinality": { "field": "order_id" }
    },
    "cardinality_high": {
      "cardinality": { "field": "order_id", "precision_threshold": 40000 }
    },
    "distinct_order_ids": {
      "terms": { "field": "order_id", "size": 10000, "shard_size": 10000 }
    }
  }
}
```

`distinct_order_ids`의 버킷 4,675개가 응답에 모두 나와 응답이 1만 8천 줄이 넘습니다. 오른쪽 응답 창의 줄 번호 옆에 마우스를 올리면 `∨` 표시가 나타납니다. 이것을 누르면 그 집계가 한 줄로 접히고(표시가 `>` 모양으로 바뀜), 다시 누르면 펴집니다.

| 집계 | 결과 |
| --- | --- |
| `cardinality_low` (기준 1) | 9536 |
| `cardinality_default` (기준 3000) | 4711 |
| `cardinality_high` (기준 40000) | 4674 |
| `distinct_order_ids`의 버킷 수 | 4675개 (`sum_other_doc_count: 0`) |

기준이 낮을수록 크게 틀리고, 최대 기준(40000)에서도 해시가 겹쳐 1이 모자랄 수 있습니다. 정확한 값은 terms로 구한 4,675이지만, 버킷 4,675개를 모두 만들어야 해서 비용이 큽니다.

## 5. 값마다 나누기 — terms

> 📘 개념 [C4. 버킷 집계 — terms, histogram, range](concept.md#c4-버킷-집계--terms-histogram-range)

요일별 주문 수를 셉니다. 집계 이름 `carid_aggs`는 4절과 같게 두었을 뿐이고, 이번 집계 종류는 `terms`입니다.

```http Kibana
GET kibana_sample_data_ecommerce/_search
{
  "size": 0,
  "aggs": {
    "carid_aggs": {
      "terms": { "field": "day_of_week" }
    }
  }
}
```

```text
"aggregations": {
  "carid_aggs": {
    "doc_count_error_upper_bound": 0,
    "sum_other_doc_count": 0,
    "buckets": [
      { "key": "Thursday", "doc_count": 775 },
      { "key": "Friday", "doc_count": 770 },
      { "key": "Saturday", "doc_count": 736 },
      { "key": "Sunday", "doc_count": 614 },
      { "key": "Tuesday", "doc_count": 609 },
      { "key": "Wednesday", "doc_count": 592 },
      { "key": "Monday", "doc_count": 579 }
    ]
  }
}
```

버킷은 문서 수가 많은 순서입니다. 일곱 버킷의 합은 4,675로 전체와 같습니다. 주문 하나에 요일은 하나뿐이기 때문입니다.

### 버킷 수 줄이기와 오차 보기

`size`를 6으로 줄이고, 버킷마다 오차를 보여 달라고 합니다.

```http Kibana
GET kibana_sample_data_ecommerce/_search
{
  "size": 0,
  "aggs": {
    "term_aggs": {
      "terms": {
        "field": "day_of_week",
        "size": 6,
        "show_term_doc_count_error": true
      }
    }
  }
}
```

```text
"term_aggs": {
  "doc_count_error_upper_bound": 0,
  "sum_other_doc_count": 579,
  "buckets": [
    { "key": "Thursday", "doc_count": 775, "doc_count_error_upper_bound": 0 },
    …
    { "key": "Wednesday", "doc_count": 592, "doc_count_error_upper_bound": 0 }
  ]
}
```

빠진 월요일 579건이 `sum_other_doc_count`에 들어갔습니다. 오차는 모두 0입니다. 주 샤드가 하나라 샤드끼리 합치는 과정이 없기 때문입니다. 샤드가 여럿인 인덱스에서 오차가 0보다 크면 `"shard_size": 100`처럼 샤드 후보 수를 늘립니다.

## 6. 검색 결과 안에서 집계

> 📘 개념 [C6. 검색과 집계를 함께 쓰기](concept.md#c6-검색과-집계를-함께-쓰기)

월요일 주문만 골라, 그 주문들에 든 상품의 기본 가격을 모두 더합니다.

```http Kibana
GET kibana_sample_data_ecommerce/_search
{
  "size": 0,
  "query": {
    "term": { "day_of_week": "Monday" }
  },
  "aggs": {
    "query_aggs": {
      "sum": { "field": "products.base_price" }
    }
  }
}
```

```text
"hits": {
  "total": { "value": 579, "relation": "eq" },
  …
},
"aggregations": {
  "query_aggs": { "value": 45457.28125 }
}
```

`hits.total`이 579로, 5절의 월요일 버킷과 같습니다. 집계는 이 579건만 대상으로 했습니다.

## 7. 구간으로 나누기 — histogram과 range

> 📘 개념 [C4. 버킷 집계 — terms, histogram, range](concept.md#c4-버킷-집계--terms-histogram-range) · [C5. 배열 필드와 버킷의 합](concept.md#c5-배열-필드와-버킷의-합)

### 100 단위 구간

```http Kibana
GET kibana_sample_data_ecommerce/_search
{
  "size": 0,
  "aggs": {
    "histogram_aggs": {
      "histogram": { "field": "products.base_price", "interval": 100 }
    }
  }
}
```

| `key` (구간) | `doc_count` |
| --- | --- |
| 0 (0 이상 100 미만) | 4672 |
| 100 | 263 |
| 200 | 12 |
| 300 | 1 |
| 400 | 1 |
| 500~900 | 0 (빈 구간도 나옴) |
| 1000 | 1 |

### 직접 정한 구간

```http Kibana
GET kibana_sample_data_ecommerce/_search
{
  "size": 0,
  "aggs": {
    "range_aggs": {
      "range": {
        "field": "products.base_price",
        "ranges": [
          { "from": 0, "to": 50 },
          { "from": 50, "to": 100 },
          { "from": 100, "to": 200 },
          { "from": 200, "to": 1000 }
        ]
      }
    }
  }
}
```

```text
"range_aggs": {
  "buckets": [
    { "key": "0.0-50.0", "from": 0, "to": 50, "doc_count": 4341 },
    { "key": "50.0-100.0", "from": 50, "to": 100, "doc_count": 1902 },
    { "key": "100.0-200.0", "from": 100, "to": 200, "doc_count": 263 },
    { "key": "200.0-1000.0", "from": 200, "to": 1000, "doc_count": 13 }
  ]
}
```

### 버킷의 합이 전체보다 크다

두 결과의 `doc_count`를 더해 봅니다.

| 집계 | 버킷 문서 수의 합 | 전체 주문 |
| --- | --- | --- |
| histogram | 4672 + 263 + 12 + 1 + 1 + 1 = 4950 | 4675 |
| range | 4341 + 1902 + 263 + 13 = 6519 | 4675 |

`products.base_price`는 주문마다 상품 수만큼 값이 있는 배열입니다. 상품 가격이 20과 70인 주문(개념 C5의 주문 A)은 histogram에서는 `0~100` 구간 하나에 한 번 세어지지만, range에서는 `0~50`과 `50~100` 두 구간에 한 번씩 세어집니다. 그래서 구간을 잘게 나눌수록 합이 커질 수 있습니다. range에는 1000 이상 구간이 없어 1079.98짜리 상품 가격은 어느 range 버킷에도 들어가지 않습니다. 다만 그 주문(739290)에는 349.98·399.98·419.98짜리 상품도 함께 있어, 주문 자체는 `200.0-1000.0` 버킷에 세어집니다.

## 8. 집계 겹치기

> 📘 개념 [C7. 집계 겹치기 — 그룹별 통계](concept.md#c7-집계-겹치기--그룹별-통계)

### 요일별 평균 가격

terms 버킷 안에 avg를 넣습니다. 상위 5개 요일만 봅니다.

```http Kibana
GET kibana_sample_data_ecommerce/_search
{
  "size": 0,
  "aggs": {
    "term_aggs": {
      "terms": { "field": "day_of_week", "size": 5 },
      "aggs": {
        "avg_aggs": {
          "avg": { "field": "products.base_price" }
        }
      }
    }
  }
}
```

```text
"term_aggs": {
  "doc_count_error_upper_bound": 0,
  "sum_other_doc_count": 1171,
  "buckets": [
    { "key": "Thursday", "doc_count": 775, "avg_aggs": { "value": 34.68040897713688 } },
    { "key": "Friday", "doc_count": 770, "avg_aggs": { "value": 34.665464386512184 } },
    { "key": "Saturday", "doc_count": 736, "avg_aggs": { "value": 34.35796178343949 } },
    { "key": "Sunday", "doc_count": 614, "avg_aggs": { "value": 35.27872066570881 } },
    { "key": "Tuesday", "doc_count": 609, "avg_aggs": { "value": 34.33571633511859 } }
  ]
}
```

버킷마다 `avg_aggs`가 따로 계산되었습니다. 상위 5개에 들지 못한 수요일·월요일 1,171건은 `sum_other_doc_count`에 있습니다.

### 메트릭 두 개

같은 버킷 안에 평균과 합계를 함께 구합니다.

```http Kibana
GET kibana_sample_data_ecommerce/_search
{
  "size": 0,
  "aggs": {
    "term_aggs": {
      "terms": { "field": "day_of_week", "size": 5 },
      "aggs": {
        "avg_aggs": {
          "avg": { "field": "products.base_price" }
        },
        "sum_aggs": {
          "sum": { "field": "products.base_price" }
        }
      }
    }
  }
}
```

목요일 버킷은 `"avg_aggs": {"value": 34.68…}`, `"sum_aggs": {"value": 58020.32421875}`입니다.

### 버킷 안의 버킷

가격대 구간마다 다시 요일별로 나눠, 각 구간에서 주문이 많은 요일 2개를 봅니다.

```http Kibana
GET kibana_sample_data_ecommerce/_search
{
  "size": 0,
  "aggs": {
    "histogram_aggs": {
      "histogram": { "field": "products.base_price", "interval": 100 },
      "aggs": {
        "term_aggs": {
          "terms": { "field": "day_of_week", "size": 2 }
        }
      }
    }
  }
}
```

| 가격 구간 | 구간의 주문 수 | 많은 요일 2개 |
| --- | --- | --- |
| 0 | 4672 | Thursday 775, Friday 769 |
| 100 | 263 | Friday 44, Thursday 43 |
| 200 | 12 | Monday 4, Friday 3 |
| 300 | 1 | Monday 1 |
| 400 | 1 | Monday 1 |
| 1000 | 1 | Monday 1 |

## 9. 파이프라인 집계

> 📘 개념 [C8. 파이프라인 집계](concept.md#c8-파이프라인-집계)

### 누적 합계 — 부모 파이프라인 집계

가격 구간마다 주문 금액 합계(`sum_aggs`)를 구하고, 같은 버킷 안에서 그 값을 앞 구간부터 누적합니다.

```http Kibana
GET kibana_sample_data_ecommerce/_search
{
  "size": 0,
  "aggs": {
    "histogram_aggs": {
      "histogram": { "field": "products.base_price", "interval": 100 },
      "aggs": {
        "sum_aggs": {
          "sum": { "field": "taxful_total_price" }
        },
        "cum_sum": {
          "cumulative_sum": { "buckets_path": "sum_aggs" }
        }
      }
    }
  }
}
```

| `key` | `sum_aggs` | `cum_sum` |
| --- | --- | --- |
| 0 | 348124.13 | 348124.13 |
| 100 | 44002 | 392126.13 |
| 200 | 3163 | 395289.13 |
| 300 | 2250 | 397539.13 |
| … | … | … |
| 1000 | 2250 | 402039.13 |

마지막 누적 합계(402,039)가 3절의 주문 금액 합계(350,884)보다 큽니다. 7절처럼 여러 구간에 걸친 주문의 금액이 구간마다 한 번씩 더해졌기 때문입니다.

### 버킷들의 합계 — 형제 파이프라인 집계

상위 2개 요일 버킷의 합계를 다시 더합니다. `sum_bucket`은 `term_aggs`와 같은 높이에 둡니다.

```http Kibana
GET kibana_sample_data_ecommerce/_search
{
  "size": 0,
  "aggs": {
    "term_aggs": {
      "terms": { "field": "day_of_week", "size": 2 },
      "aggs": {
        "sum_aggs": {
          "sum": { "field": "products.base_price" }
        }
      }
    },
    "sum_total_price": {
      "sum_bucket": { "buckets_path": "term_aggs>sum_aggs" }
    }
  }
}
```

```text
"aggregations": {
  "term_aggs": {
    …
    "buckets": [
      { "key": "Thursday", "doc_count": 775, "sum_aggs": { "value": 58020.32421875 } },
      { "key": "Friday", "doc_count": 770, "sum_aggs": { "value": 58341.9765625 } }
    ]
  },
  "sum_total_price": { "value": 116362.30078125 }
}
```

58,020.32 + 58,341.98 = 116,362.30입니다. `term_aggs>sum_aggs`는 「`term_aggs` 버킷들 안의 `sum_aggs`」라는 경로입니다.

## 10. Python으로 요일별 보고서 만들기

> 📘 개념 [C7. 집계 겹치기 — 그룹별 통계](concept.md#c7-집계-겹치기--그룹별-통계) · [C1. 집계 요청과 응답](concept.md#c1-집계-요청과-응답)

요일별 주문 수·금액 합계·평균 금액·판매 수량을 한 번의 요청으로 구해 월요일부터 일요일 순서로 출력합니다. 응답의 버킷은 주문 수 순서이므로, Python에서 요일 이름으로 찾아 순서를 바꿉니다.

접속 부분(`.env` 읽기, `localhost` 확인, `verify_certs=False`)은 2장 9절의 코드와 같습니다. 비밀번호는 코드에 적지 않고 `.env`에서 읽습니다. 인증서 확인을 끄는 코드라 `.env`의 `ES_URL`이 `localhost`가 아니면 접속하지 않고 멈춥니다. 다른 컴퓨터의 서버에 접속할 때는 `ca_certs`로 인증서를 확인합니다(1장 C13).

```python file=labs/04_aggregations/weekday_report.py
"""4장 실습: 샘플 주문 데이터를 요일별로 집계해 표로 출력한다.

교재 저장소 폴더에서 실행:
    uv run labs/04_aggregations/weekday_report.py
"""

import os
import sys
from urllib.parse import urlparse

from dotenv import load_dotenv
from elasticsearch import AuthenticationException, Elasticsearch, NotFoundError
from elasticsearch import ConnectionError as ESConnectionError

INDEX = "kibana_sample_data_ecommerce"
WEEKDAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]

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

# Dev Tools의 GET kibana_sample_data_ecommerce/_search 본문과 같은 모양
aggs = {
    "by_day": {
        "terms": {"field": "day_of_week", "size": 7},       # 버킷 집계: 요일별로 나누기
        "aggs": {                                            # 버킷마다 메트릭 집계
            "sales": {"sum": {"field": "taxful_total_price"}},
            "avg_order": {"avg": {"field": "taxful_total_price"}},
            "items": {"sum": {"field": "total_quantity"}},
        },
    },
    "all_sales": {"sum": {"field": "taxful_total_price"}},   # 전체 합계 (버킷 밖)
}

try:
    resp = es.search(index=INDEX, size=0, aggs=aggs)
except AuthenticationException:
    sys.exit("인증 실패: .env의 ES_USERNAME, ES_PASSWORD를 확인하세요.")
except ESConnectionError:
    sys.exit(f"연결 실패: Elasticsearch가 켜져 있는지, 주소({os.environ['ES_URL']})가 맞는지 확인하세요.")
except NotFoundError:
    sys.exit(f"{INDEX} 인덱스가 없습니다. 교재 4장 1절을 보고 샘플 데이터를 넣으세요.")

total_orders = resp["hits"]["total"]["value"]
result = resp["aggregations"]
# 응답의 버킷은 주문 수 순서이므로, 요일 이름으로 찾아 월~일 순서로 출력한다
buckets = {b["key"]: b for b in result["by_day"]["buckets"]}

print(f"전체 주문 {total_orders}건, 주문 금액 합계 {result['all_sales']['value']:,.2f}\n")
print("요일        주문 수   금액 합계   평균 금액  판매 수량")
for day in WEEKDAYS:
    b = buckets.get(day)
    if b is None:
        print(f"{day:<10} {0:>7}")
        continue
    print(
        f"{day:<10} {b['doc_count']:>7} {b['sales']['value']:>11,.2f}"
        f" {b['avg_order']['value']:>10.2f} {b['items']['value']:>8.0f}"
    )

check = sum(b["doc_count"] for b in buckets.values())
print(f"\n요일별 주문 수의 합 {check}건 = 전체 주문 {total_orders}건: {check == total_orders}")

es.close()
```

| 코드 | Dev Tools 요청 |
| --- | --- |
| `es.search(index=INDEX, size=0, aggs=aggs)` | `GET kibana_sample_data_ecommerce/_search` + `{"size": 0, "aggs": {…}}` |
| `resp["aggregations"]["by_day"]["buckets"]` | 응답의 `aggregations.by_day.buckets` |

교재 저장소 폴더(`rag-search-textbook`)를 연 VS Code 창에서 **Terminal → New Terminal**로 터미널을 열고 실행합니다(1장 6·7절). 명령은 Windows와 macOS에서 같습니다.

```bat
uv run labs/04_aggregations/weekday_report.py
```

```text
전체 주문 4675건, 주문 금액 합계 350,884.13

요일        주문 수   금액 합계   평균 금액  판매 수량
Monday         579   45,410.29      78.43     1268
Tuesday        609   44,678.88      73.36     1307
Wednesday      592   45,080.91      76.15     1285
Thursday       775   57,807.38      74.59     1673
Friday         770   58,215.59      75.60     1683
Saturday       736   53,841.04      73.15     1570
Sunday         614   45,850.05      74.67     1305

요일별 주문 수의 합 4675건 = 전체 주문 4675건: True
```

마지막 줄은 결과를 스스로 검증하는 부분입니다. 요일은 주문마다 하나뿐이라 버킷 합이 전체와 같아야 합니다. 같은 검증을 7절의 가격 구간으로 하면 `False`가 나옵니다.

## 직접 해보기

> 📘 개념 [C4. 버킷 집계 — terms, histogram, range](concept.md#c4-버킷-집계--terms-histogram-range) · [C7. 집계 겹치기 — 그룹별 통계](concept.md#c7-집계-겹치기--그룹별-통계) · [C1. 집계 요청과 응답](concept.md#c1-집계-요청과-응답)

1. 국가 코드(`geoip.country_iso_code`)별 주문 수 상위 5개 국가와, 국가마다 평균 주문 금액(`taxful_total_price`)을 구해 보세요.
2. 요일을 **평균 주문 금액이 높은 순서**로 7개 모두 나열해 보세요.
3. 고객 성별(`customer_gender`)로 나눈 뒤, 성별마다 주문이 많은 상품 분류(`category`) 3개를 구해 보세요. `category`로 집계하면 어떻게 되는지도 확인합니다.
4. `weekday_report.py`에 요일마다 가장 비싼 주문 금액(`max`)을 출력하는 열을 더해 보세요.

<details>
<summary>1번 풀이</summary>

```http Kibana
GET kibana_sample_data_ecommerce/_search
{
  "size": 0,
  "aggs": {
    "by_country": {
      "terms": { "field": "geoip.country_iso_code", "size": 5 },
      "aggs": {
        "avg_price": {
          "avg": { "field": "taxful_total_price" }
        }
      }
    }
  }
}
```

| 국가 | 주문 수 | 평균 주문 금액 |
| --- | --- | --- |
| US | 1206 | 76.17 |
| AE | 712 | 78.34 |
| GB | 628 | 68.45 |
| EG | 491 | 83.70 |
| MA | 408 | 65.58 |

나머지 국가의 주문 1,230건은 `sum_other_doc_count`에 있습니다.

</details>

<details>
<summary>2번 풀이</summary>

terms의 `order`에 하위 집계 이름을 줍니다.

```http Kibana
GET kibana_sample_data_ecommerce/_search
{
  "size": 0,
  "aggs": {
    "by_day": {
      "terms": {
        "field": "day_of_week",
        "size": 7,
        "order": { "avg_order": "desc" }
      },
      "aggs": {
        "avg_order": {
          "avg": { "field": "taxful_total_price" }
        }
      }
    }
  }
}
```

순서는 Monday(78.43) → Wednesday(76.15) → Friday(75.60) → Sunday(74.67) → Thursday(74.59) → Tuesday(73.36) → Saturday(73.15)입니다. 주문 수가 가장 적은 월요일이 평균 금액은 가장 높습니다.

</details>

<details>
<summary>3번 풀이</summary>

`category`는 text라 `Fielddata is disabled on [category]` 오류(400)가 납니다. `category.keyword`로 집계합니다.

```http Kibana
GET kibana_sample_data_ecommerce/_search
{
  "size": 0,
  "aggs": {
    "by_gender": {
      "terms": { "field": "customer_gender" },
      "aggs": {
        "top_categories": {
          "terms": { "field": "category.keyword", "size": 3 }
        }
      }
    }
  }
}
```

| 성별 | 주문 수 | 많은 분류 3개 |
| --- | --- | --- |
| FEMALE | 2433 | Women's Clothing 1903 · Women's Shoes 1136 · Women's Accessories 730 |
| MALE | 2242 | Men's Clothing 1963 · Men's Shoes 921 · Men's Accessories 553 |

분류도 주문마다 여러 개인 배열이라, 분류 버킷의 합은 성별 주문 수보다 큽니다.

</details>

<details>
<summary>4번 풀이</summary>

`aggs`의 `by_day` 안 `aggs`에 한 줄을 더하고, 출력 부분에 열을 더합니다.

```python
            "max_order": {"max": {"field": "taxful_total_price"}},
```

```python
    print(
        f"{day:<10} {b['doc_count']:>7} {b['sales']['value']:>11,.2f}"
        f" {b['avg_order']['value']:>10.2f} {b['items']['value']:>8.0f}"
        f" {b['max_order']['value']:>9.2f}"
    )
```

머리글 줄 끝에도 `  최고 금액`을 더해 열 제목을 맞춥니다. 월요일의 최고 금액은 2250.00입니다. 가장 비싼 주문의 원본 값 2249.92가 `half_float`로 반올림된 값입니다. 다른 요일은 250부터 393까지입니다.

</details>

## 완료 확인

- [ ] `kibana_sample_data_ecommerce`에 주문 4,675건이 들어 있다.
- [ ] 상품 기본 가격의 평균(34.89)과 25%·50% 백분위수를 구했다.
- [ ] `order_id`의 cardinality가 기준에 따라 9536·4711·4674로 달라지고, 실제는 4675인 것을 확인했다.
- [ ] 요일별 terms에서 `size`를 줄이면 빠진 문서가 `sum_other_doc_count`에 들어가는 것을 확인했다.
- [ ] histogram·range 버킷의 문서 수 합이 4,675보다 큰 이유를 설명할 수 있다.
- [ ] 버킷 안에 메트릭과 버킷을 겹쳐 실행했다.
- [ ] `cumulative_sum`과 `sum_bucket`을 실행해 결과를 확인했다.
- [ ] `weekday_report.py`가 요일별 표와 `True`를 출력했다.

## 정리

- 집계는 `_search`에 `aggs`를 더해 요청하고, `size: 0`이면 집계 결과만 받습니다.
- 메트릭 집계는 숫자를, 버킷 집계는 문서 묶음(버킷)을 만듭니다. 둘을 겹치면 그룹별 통계가 됩니다.
- `cardinality`·`percentiles`는 근삿값입니다. 정확도와 비용을 맞바꾸는 설정이 있습니다.
- 배열 필드로 버킷을 나누면 한 문서가 여러 버킷에 들어가 합이 전체보다 커질 수 있습니다.
- 결과를 믿기 전에 `hits.total`, `sum_other_doc_count`, 버킷 합 같은 숫자로 스스로 검증합니다.

## 문제가 생겼을 때

> 📘 개념 [C1. 집계 요청과 응답](concept.md#c1-집계-요청과-응답) · [C4. 버킷 집계 — terms, histogram, range](concept.md#c4-버킷-집계--terms-histogram-range)

| 증상 | 확인할 것 |
| --- | --- |
| `index_not_found_exception … kibana_sample_data_ecommerce` | 샘플 데이터를 넣지 않았습니다. 1절을 합니다. |
| Windows에서 샘플 데이터를 넣는 `curl`이 `Invoke-WebRequest`로 시작하는 빨간 오류를 낸다 | 줄 앞이 `PS C:\…>`로 시작하는 PowerShell 창에서 실행했습니다. Windows PowerShell에서는 `curl`이 다른 명령(`Invoke-WebRequest`)의 별칭이라 옵션을 알아듣지 못합니다. 명령 프롬프트(cmd)를 열어 다시 실행합니다(1장 「문제가 생겼을 때」 첫 줄). |
| Windows에서 `'curl'은(는) 내부 또는 외부 명령…이 아닙니다` | `curl`이 들어 있지 않은 오래된 Windows입니다. 1절의 「Kibana 화면에서 넣기」로 넣습니다. |
| 샘플 데이터를 넣는 `curl`이 `401` 오류를 낸다 | 비밀번호가 틀렸습니다. 명령을 다시 실행해 1장 10절에서 정한 비밀번호를 입력합니다. |
| 샘플 데이터를 넣는 `curl`이 `Request must contain a kbn-xsrf header.` (400) | `-H "kbn-xsrf: true"`가 빠졌습니다. |
| 샘플 데이터를 넣는 `curl`이 연결에 실패한다 | 주소가 `http://localhost:5601`(Kibana)인지, Kibana 터미널이 켜져 있는지 확인합니다. |
| `Fielddata is disabled on [필드]` | text 필드로 집계했습니다. `필드.keyword`를 씁니다. |
| `aggregations`가 응답에 없다 | 본문의 `aggs` 철자, 중괄호 짝을 확인합니다. 중괄호 짝이 틀리면 입력 칸에 빨간 물결 표시가 생기고, 실행해도 요청이 보내지지 않아 앞 요청의 응답이 그대로 남습니다(2장 「문제가 생겼을 때」). |
| `Unknown aggregation type [avgg] did you mean [avg]?` | 집계 종류 이름의 오타입니다. 메시지가 알려 주는 이름으로 고칩니다. |
| terms 결과가 10개만 나온다 | `size` 기본값이 10입니다. 더 필요하면 `size`를 늘립니다. |
| `buckets_path` 오류(`No aggregation … found for path [경로]`) | 경로의 집계 이름이 요청의 이름과 같은지, 형제 파이프라인 집계면 `버킷집계>메트릭` 꼴인지 확인합니다. |
| `cumulative_sum aggregation [이름] must have a histogram, date_histogram or auto_date_histogram as parent` | 부모 파이프라인 집계(`cumulative_sum`, `derivative`)를 `terms` 안에 넣었습니다. `histogram`이나 `date_histogram` 안에 넣습니다. |
| `uv run`에서 `Failed to spawn: labs/…` | 교재 저장소 폴더 밖에서 실행했습니다. 터미널 줄 앞의 경로가 `rag-search-textbook`으로 끝나는지 보고, 아니면 1장 6절처럼 그 폴더로 옮긴 뒤 다시 실행합니다. |
| `weekday_report.py`에서 `연결 실패`·`인증 실패` | 1장 「문제가 생겼을 때」의 `check_es.py` 항목과 같습니다. Elasticsearch가 켜져 있는지, `.env`가 맞는지 확인합니다. |
| `weekday_report.py`에서 `인덱스가 없습니다` | 샘플 데이터를 넣지 않았거나 지웠습니다. 1절을 합니다. |
