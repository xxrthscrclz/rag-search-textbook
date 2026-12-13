# 16장 실습 · 벡터 검색

15장에서 문장을 벡터로 바꿔 보았습니다. 이번 장에서는 문단 1,000개를 bge-m3 벡터로 바꿔 Elasticsearch에 색인하고, 질문 벡터와 가까운 문단을 **kNN 검색**으로 찾습니다. 먼저 숫자 세 개짜리 벡터로 검색 구조를 익힌 뒤, 실제 벡터로 넘어갑니다.

| 파일 | 하는 일 |
| --- | --- |
| [`index_bge_m3.py`](../../labs/16_vector_search/index_bge_m3.py) | 문단 1,000개를 임베딩해 색인 (`--title`: 제목+본문, `--precomputed`: 미리 계산한 벡터) |
| [`vector_search.py`](../../labs/16_vector_search/vector_search.py) | 질문을 임베딩해 kNN 검색 (`--title`: 제목+본문 인덱스에서, `--precomputed`: 미리 계산한 질문 벡터) |
| [`save_embeddings.py`](../../labs/16_vector_search/save_embeddings.py) | (참고) 미리 계산한 벡터 파일을 만든 코드 |

| 이 장에서 만드는 인덱스 | 벡터를 만든 글 |
| --- | --- |
| `knn-lecture-demo` | 손으로 적은 3차원 벡터 (17장에서도 씀) |
| `rag-miracl-ko-bge-m3` | 문단 본문 |
| `rag-miracl-ko-bge-m3-title-body` | 「제목 + 줄바꿈 + 본문」 |

> [!NOTE]
> 원본 강의 자료는 학교 서버의 임베딩 API를 썼습니다. 이 교재는 15장에서 내려받은 **bge-m3를 내 컴퓨터에서** 돌리므로 `.env`에는 1장에서 넣은 Elasticsearch 접속 정보만 있으면 됩니다.
>
> 15장 1절(`uv sync --all-extras`)과 3절(bge-m3 내려받기)을 마친 상태에서 시작합니다. 모델을 돌릴 수 없는 컴퓨터(torch가 설치되지 않는 Intel 맥·macOS 13 이하, 모델 계산이 매우 느리거나 실패할 수 있는 Windows ARM)는 15장 1절처럼 `uv sync --extra ui`를 한 뒤, Python 실습에 `--precomputed`를 붙여 미리 계산한 벡터로 따라 합니다(7절 `save_embeddings.py`만 빼고 모두 됩니다). Elasticsearch와 Kibana를 켜 두고, 명령은 교재 저장소 폴더의 터미널에서 실행합니다. 표시 없는 명령 상자는 Windows와 macOS에서 같습니다.

## 1. Kibana에서 kNN 요청 구조 확인하기

> 📘 개념 [C1. dense_vector 필드 — 벡터를 담는 칸](concept.md#c1-dense_vector-필드--벡터를-담는-칸) · [C2. kNN 검색 — 가까운 이웃 찾기](concept.md#c2-knn-검색--가까운-이웃-찾기)

계산을 눈으로 따라갈 수 있게 직접 만든 **3차원 벡터**를 씁니다. 문서 A는 x축 방향 `[1, 0, 0]`, 문서 B는 y축 방향 `[0, 1, 0]`입니다. Kibana Dev Tools에서 네 요청을 차례로 실행합니다.

```http Kibana
PUT /knn-lecture-demo
{
  "mappings": {
    "properties": {
      "text": { "type": "text" },
      "embedding": {
        "type": "dense_vector",
        "dims": 3,
        "similarity": "cosine",
        "index_options": { "type": "hnsw" }
      }
    }
  }
}

PUT /knn-lecture-demo/_doc/A?refresh=true
{
  "text": "문서 A",
  "embedding": [1.0, 0.0, 0.0]
}

PUT /knn-lecture-demo/_doc/B?refresh=true
{
  "text": "문서 B",
  "embedding": [0.0, 1.0, 0.0]
}

POST /knn-lecture-demo/_search
{
  "knn": {
    "field": "embedding",
    "query_vector": [1.0, 0.0, 0.0],
    "k": 2,
    "num_candidates": 10
  },
  "size": 2,
  "_source": ["text"]
}
```

`index_options`의 `hnsw`는 벡터를 줄이지 않고 그대로 검색에 쓰라는 설정입니다. 적지 않으면 Elasticsearch 8.19는 벡터를 1바이트 정수로 줄인(양자화) 사본으로 검색하므로, 점수가 정확한 값과 조금 달라집니다(개념 C1). 마지막 검색 응답의 `hits.hits` 부분입니다.

```text
"hits" : [
  {
    "_index" : "knn-lecture-demo",
    "_id" : "A",
    "_score" : 1.0,
    "_source" : {
      "text" : "문서 A"
    }
  },
  {
    "_index" : "knn-lecture-demo",
    "_id" : "B",
    "_score" : 0.5,
    "_source" : {
      "text" : "문서 B"
    }
  }
]
```

질문 벡터 `[1, 0, 0]`과 방향이 같은 A가 1위(1.0), 수직인 B가 2위(0.5)입니다. 이제 `query_vector`를 `[0.0, 1.0, 0.0]`으로 바꿔 다시 검색합니다.

```http Kibana
POST /knn-lecture-demo/_search
{
  "knn": {
    "field": "embedding",
    "query_vector": [0.0, 1.0, 0.0],
    "k": 2,
    "num_candidates": 10
  },
  "size": 2,
  "_source": ["text"]
}
```

`_index`와 `_source`는 빼고, 문서마다 한 줄로 줄여 옮겼습니다.

```text
"hits" : [
  { "_id" : "B", "_score" : 1.0, … },
  { "_id" : "A", "_score" : 0.5, … }
]
```

순위가 뒤집혔습니다. kNN은 낱말이 아니라 **벡터의 방향**으로 순위를 매깁니다.

### 점수 읽기

> 📘 개념 [C3. `_score`와 코사인 유사도](concept.md#c3-_score와-코사인-유사도)

수직인 문서의 점수가 0이 아니라 0.5인 이유는 코사인 필드의 `_score`가 `(1 + 코사인 유사도) ÷ 2`이기 때문입니다. 방향이 같으면 코사인 1 → 점수 1.0, 수직이면 코사인 0 → 점수 0.5입니다. `knn-lecture-demo` 인덱스는 17장에서 다시 쓰므로 지우지 않습니다.

## 2. 문단 1,000개를 임베딩해 색인하기

> 📘 개념 [C4. 임베딩을 만들어 색인하기](concept.md#c4-임베딩을-만들어-색인하기) · [C5. 로컬 임베딩의 장단점과 미리 계산한 벡터](concept.md#c5-로컬-임베딩의-장단점과-미리-계산한-벡터)

[`labs/16_vector_search/index_bge_m3.py`](../../labs/16_vector_search/index_bge_m3.py)는 `corpus.jsonl`의 문단 1,000개를 bge-m3 벡터로 바꿔 새 인덱스에 색인합니다. 코드가 길므로 흐름부터 봅니다.

| 순서 | 하는 일 | 코드 |
| --- | --- | --- |
| 0 | Elasticsearch 접속 확인 (오래 계산한 뒤 실패하지 않게 먼저) | `connect()` |
| 1 | 문단 벡터 준비: 모델로 직접 계산하거나 저장소의 파일을 읽음 | `compute_vectors()` / `load_vectors()` |
| 2 | 인덱스 새로 만들기: Nori 분석기, 분류 필드, `dense_vector` 매핑 | `es.indices.create()` |
| 3 | 문단 ID를 `_id`로 삼아 원문·분류·벡터를 함께 200개씩 색인 | `helpers.bulk()` |
| 4 | 다 넣은 뒤 refresh를 한 번만 해서 세그먼트 하나로 만듦 (개념 C2) | `es.indices.refresh()` |

접속 부분은 11장 2절과 같습니다. 인증서 검증을 끄므로(`verify_certs=False`) `ES_URL`이 `localhost`가 아니면 접속하지 않고 멈춥니다. 다른 컴퓨터의 서버에 접속할 때는 `ca_certs`로 인증서를 확인합니다(1장 C13).

```python file=labs/16_vector_search/index_bge_m3.py
"""16장 실습: 문단 1,000개를 bge-m3로 임베딩해 Elasticsearch에 색인한다.

교재 저장소 폴더에서 실행:
    본문만 임베딩해 rag-miracl-ko-bge-m3에 색인:
        uv run labs/16_vector_search/index_bge_m3.py
    제목+본문을 임베딩해 rag-miracl-ko-bge-m3-title-body에 색인:
        uv run labs/16_vector_search/index_bge_m3.py --title
    모델 대신 미리 계산한 벡터 파일로 색인:
        uv run labs/16_vector_search/index_bge_m3.py --precomputed
"""

import argparse
import json
import os
import sys
import time
from pathlib import Path
from urllib.parse import urlparse

import numpy as np
from dotenv import load_dotenv
from elasticsearch import AuthenticationException, Elasticsearch, helpers
from elasticsearch import ConnectionError as ESConnectionError

DATA = Path(__file__).resolve().parents[2] / "data" / "miracl-ko-small"
MODEL_NAME = "BAAI/bge-m3"

# 색인 방식: 이름 → (인덱스 이름, 미리 계산한 벡터 파일, 임베딩에 넣을 글을 만드는 함수)
VARIANTS = {
    "text": ("rag-miracl-ko-bge-m3", "bge-m3-passages-text.npz",
             lambda p: p["text"]),
    "title-text": ("rag-miracl-ko-bge-m3-title-body", "bge-m3-passages-title-text.npz",
                   lambda p: f"{p['title']}\n{p['text']}"),
}

# 제목·본문은 12장과 같은 Nori 분석기(korean_text)로 색인해 둔다.
# 그러면 17장에서 이 인덱스 하나로 BM25 검색과 벡터 검색을 함께 할 수 있다.
SETTINGS = {
    "analysis": {
        "tokenizer": {
            "korean_tokenizer": {"type": "nori_tokenizer", "decompound_mode": "discard"},
        },
        "filter": {
            "noun_pos": {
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
}


def connect():
    """.env의 접속 정보로 Elasticsearch에 접속한다 (1장 check_es.py와 같은 방법)."""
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
        request_timeout=120,  # 벡터가 든 큰 _bulk 요청도 기다린다
    )
    try:
        es.info()
    except AuthenticationException:
        sys.exit("인증 실패: .env의 ES_USERNAME, ES_PASSWORD를 확인하세요.")
    except ESConnectionError:
        sys.exit(f"연결 실패: Elasticsearch가 켜져 있는지, 주소({os.environ['ES_URL']})가 맞는지 확인하세요.")
    return es


def compute_vectors(texts):
    """bge-m3로 직접 계산한다. 모델 패키지는 여기서만 불러와, --precomputed일 때는 읽지 않는다."""
    os.environ.setdefault("DISABLE_SAFETENSORS_CONVERSION", "1")   # 15장: safetensors 사본을 또 받지 않게
    from sentence_transformers import SentenceTransformer

    model = SentenceTransformer(MODEL_NAME)
    print(f"계산 장치: {model.device} · 문단 {len(texts):,}개를 임베딩합니다")
    start = time.perf_counter()
    vectors = model.encode(texts, batch_size=16, normalize_embeddings=True, show_progress_bar=True)
    print(f"임베딩 계산 {time.perf_counter() - start:.1f}초")
    return vectors


def load_vectors(path, passages):
    """미리 계산한 벡터 파일을 읽고, 문단 순서가 corpus.jsonl과 같은지 확인한다."""
    saved = np.load(path)
    if list(saved["ids"]) != [p["docid"] for p in passages]:
        sys.exit(f"{path.name}의 문단 순서가 corpus.jsonl과 다릅니다. 저장소를 최신으로 받으세요.")
    print(f"미리 계산한 벡터를 읽었습니다: {path.name} · {saved['vectors'].shape}")
    return saved["vectors"]


def main():
    parser = argparse.ArgumentParser(description="문단을 bge-m3로 임베딩해 색인한다")
    parser.add_argument("--title", action="store_true", help="제목과 본문을 함께 임베딩한다")
    parser.add_argument("--precomputed", action="store_true", help="모델 대신 미리 계산한 벡터 파일을 쓴다")
    args = parser.parse_args()
    index, vector_file, embedding_input = VARIANTS["title-text" if args.title else "text"]

    with (DATA / "corpus.jsonl").open(encoding="utf-8") as file:
        passages = [json.loads(line) for line in file if line.strip()]
    # 제목별 분류표: {"혼다 미나코": {"topic": "문화·스포츠", "article_type": "인물"}, …}
    facets_by_title = json.loads((DATA / "facets-by-title.json").read_text(encoding="utf-8"))

    es = connect()   # 계산을 시작하기 전에 접속부터 확인한다

    # 1) 문단 벡터 준비: 직접 계산하거나, 저장소에 들어 있는 파일을 읽는다
    if args.precomputed:
        vectors = load_vectors(DATA / "embeddings" / vector_file, passages)
    else:
        vectors = compute_vectors([embedding_input(p) for p in passages])

    # 2) 인덱스를 새로 만든다. 같은 이름이 있으면 지우고 다시 만든다 (이 장에서 만든 인덱스만)
    if es.indices.exists(index=index):
        es.indices.delete(index=index)
        print(f"기존 인덱스를 지웠습니다: {index}")
    es.indices.create(
        index=index,
        settings={**SETTINGS, "refresh_interval": "-1"},   # 다 넣을 때까지 refresh를 미룬다 (4단계)
        mappings={
            "_meta": {"embedding_model": MODEL_NAME, "embedding_input": "title + text" if args.title else "text"},
            "properties": {
                "title": {"type": "text", "analyzer": "korean_text"},
                "text": {"type": "text", "analyzer": "korean_text"},
                "topic": {"type": "keyword"},          # 주제 분류 (17장에서 필터로 쓴다)
                "article_type": {"type": "keyword"},   # 문서 유형 분류
                "embedding": {
                    "type": "dense_vector",
                    "dims": 1024,                       # bge-m3 벡터의 길이
                    "similarity": "cosine",             # 코사인 유사도로 비교한다
                    "index_options": {"type": "hnsw"},  # 벡터를 줄이지 않고 그대로 그래프를 만든다
                },
            },
        },
    )

    # 3) 문단 ID를 _id로 써서 원문·분류·벡터를 함께 넣는다 (12장 BM25 인덱스와 같은 ID)
    actions = (
        {
            "_index": index,
            "_id": p["docid"],
            "_source": {
                "title": p["title"],
                "text": p["text"],
                **facets_by_title[p["title"]],   # topic, article_type
                "embedding": vector.tolist(),
            },
        }
        for p, vector in zip(passages, vectors, strict=True)
    )
    ok, _ = helpers.bulk(es, actions, chunk_size=200)

    # 4) 다 넣은 뒤 한 번만 refresh해 문단 1,000개를 세그먼트 하나로 만든다 (개념 C2).
    #    벡터 그래프가 하나가 되어 kNN 결과가 실행할 때마다 같고, 문단도 corpus.jsonl 순서대로 놓인다
    es.indices.put_settings(index=index, settings={"refresh_interval": None})   # 기본값(1초)으로 되돌린다
    es.indices.refresh(index=index)
    es.indices.forcemerge(index=index, max_num_segments=1)   # 혹시 여러 개로 나뉘었으면 합친다
    print(f"색인 완료 {ok:,}건 · 인덱스 {index}")
    print(f"  {index}의 문서 수: {es.count(index=index)['count']:,}건")
    es.close()


if __name__ == "__main__":
    main()
```

- 제목·본문은 12장과 같은 Nori 분석기(`korean_text`)로도 색인하고, 주제(`topic`)·문서 유형(`article_type`)을 `facets-by-title.json`에서 찾아 함께 넣습니다. 17장에서 이 인덱스 하나로 BM25·kNN·필터를 모두 씁니다.
- `VARIANTS`의 마지막 칸이 **벡터를 만들 때 넣는 글**입니다. 6절에서 `--title`로 바꿔 봅니다.
- `compute_vectors()` 안에서 모델 패키지를 불러오므로 `--precomputed`로 실행하면 모델을 메모리에 올리지 않습니다.

벡터를 준비하는 방법은 두 가지이고, 어느 쪽이든 결과 인덱스는 같습니다. **가)** 를 권장하고, 모델을 설치하지 못했거나 컴퓨터가 느리면 **나)** 로 합니다. 메모리가 8GB인 컴퓨터도 나)가 안전합니다. 가)는 임베딩하는 동안 CPU로 약 3.7GB, Apple Silicon 맥의 GPU로 약 6.5GB까지 쓰기 때문입니다(15장 C5).

### 가) 모델로 직접 계산하기

```bat
uv run labs/16_vector_search/index_bge_m3.py
```

```text
Loading weights: 100%|██████████| 391/391 [00:00<00:00, 74649.41it/s]
계산 장치: mps:0 · 문단 1,000개를 임베딩합니다
Batches: 100%|██████████| 63/63 [01:09<00:00,  1.10s/it]
임베딩 계산 70.9초
색인 완료 1,000건 · 인덱스 rag-miracl-ko-bge-m3
  rag-miracl-ko-bge-m3의 문서 수: 1,000건
```

`Batches`는 문단 1,000개를 16개씩 63묶음으로 나눠 계산하는 진행 막대입니다. 위 출력은 Apple M4 맥의 GPU(`mps:0`)에서 잰 것입니다. 시간은 실행할 때마다 달라 1분에서 2분이 걸렸습니다. 같은 맥에서 CPU만 쓰면 2분에서 3분쯤이었고, 오래된 노트북 CPU라면 더 걸릴 수 있습니다. 다른 프로그램이 컴퓨터를 많이 쓰고 있을 때는 같은 맥의 GPU로도 4분 가까이 걸렸습니다. 이미 인덱스가 있으면 `기존 인덱스를 지웠습니다: rag-miracl-ko-bge-m3` 줄이 더 나오고 새로 만듭니다.

### 나) 미리 계산한 벡터로 색인하기

교재 저장소의 `data/miracl-ko-small/embeddings/`에는 같은 모델로 미리 계산한 벡터 파일이 들어 있습니다(개념 C5). `--precomputed`를 붙이면 모델 없이 파일을 읽어 색인하므로 몇 초면 끝납니다. 가)를 먼저 했다면 `기존 인덱스를 지웠습니다: rag-miracl-ko-bge-m3` 줄이 더 나옵니다.

```bat
uv run labs/16_vector_search/index_bge_m3.py --precomputed
```

```text
미리 계산한 벡터를 읽었습니다: bge-m3-passages-text.npz · (1000, 1024)
색인 완료 1,000건 · 인덱스 rag-miracl-ko-bge-m3
  rag-miracl-ko-bge-m3의 문서 수: 1,000건
```

`(1000, 1024)`는 문단 1,000개 × 숫자 1,024개라는 뜻입니다.

## 3. 색인 결과 확인하기

> 📘 개념 [C4. 임베딩을 만들어 색인하기](concept.md#c4-임베딩을-만들어-색인하기)

Kibana에서 문서 수, 매핑, 문단 한 건을 확인합니다. 문단 문서에는 숫자 1,024개가 들어 있어 화면이 길어지므로 `_source_excludes`로 벡터를 빼고 봅니다. `#`은 주소에서 특별한 뜻이 있으므로 `%23`으로 적습니다(12장).

```http Kibana
GET /rag-miracl-ko-bge-m3/_count

GET /rag-miracl-ko-bge-m3/_mapping

GET /rag-miracl-ko-bge-m3/_doc/64649%233?_source_excludes=embedding
```

`_count`는 `"count" : 1000`입니다. `_mapping` 응답의 앞부분에서 어떤 모델로 무엇을 임베딩했는지 적은 메모(`_meta`)를 확인합니다.

```text
{
  "rag-miracl-ko-bge-m3" : {
    "mappings" : {
      "_meta" : {
        "embedding_model" : "BAAI/bge-m3",
        "embedding_input" : "text"
      },
```

같은 응답 아래쪽에서 `embedding`이 `"type" : "dense_vector"`, `"dims" : 1024`, `"index_options"`의 `"type" : "hnsw"`인지 확인합니다. 문단 한 건의 응답입니다.

```text
{
  "_index" : "rag-miracl-ko-bge-m3",
  "_id" : "64649#3",
  "_version" : 1,
  "_seq_no" : 238,
  "_primary_term" : 1,
  "found" : true,
  "_source" : {
    "title" : "혼다 미나코",
    "text" : "1967년 7월 31일 오전 11시 17분 도쿄도 이타바시 구 가미아카쓰카 정(현 나리마스)의 나리마스 산원에서 체중 2.76kg로 태어났다. 출생에 관해서는 라디오에서 방송된 그날 태어난 신생아를 소개하는 코너에서였다. 이 방송은 전국에서 수신가능했다. 당시 그녀는 도쿄 도 가쓰시카 구 시바마타에 살았지만, 유아였을 무렵 사이타마현 아사카 시로 이사해 이 곳의 아사카 시라유리 유치원생으로 입학한 후, 줄곧 아사카 시에서 생활했다.",
    "topic" : "문화·스포츠",
    "article_type" : "인물"
  }
}
```

`_id`가 12장 BM25 인덱스와 같은 문단 ID이고, 제목·본문·분류가 들어 있습니다. `_seq_no`는 색인 순서라 실행마다 다를 수 있습니다. 이어서 두 분류에 어떤 값이 몇 문단씩 들어갔는지 집계합니다.

```http Kibana
GET /rag-miracl-ko-bge-m3/_search
{
  "size": 0,
  "aggs": {
    "topics": { "terms": { "field": "topic" } },
    "article_types": { "terms": { "field": "article_type" } }
  }
}
```

응답의 `buckets`를 표로 옮기면 다음과 같습니다.

| 분류 | 값과 문단 수 |
| --- | --- |
| `topic` (주제) | 과학·기술 252 · 역사·정치 249 · 문화·스포츠 192 · 지리·장소 192 · 사회·제도 114 · 미분류 1 |
| `article_type` (문서 유형) | 장소 323 · 인물 220 · 기관·단체 132 · 개념·제도 120 · 사건·대회 107 · 작품 71 · 미분류 27 |

17장에서 이 분류로 검색 범위를 좁힙니다.

## 4. 질문으로 kNN 검색하기

> 📘 개념 [C2. kNN 검색 — 가까운 이웃 찾기](concept.md#c2-knn-검색--가까운-이웃-찾기) · [C3. `_score`와 코사인 유사도](concept.md#c3-_score와-코사인-유사도)

[`labs/16_vector_search/vector_search.py`](../../labs/16_vector_search/vector_search.py)는 질문을 **문단과 같은 모델, 같은 정규화**로 임베딩하고, 그 벡터를 `knn.query_vector`에 넣어 검색합니다. 1절 Kibana 요청의 JSON이 Python에서는 `es.search()`의 `knn=` 인자가 됩니다.

```python file=labs/16_vector_search/vector_search.py
"""16장 실습: 질문을 bge-m3로 임베딩하고, 색인한 문단 벡터에서 kNN 검색을 한다.

교재 저장소 폴더에서 실행:
    uv run labs/16_vector_search/vector_search.py
    uv run labs/16_vector_search/vector_search.py --question "인간의 몸에는 몇 개의 뼈가 있는가?"
    제목+본문으로 임베딩한 인덱스(rag-miracl-ko-bge-m3-title-body)에서 찾기:
        uv run labs/16_vector_search/vector_search.py --title
    질문 벡터를 미리 계산한 파일에서 찾기 (평가 질문 50개만):
        uv run labs/16_vector_search/vector_search.py --precomputed
"""

import argparse
import os
import sys
from pathlib import Path
from urllib.parse import urlparse

import numpy as np
from dotenv import load_dotenv
from elasticsearch import AuthenticationException, Elasticsearch, NotFoundError
from elasticsearch import ConnectionError as ESConnectionError

DATA = Path(__file__).resolve().parents[2] / "data" / "miracl-ko-small"
QUESTION = "혼다 미나코의 출생 병원은 어디인가요?"
INDEX = "rag-miracl-ko-bge-m3"                    # 본문만 임베딩한 인덱스 (2절)
TITLE_INDEX = "rag-miracl-ko-bge-m3-title-body"   # 제목+본문으로 임베딩한 인덱스 (6절, --title)


def connect():
    """.env의 접속 정보로 Elasticsearch에 접속한다 (1장 check_es.py와 같은 방법)."""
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
    return es


def embed_question(question, precomputed):
    """질문 벡터를 만든다. 문단을 색인할 때와 같은 모델, 같은 정규화를 써야 비교할 수 있다."""
    if precomputed:
        saved = np.load(DATA / "embeddings" / "bge-m3-queries.npz")
        for text, vector in zip(saved["texts"], saved["vectors"]):
            if text == question:
                return vector.tolist()
        sys.exit("미리 계산한 벡터는 queries.jsonl의 질문 50개에만 있습니다. --precomputed를 빼고 실행하세요.")

    os.environ.setdefault("DISABLE_SAFETENSORS_CONVERSION", "1")   # 15장: safetensors 사본을 또 받지 않게
    from sentence_transformers import SentenceTransformer

    model = SentenceTransformer("BAAI/bge-m3")
    return model.encode(question, normalize_embeddings=True).tolist()


def main():
    parser = argparse.ArgumentParser(description="질문 벡터로 kNN 검색을 한다")
    parser.add_argument("--question", default=QUESTION)
    parser.add_argument("--title", action="store_true", help="제목+본문으로 임베딩한 인덱스에서 찾는다")
    parser.add_argument("--precomputed", action="store_true", help="질문 벡터를 미리 계산한 파일에서 찾는다")
    args = parser.parse_args()
    index = TITLE_INDEX if args.title else INDEX

    es = connect()   # 모델을 불러오기 전에 접속부터 확인한다
    query_vector = embed_question(args.question, args.precomputed)

    try:
        response = es.search(
            index=index,
            knn={
                "field": "embedding",
                "query_vector": query_vector,   # 1,024개의 숫자
                "k": 5,                         # 가까운 문단 5개를 찾는다
                "num_candidates": 50,           # 샤드마다 후보 50개를 살펴본다
            },
            size=5,
            source=["title", "text"],
        )
    except NotFoundError:
        sys.exit(f"인덱스 {index}가 없습니다. index_bge_m3.py{' --title' if args.title else ''}로 먼저 색인하세요.")
    es.close()

    print(f"질문: {args.question}")
    print(f"인덱스: {index}\n")
    for rank, hit in enumerate(response["hits"]["hits"], start=1):
        cosine = 2 * hit["_score"] - 1   # cosine 유사도의 _score는 (1 + 코사인) / 2
        print(f"{rank}위 {hit['_id']} {hit['_source']['title']} · 점수 {hit['_score']:.6f} (코사인 {cosine:.4f})")
        print(f"   {hit['_source']['text']}")


if __name__ == "__main__":
    main()
```

기본 질문은 **「혼다 미나코의 출생 병원은 어디인가요?」**입니다.

```bat
uv run labs/16_vector_search/vector_search.py
```

```text
질문: 혼다 미나코의 출생 병원은 어디인가요?
인덱스: rag-miracl-ko-bge-m3

1위 64649#0 혼다 미나코 · 점수 0.784487 (코사인 0.5690)
   혼다 미나코.(, 본명: 구도 미나코(), 1967년 7월 31일 ~ 2005년 11월 6일)는 일본의 가수이다. 그녀는 영국의 음악 그룹, 퀸의 브라이언 메이(Brian May)이나 게리 무어(Gary Moore) 등 다른 나라 뮤지션과 함께 일을 했던 적이 있다. 급성 골수성 백혈병으로 사망했다.
2위 64649#3 혼다 미나코 · 점수 0.748337 (코사인 0.4967)
   1967년 7월 31일 오전 11시 17분 도쿄도 이타바시 구 가미아카쓰카 정(현 나리마스)의 나리마스 산원에서 체중 2.76kg로 태어났다. 출생에 관해서는 라디오에서 방송된 그날 태어난 신생아를 소개하는 코너에서였다. 이 방송은 전국에서 수신가능했다. 당시 그녀는 도쿄 도 가쓰시카 구 시바마타에 살았지만, 유아였을 무렵 사이타마현 아사카 시로 이사해 이 곳의 아사카 시라유리 유치원생으로 입학한 후, 줄곧 아사카 시에서 생활했다.
3위 193997#2 미나모토노 요리이에 · 점수 0.732568 (코사인 0.4651)
   1182년(주에이 원년) 음력 8월 12일, 미나모토노 요리이에는 가마쿠라 히키가타니에 살던 고케닌 히키 요시카즈(比企能員)의 저택에서 태어났다. 아명은 반슈(萬壽). 어머니는 그 유명한 호조 마사코로 아버지 요리토모가 다이라노 기요모리에 의해 이즈에 유배됐던 시절 결혼해 둘 사이에는 이미 장녀 오오히메(大姬)가 있었다. 그가 태어날 당시 아비 요리토모의 나이는 36세였고 다이라 씨들을 몰아내고 가마쿠라에 개선한지 3년 만에 어렵게 얻은 첫 아들로, 태어나면서부터 주위의 축복을 한몸에 받았다.
4위 64649#28 혼다 미나코 · 점수 0.731186 (코사인 0.4624)
   혼다는 여성만으로 구성된 록밴드를 구상해 도쿄와 오사카 등지에서 오디션을 보았고, 1988년 1월“MINAKO with WILD CATS”를 결성했다. 그녀와 이 같은 시도를 하게된 배경에는 아이돌이라는 이미지에서 벗어나려는 욕구와 해외 록스타와의 공연 및 국내의 밴드품의 영향이 컸다.
5위 64649#5 혼다 미나코 · 점수 0.729270 (코사인 0.4585)
   1983년 4월 도쿄 도 기타 구의 도쿄 세이토쿠 대학 부속 고등학교에 입학한다. 동년 7월 하라주쿠를 배외하다가, 쇼조타이(少女隊/소녀대)의 멤버를 탐색하고 있던 본도 기획의 스텝에 스카우트 되어 연예계에 입문한다. 사장이었던 다카스기 게이지는 본도 기획이 도산한 후에도 혼다 미나코의 성공에 힘입어 재기에 성공한다.
```

- 다섯 문단 중 네 개가 혼다 미나코 문서의 문단입니다. 3위 `193997#2`는 다른 인물(미나모토노 요리이에)이 「태어났다」는 문단인데, 질문의 「출생」과 뜻이 가까워 올라왔습니다. 낱말이 아니라 뜻으로 찾기 때문에 생기는 결과입니다.
- 1위 `64649#0`은 인물 소개 문단이라 **출생 병원이 없습니다.** 답이 있는 `64649#3`(나리마스 산원)은 2위입니다. 6절에서 이 순위를 바꿔 봅니다.
- `점수`는 Elasticsearch의 `_score`이고, 괄호 안은 `2 × 점수 − 1`로 되돌린 코사인 유사도입니다.
- 이 장의 출력 예시에 옮긴 문단 본문은 한국어 위키백과 글이라 CC BY-SA 3.0을 따릅니다(출처는 12장 C2).

> [!TIP]
> 모델을 설치하지 못했다면 `--precomputed`를 붙입니다. 저장소의 `bge-m3-queries.npz`에서 같은 질문의 벡터를 찾아 씁니다. 평가 질문 50개(`queries.jsonl`)에만 벡터가 있으므로, 목록에 없는 질문을 넣으면 `미리 계산한 벡터는 queries.jsonl의 질문 50개에만 있습니다.`라고 알려 주고 끝납니다.

## 5. 다른 질문으로 결과 비교하기

> 📘 개념 [C3. `_score`와 코사인 유사도](concept.md#c3-_score와-코사인-유사도)

`queries.jsonl`에서 고른 세 질문으로 검색하고, **1위 문단의 ID와 점수**, 그리고 **본문에 답이 있는지** 기록합니다. 혼다 미나코 질문은 4절에서 했으므로 나머지 두 질문을 `--question`으로 바꿔 실행합니다.

```bat
uv run labs/16_vector_search/vector_search.py --question "수원지로부터 필요한 수량을 취입하는 과정은 무엇인가요?"
uv run labs/16_vector_search/vector_search.py --question "인간의 몸에는 몇 개의 뼈가 있는가?"
```

출력에서 1위 줄과 그 본문만 옮깁니다.

```text
1위 544622#5 상수도 · 점수 0.880413 (코사인 0.7608)
   취수(Intake)란 수원지로부터 필요한 수량을 취입하는 과정을 말한다.
```

```text
1위 1448543#2 인체 뼈 목록 · 점수 0.889131 (코사인 0.7783)
   사람의 몸을 이루는 뼈의 수는 개인 차가 있을 수 있지만 일반적으로 성인은 206개(80+126=206개), 갓 태어났을 때는 270개이다. 뼈의 갯수에는 남녀 차이가 없다.
```

| 질문 | 1위 문단 | 점수 | 본문에 답이 있는가 |
| --- | --- | ---: | --- |
| 수원지로부터 필요한 수량을 취입하는 과정은 무엇인가요? | `544622#5` | 0.880413 | 있음: 취수 |
| 혼다 미나코의 출생 병원은 어디인가요? | `64649#0` | 0.784487 | 없음: 인물 소개 |
| 인간의 몸에는 몇 개의 뼈가 있는가? | `1448543#2` | 0.889131 | 있음: 성인 206개, 신생아 270개 |

두 질문은 1위에 답이 있고, 혼다 미나코 질문만 답이 2위에 있습니다.

## 6. 제목과 본문을 함께 임베딩하기

> 📘 개념 [C6. 제목을 붙여 임베딩하기](concept.md#c6-제목을-붙여-임베딩하기)

출생 병원 문단 `64649#3`은 본문에 「혼다 미나코」라는 이름이 없습니다. 문단 앞에 제목을 붙여 임베딩한 인덱스를 따로 만들어 비교합니다. `--title`을 붙이면 `VARIANTS["title-text"]`를 써서 임베딩 입력을 `f"{p['title']}\n{p['text']}"`로 바꾸고, 새 인덱스 `rag-miracl-ko-bge-m3-title-body`에 색인합니다. 저장하는 제목·본문과 문서 ID는 그대로입니다.

```bat
uv run labs/16_vector_search/index_bge_m3.py --title
```

2절에서 나)로 했다면 `--title --precomputed`로 실행합니다. 다음은 `--title --precomputed`의 출력입니다. `--title`만 붙이면 2절 가)처럼 진행 막대가 먼저 나오고 마지막 두 줄은 같습니다.

```text
미리 계산한 벡터를 읽었습니다: bge-m3-passages-title-text.npz · (1000, 1024)
색인 완료 1,000건 · 인덱스 rag-miracl-ko-bge-m3-title-body
  rag-miracl-ko-bge-m3-title-body의 문서 수: 1,000건
```

같은 세 질문을 새 인덱스에서 다시 검색합니다. `vector_search.py`도 `index_bge_m3.py`처럼 `--title`을 붙이면 `rag-miracl-ko-bge-m3-title-body`를 검색합니다. 모델을 설치하지 못했다면 4절처럼 `--precomputed`도 붙입니다.

```bat
uv run labs/16_vector_search/vector_search.py --title --question "수원지로부터 필요한 수량을 취입하는 과정은 무엇인가요?"
uv run labs/16_vector_search/vector_search.py --title --question "혼다 미나코의 출생 병원은 어디인가요?"
uv run labs/16_vector_search/vector_search.py --title --question "인간의 몸에는 몇 개의 뼈가 있는가?"
```

혼다 미나코 질문의 결과입니다(본문은 앞부분만 옮김).

```text
질문: 혼다 미나코의 출생 병원은 어디인가요?
인덱스: rag-miracl-ko-bge-m3-title-body

1위 64649#3 혼다 미나코 · 점수 0.845293 (코사인 0.6906)
   1967년 7월 31일 오전 11시 17분 도쿄도 이타바시 구 가미아카쓰카 정(현 나리마스)의 나리마스 …
2위 64649#0 혼다 미나코 · 점수 0.789499 (코사인 0.5790)
   혼다 미나코.(, 본명: 구도 미나코(), 1967년 7월 31일 ~ 2005년 11월 6일)는 일본의 …
3위 64649#19 혼다 미나코 · 점수 0.788269 (코사인 0.5765)
   2004년 말 무렵부터 감기와 비슷한 증상이 좀처럼 낫지 않아 2005년 1월 병원에서 정밀 검사 결과 …
4위 64649#5 혼다 미나코 · 점수 0.782152 (코사인 0.5643)
   1983년 4월 도쿄 도 기타 구의 도쿄 세이토쿠 대학 부속 고등학교에 입학한다. 동년 7월 하라주쿠를 …
5위 64649#7 혼다 미나코 · 점수 0.755278 (코사인 0.5106)
   1985년 4월 20일 도시바 EMI부터《살의의 방카스》란 싱글로 데뷔한다. 캐치프레이즈는“미나코, 당 …
```

| 질문 | 본문 색인 1위 | 점수 | 제목+본문 색인 1위 | 점수 | 답이 있는가 |
| --- | --- | ---: | --- | ---: | --- |
| 수원지로부터 필요한 수량을 취입하는 과정은 무엇인가요? | `544622#5` | 0.880413 | `544622#5` | 0.854284 | 둘 다 있음: 취수 |
| 혼다 미나코의 출생 병원은 어디인가요? | `64649#0` | 0.784487 | `64649#3` | 0.845293 | 본문 색인 없음 → 제목+본문 있음: 나리마스 산원 |
| 인간의 몸에는 몇 개의 뼈가 있는가? | `1448543#2` | 0.889131 | `1448543#2` | 0.898352 | 둘 다 있음: 성인 206개, 신생아 270개 |

- 혼다 미나코 질문에서 근거 문단 `64649#3`이 **2위(0.748337) → 1위(0.845293)**로 올라왔습니다. 제목이 빠진 문맥을 채웠기 때문입니다.
- 나머지 두 질문은 1위가 그대로입니다. 수원지 질문은 점수가 조금 내려갔습니다. 본문이 질문과 거의 같은 문장(「수원지로부터 필요한 수량을 취입하는 과정」)이라, 제목 「상수도」를 더하면 벡터가 오히려 그 문장에서 조금 멀어진 것으로 볼 수 있습니다. 점수만 보지 말고 **답이 있는 문단의 순위**를 봅니다.

> [!NOTE]
> 원본 강의 자료의 표(학교 서버로 실행)와 비교하면 1위 문단은 모두 같고, 점수는 0.002 안팎으로 다릅니다(예: 0.878864 대 0.880413). 원본 강의 자료의 인덱스는 기본값(양자화, 개념 C1)으로 만들었고, 임베딩을 계산한 서버도 달랐습니다. 원본 강의 자료의 검색 코드는 `k=6`, `size=5`였는데, 이 교재는 표의 설명대로 `k=5`, `size=5`로 맞췄습니다.

## 7. (참고) 미리 계산한 벡터 파일 만들기

> 📘 개념 [C5. 로컬 임베딩의 장단점과 미리 계산한 벡터](concept.md#c5-로컬-임베딩의-장단점과-미리-계산한-벡터)

`--precomputed`로 읽은 파일은 [`labs/16_vector_search/save_embeddings.py`](../../labs/16_vector_search/save_embeddings.py)로 만들었습니다. **실행할 필요는 없습니다.** 실행하면 저장소의 파일을 내 컴퓨터에서 계산한 값으로 덮어씁니다.

```python file=labs/16_vector_search/save_embeddings.py
"""16장 참고: 저장소에 들어 있는 「미리 계산한 벡터」 파일을 만든 코드.

교재 저장소 폴더에서 실행 (저장소의 파일을 내 컴퓨터에서 계산한 값으로 덮어씁니다):
    uv run labs/16_vector_search/save_embeddings.py

만드는 파일 (data/miracl-ko-small/embeddings/)
    bge-m3-passages-text.npz        문단 1,000개 · 본문만 임베딩
    bge-m3-passages-title-text.npz  문단 1,000개 · 「제목 + 줄바꿈 + 본문」 임베딩
    bge-m3-queries.npz              평가 질문 50개
"""

import json
import os
import time
from pathlib import Path

import numpy as np

# 모델을 불러오기 전에 둔다 (15장: safetensors 사본을 또 받지 않게 하는 설정)
os.environ.setdefault("DISABLE_SAFETENSORS_CONVERSION", "1")

from sentence_transformers import SentenceTransformer

DATA = Path(__file__).resolve().parents[2] / "data" / "miracl-ko-small"
OUT = DATA / "embeddings"
MODEL_NAME = "BAAI/bge-m3"


def read_jsonl(path):
    with path.open(encoding="utf-8") as file:
        return [json.loads(line) for line in file if line.strip()]


def encode(model, texts):
    start = time.perf_counter()
    vectors = model.encode(texts, batch_size=16, normalize_embeddings=True, show_progress_bar=True)
    print(f"  {len(texts):,}개 · {time.perf_counter() - start:.1f}초")
    return vectors.astype(np.float32)


passages = read_jsonl(DATA / "corpus.jsonl")
queries = read_jsonl(DATA / "queries.jsonl")
model = SentenceTransformer(MODEL_NAME)
OUT.mkdir(exist_ok=True)

# 문단 벡터 두 가지. ids의 순서가 vectors의 행 순서다 (corpus.jsonl 순서 그대로)
for name, make_input in [
    ("text", lambda p: p["text"]),
    ("title-text", lambda p: f"{p['title']}\n{p['text']}"),
]:
    print(f"문단 임베딩 ({name})")
    np.savez(
        OUT / f"bge-m3-passages-{name}.npz",
        ids=np.array([p["docid"] for p in passages]),
        vectors=encode(model, [make_input(p) for p in passages]),
        model=np.array(MODEL_NAME),
    )

# 질문 벡터. 질문 문장도 함께 저장해 두면 문장으로 찾아 쓸 수 있다
print("질문 임베딩")
np.savez(
    OUT / "bge-m3-queries.npz",
    ids=np.array([q["query_id"] for q in queries]),
    texts=np.array([q["text"] for q in queries]),
    vectors=encode(model, [q["text"] for q in queries]),
    model=np.array(MODEL_NAME),
)

for path in sorted(OUT.glob("*.npz")):
    print(f"{path.name}  {path.stat().st_size / 1024 / 1024:.1f}MB")
```

```text
문단 임베딩 (text)
  1,000개 · 58.8초
문단 임베딩 (title-text)
  1,000개 · 68.3초
질문 임베딩
  50개 · 1.9초
bge-m3-passages-text.npz  3.9MB
bge-m3-passages-title-text.npz  3.9MB
bge-m3-queries.npz  0.2MB
```

진행 막대(`Batches`) 줄은 생략했습니다. Apple M4 맥에서 잰 시간이며 실행할 때마다 달라집니다(같은 맥에서 문단 1,000개를 한 번 임베딩하는 데 1~2분, 다른 프로그램이 컴퓨터를 많이 쓸 때는 4분쯤).

- `np.savez()`는 이름 붙인 배열 여러 개를 `.npz` 파일 하나에 저장하고, `np.load()`로 읽으면 `saved["ids"]`, `saved["vectors"]`처럼 이름으로 꺼냅니다.
- 벡터와 함께 **문단 ID 목록**과 **모델 이름**을 저장해 두어야, 읽는 쪽에서 순서와 모델이 맞는지 확인할 수 있습니다.
- 질문 파일에는 질문 문장(`texts`)도 저장해 두어, `vector_search.py --precomputed`가 문장으로 벡터를 찾습니다.

## 직접 해보기

> 📘 개념 [C1. dense_vector 필드 — 벡터를 담는 칸](concept.md#c1-dense_vector-필드--벡터를-담는-칸) · [C2. kNN 검색 — 가까운 이웃 찾기](concept.md#c2-knn-검색--가까운-이웃-찾기) · [C6. 제목을 붙여 임베딩하기](concept.md#c6-제목을-붙여-임베딩하기)

1. 1절의 `knn-lecture-demo`에 `query_vector`를 `[1.0, 1.0, 0.0]`(A와 B의 한가운데)과 `[-1.0, 0.0, 0.0]`(A의 정반대)으로 바꿔 검색해 보세요. 점수를 예상하고 확인해 보세요.
2. 1절의 검색에서 `"k": 5, "num_candidates": 3`으로 바꾸면 어떻게 되나요?
3. 평가 질문 「이슬람의 성지는 어디인가요?」를 두 인덱스에서 검색하고, 상위 5개 가운데 정답지에서 관련 있다고 표시한 문단이 몇 개인지 세어 보세요. 정답지는 14장 1절처럼 VS Code에서 `data/miracl-ko-small/qrels.jsonl`을 열고 `"1052"`(이 질문의 ID)를 찾아, `relevance`가 1인 줄을 봅니다. 제목을 붙인 효과가 혼다 미나코 질문만큼 큰가요?

<details>
<summary>1번 풀이</summary>

```text
[1.0, 1.0, 0.0]  → A 0.8535534, B 0.8535534
[-1.0, 0.0, 0.0] → B 0.5, A 0.0
```

`[1, 1, 0]`은 A·B와 모두 45°를 이루므로 코사인 유사도가 0.7071로 같고, 점수는 (1 + 0.7071) ÷ 2 = 0.8535534로 동점입니다. 코사인은 방향만 보므로 `[1, 1, 0]`의 길이가 1이 아니어도 됩니다. `[-1, 0, 0]`은 A와 정반대(코사인 -1)라 점수 0.0, B와는 수직이라 0.5입니다. 점수가 가장 낮아도 k개를 채워야 하므로 결과에는 나옵니다. 아주 먼 문서를 빼는 방법은 17장에서 봅니다.

</details>

<details>
<summary>2번 풀이</summary>

```text
"type" : "illegal_argument_exception",
"reason" : "[num_candidates] cannot be less than [k]"
```

상태 코드 400 오류가 납니다. 샤드마다 후보 `num_candidates`개를 모은 뒤 그중 가까운 `k`개를 고르므로, 후보가 `k`보다 적을 수 없습니다.

</details>

<details>
<summary>3번 풀이</summary>

```bat
uv run labs/16_vector_search/vector_search.py --question "이슬람의 성지는 어디인가요?"
uv run labs/16_vector_search/vector_search.py --title --question "이슬람의 성지는 어디인가요?"
```

```text
질문: 이슬람의 성지는 어디인가요?
인덱스: rag-miracl-ko-bge-m3
1위 9859#1 무함마드 · 점수 0.827228 (코사인 0.6545)
2위 12519#0 예루살렘 · 점수 0.806476 (코사인 0.6130)
3위 9224#2 이슬람교 · 점수 0.802442 (코사인 0.6049)
4위 167513#0 바위의 돔 · 점수 0.801783 (코사인 0.6036)
5위 12766#36 이스라엘 · 점수 0.800642 (코사인 0.6013)

질문: 이슬람의 성지는 어디인가요?
인덱스: rag-miracl-ko-bge-m3-title-body
1위 9859#1 무함마드 · 점수 0.832524 (코사인 0.6650)
2위 9224#2 이슬람교 · 점수 0.815964 (코사인 0.6319)
3위 12519#0 예루살렘 · 점수 0.809807 (코사인 0.6196)
4위 12766#36 이스라엘 · 점수 0.800482 (코사인 0.6010)
5위 167513#0 바위의 돔 · 점수 0.793281 (코사인 0.5866)
```

문단 본문 줄은 빼고 순위 줄만 옮겼습니다. 정답지에서 질문 `1052`와 관련 있는 문단은 `9859#1`, `9224#2`, `12766#36`, `142269#6`, `348655#0`입니다. 두 인덱스 모두 상위 5개에 그중 3개(`9859#1`, `9224#2`, `12766#36`)가 들어 있고 1위도 같습니다. 이 질문의 문단들은 본문에 「이슬람」, 「메카」 같은 말이 이미 있어 제목이 보탤 문맥이 적습니다. 제목 붙이기의 효과는 **본문에 주제가 빠진 문단**에서 크고, 질문마다 다릅니다. 그래서 몇 개 질문이 아니라 평가 질문 전체를 정답지로 채점해 비교해야 합니다. 질문 50개의 kNN 상위 10건을 14장의 방법으로 채점하면 nDCG@10은 본문 색인 0.8214, 제목+본문 색인 0.8263이고, Recall@10은 오히려 본문 색인(0.9736)이 제목+본문 색인(0.9659)보다 조금 높습니다. 17장 12절의 `compare_methods.py`에서 `INDEX`만 `rag-miracl-ko-bge-m3`로 바꿔 `--no-rerank`로 실행하면 kNN 줄에서 본문 색인의 값을 확인할 수 있습니다(17장을 마친 뒤 해 보고, 확인했으면 되돌립니다).

</details>

## 완료 확인

- [ ] `knn-lecture-demo`에서 질문 벡터를 바꾸면 A·B의 순위가 뒤집히고, 수직인 문서의 점수가 0.5인 이유를 설명할 수 있다.
- [ ] `rag-miracl-ko-bge-m3`의 문서 수가 1,000이고, 매핑의 `embedding`이 `dense_vector`, `dims` 1024다.
- [ ] `vector_search.py`가 혼다 미나코 질문에 대해 5개 문단과 점수·코사인을 출력했다.
- [ ] 세 질문의 1위 문단과 답이 있는지를 표로 기록했다.
- [ ] `rag-miracl-ko-bge-m3-title-body`를 만들고, 혼다 미나코 질문에서 `64649#3`이 1위로 올라온 것을 확인했다.

## 정리

- 벡터는 `dense_vector` 필드(`dims` 1024, `cosine`, `hnsw`)에 원문·분류와 함께, BM25 인덱스와 같은 문단 ID로 색인했습니다.
- kNN 검색은 질문을 같은 모델로 임베딩해 `knn.query_vector`에 넣고, `k`·`num_candidates`로 찾을 개수와 살펴볼 후보 수를 정합니다.
- 코사인 필드의 `_score`는 `(1 + 코사인) ÷ 2`입니다.
- 문단 임베딩은 시간이 걸리므로 한 번 계산해 파일로 저장해 두고 다시 쓸 수 있습니다.
- 문단 앞에 제목을 붙여 임베딩하면 본문에 빠진 문맥이 채워져, 답이 있는 문단이 위로 올라올 수 있습니다.

## 문제가 생겼을 때

> 📘 개념 [C5. 로컬 임베딩의 장단점과 미리 계산한 벡터](concept.md#c5-로컬-임베딩의-장단점과-미리-계산한-벡터)

| 증상 | 확인할 것 |
| --- | --- |
| `PUT /knn-lecture-demo`에서 `resource_already_exists_exception` | 1절을 다시 하면서 인덱스를 또 만들려 했습니다. 이미 있으므로 이 요청은 건너뛰고 다음 요청부터 실행합니다. 처음부터 다시 만들려면 `DELETE /knn-lecture-demo`를 먼저 실행하고, 17장에서도 쓰므로 1절의 네 요청으로 다시 만들어 둡니다. |
| `uv run`에서 `Failed to spawn: labs/…` | 교재 저장소 폴더 밖에서 실행했습니다. 터미널 줄 앞의 경로가 `rag-search-textbook`으로 끝나는지 보고, 아니면 15장 1절처럼 그 폴더로 옮긴 뒤 다시 실행합니다. |
| `연결 실패`·`인증 실패`·`내 컴퓨터(localhost)에만 접속합니다` | 1장 「문제가 생겼을 때」의 `check_es.py` 항목과 같습니다. Elasticsearch가 켜져 있는지, `.env`의 `ES_URL`이 `https://localhost:9200`이고 `ES_PASSWORD`가 맞는지 확인합니다. 실습 코드는 모델로 계산하기 전에 접속부터 확인하므로, 오래 계산한 뒤에 실패하지는 않습니다. |
| `ModuleNotFoundError: No module named 'sentence_transformers'` | `uv sync --all-extras`를 실행합니다(15장 1절). 모델을 돌릴 수 없는 컴퓨터이거나 당장 진행하려면 `--precomputed`를 붙입니다. |
| `ModuleNotFoundError: No module named 'numpy'` | 추가 패키지가 하나도 설치되지 않았습니다. `uv sync --all-extras`를, 모델을 돌릴 수 없는 컴퓨터는 `uv sync --extra ui`를 실행합니다(15장 1절). |
| 임베딩이 몇 분이 지나도 끝나지 않는다 | CPU만 쓰는 컴퓨터는 오래 걸립니다. 문단 1,000개를 임베딩하는 동안 메모리도 많이 쓰므로(15장 C5) 다른 프로그램을 닫습니다. `Batches` 진행 막대가 움직이면 기다리고, 급하면 `Ctrl`+`C`로 멈춘 뒤 `--precomputed`로 색인합니다. |
| Apple Silicon 맥에서 `RuntimeError: MPS backend out of memory`로 멈춘다 | GPU(`mps`)가 쓸 수 있는 메모리 한도를 넘었습니다. 문단 1,000개를 GPU로 임베딩하면 약 6.5GB까지 씁니다(15장 C5). 브라우저 등 다른 프로그램을 닫고 다시 실행합니다. 그래도 같으면 `--precomputed`로 색인합니다. 오류 끝의 `PYTORCH_MPS_HIGH_WATERMARK_RATIO=0.0` 안내는 따르지 않습니다. 메모리 한도를 없애 컴퓨터 전체가 멈출 수 있기 때문입니다. |
| `인덱스 rag-miracl-ko-bge-m3가 없습니다.` 또는 `인덱스 rag-miracl-ko-bge-m3-title-body가 없습니다.` | 앞의 것은 2절 색인을 먼저 합니다. 뒤의 것(`--title`로 검색할 때)은 6절처럼 `index_bge_m3.py --title`로 색인합니다. |
| `…의 문단 순서가 corpus.jsonl과 다릅니다.` | 데이터 파일과 벡터 파일이 서로 다른 판입니다. 저장소를 최신으로 받거나, `--precomputed` 없이 직접 계산합니다. |
| `zsh: no matches found: …?` 또는 `error: unrecognized arguments` | `--question` 뒤의 질문을 큰따옴표로 감싸지 않았습니다. 따옴표가 없으면 띄어쓰기마다 다른 인자로 나뉘고, macOS 터미널(zsh)은 `?`가 든 낱말을 파일 이름 패턴으로 읽습니다. 교재의 명령처럼 질문 전체를 큰따옴표(`"…"`)로 감쌉니다. |
| `미리 계산한 벡터는 queries.jsonl의 질문 50개에만 있습니다.` | 직접 지은 질문은 모델로 임베딩해야 합니다. `--precomputed`를 빼고 실행합니다. 모델을 돌릴 수 없는 컴퓨터는 평가 질문 50개 안에서 고릅니다. |
| `has a different number of dimensions` | 매핑의 `dims`와 넣은 벡터의 길이가 다릅니다. bge-m3는 1,024입니다. |
| `[num_candidates] cannot be less than [k]` | `num_candidates`를 `k` 이상으로 키웁니다. |
| 점수가 교재와 끝자리에서 조금 다르다 | 계산 장치(CPU·GPU)에 따라 생기는 작은 차이입니다. 순위가 같으면 정상입니다. 매핑에서 `index_options`를 빼면 양자화 때문에 소수 넷째 자리부터 달라질 수 있습니다(개념 C1). |
| 색인 중 `TOO_MANY_REQUESTS`, `disk usage exceeded`, 또는 새 인덱스가 만들어지지 않는다 | 디스크 사용률이 너무 높습니다. 90%를 넘으면 새 인덱스의 샤드를 놓지 못하고, 95%를 넘으면 읽기 전용이 됩니다(1장 C14). 모델을 받은 뒤 디스크 여유를 확인합니다. |
