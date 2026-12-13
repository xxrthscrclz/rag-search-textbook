# 14장 실습 · 검색 평가

13장에서는 질문 1192 하나의 근거 문단이 몇 위인지 눈으로 확인했습니다. 이번 장에서는 그 순위를 정답지로 **채점**합니다. 먼저 MIRACL 원본 정답지로 채점하고, 문단 본문을 읽어 판정을 다시 확인한 뒤, 고친 교재 정답지로 다시 채점합니다. 마지막으로 질문 50개 전체로 13장의 검색 방식들을 비교합니다.

> 📘 개념 [C1. 정답지 — 질문과 문단 쌍의 관련도](concept.md#c1-정답지--질문과-문단-쌍의-관련도)

```mermaid
flowchart LR
    Q["queries.jsonl<br/>질문"] --> S["검색<br/>상위 10건"]
    S --> M["문단 ID를<br/>정답지와 맞추기"]
    J["qrels.jsonl / qrels.tsv<br/>정답지"] --> M
    M --> E["Recall · RR · nDCG"]
    E --> A["질문 50개 평균<br/>검색 방식 비교"]
```

> [!NOTE]
> 13장 4절까지 마쳐 `rag-miracl-ko-bm25` 인덱스에 동의어 검색 분석기 `korean_search_synonyms`가 있어야 합니다. 점수와 순위가 교재와 같으려면 12장 7절처럼 깨끗하게 색인한 인덱스여야 합니다. `uv run …` 명령은 Windows와 macOS에서 같습니다.

## 1. 질문과 정답지 찾아보기

> 📘 개념 [C1. 정답지 — 질문과 문단 쌍의 관련도](concept.md#c1-정답지--질문과-문단-쌍의-관련도)

VS Code 탐색기에서 `data/miracl-ko-small/queries.jsonl`을 열고 `Ctrl`+`F`(macOS는 `Cmd`+`F`)로 `1192`를 찾습니다.

```text
{"query_id": "1192", "text": "혼다 미나코의 출생 병원은 어디인가요?"}
```

이번에는 `qrels.jsonl`(교재 정답지)을 열고 `"1192"`를 찾습니다. 검색 창 오른쪽에 찾은 개수 12가 나옵니다. 질문 1192에 대해 판정한 문단이 12개라는 뜻입니다.

```text
{"query_id": "1192", "docid": "64649#0", "relevance": 0}
{"query_id": "1192", "docid": "64649#19", "relevance": 0}
{"query_id": "1192", "docid": "64649#2", "relevance": 0}
{"query_id": "1192", "docid": "64649#23", "relevance": 0}
{"query_id": "1192", "docid": "64649#24", "relevance": 0}
{"query_id": "1192", "docid": "64649#28", "relevance": 0}
{"query_id": "1192", "docid": "64649#3", "relevance": 1}
{"query_id": "1192", "docid": "64649#32", "relevance": 0}
{"query_id": "1192", "docid": "64649#44", "relevance": 0}
{"query_id": "1192", "docid": "64649#45", "relevance": 0}
{"query_id": "1192", "docid": "64649#5", "relevance": 0}
{"query_id": "1192", "docid": "64649#7", "relevance": 0}
```

같은 방법으로 `qrels.tsv`(MIRACL 원본 판정)에서 `1192`를 찾습니다. 문단 ID 안의 `1192`(예: `1192815#0`)까지 함께 찾아 15개로 나옵니다. 그중 줄 맨 앞이 `1192`인 12줄만 봅니다. 한 줄에 질문 ID, `Q0`, 문단 ID, 관련도가 탭으로 구분되어 있습니다(아래는 보기 쉽게 탭을 공백으로 바꿔 줄을 맞췄습니다).

```text
1192  Q0  64649#0   1
1192  Q0  64649#19  0
1192  Q0  64649#2   0
…
1192  Q0  64649#3   0
…
```

두 파일에서 관련도 1인 문단이 다릅니다. 교재 정답지는 `64649#3`, 원본 판정은 `64649#0`입니다. 왜 다른지는 3절에서 확인합니다.

## 2. 원본 판정으로 채점하기

> 📘 개념 [C3. Recall@k — 빠짐없이 찾았나](concept.md#c3-recallk--빠짐없이-찾았나) · [C4. RR과 MRR — 첫 정답이 얼마나 빨리](concept.md#c4-rr과-mrr--첫-정답이-얼마나-빨리) · [C5. DCG·IDCG·nDCG — 관련도 높은 문단이 앞에 모였나](concept.md#c5-dcgidcgndcg--관련도-높은-문단이-앞에-모였나)

[`labs/14_evaluation/evaluate_bm25.py`](../../labs/14_evaluation/evaluate_bm25.py)는 질문 하나를 13장 2절과 같은 요청으로 검색하고, 상위 10건 옆에 정답지의 판정을 붙여 보여 준 뒤 지표를 계산식과 함께 출력합니다. 접속 부분은 11장 2절과 같습니다. 인증서 검증을 끄므로(`verify_certs=False`) `ES_URL`이 `localhost`가 아니면 접속하지 않고 멈춥니다. 다른 컴퓨터의 서버에 접속할 때는 `ca_certs`로 인증서를 확인합니다(1장 C13).

```python file=labs/14_evaluation/evaluate_bm25.py
"""14장 실습: 질문 하나를 BM25로 검색하고, 정답지로 순위와 평가 지표를 계산한다.

교재 저장소 폴더에서 실행:
    원본 판정(qrels.tsv)으로 채점:
        uv run labs/14_evaluation/evaluate_bm25.py --qrels data/miracl-ko-small/qrels.tsv
    교재 정답지(qrels.jsonl)로 채점:
        uv run labs/14_evaluation/evaluate_bm25.py
    동의어 검색을 교재 정답지로 채점:
        uv run labs/14_evaluation/evaluate_bm25.py --analyzer korean_search_synonyms
"""

import argparse
import json
import os
import sys
from math import log2
from pathlib import Path
from urllib.parse import urlparse

from dotenv import load_dotenv
from elasticsearch import AuthenticationException, BadRequestError, Elasticsearch, NotFoundError
from elasticsearch import ConnectionError as ESConnectionError

INDEX = "rag-miracl-ko-bm25"
DATA = Path(__file__).resolve().parents[2] / "data" / "miracl-ko-small"
TOP_K = 10


def read_question(query_id):
    """queries.jsonl에서 질문 문장을 찾는다."""
    with (DATA / "queries.jsonl").open(encoding="utf-8") as file:
        for line in file:
            row = json.loads(line)
            if row["query_id"] == query_id:
                return row["text"]
    sys.exit(f"queries.jsonl에 질문 {query_id}가 없습니다.")


def read_judgments(path, query_id):
    """정답지에서 이 질문의 판정만 {문단 ID: 관련도}로 모은다. JSONL과 TREC 형식(.tsv)을 읽는다."""
    judgments = {}
    with path.open(encoding="utf-8") as file:
        for line in file:
            if not line.strip():
                continue
            if path.suffix == ".tsv":   # TREC 형식: 질문ID  Q0  문단ID  관련도
                qid, _, docid, relevance = line.split()
            else:                       # JSONL 형식: {"query_id": …, "docid": …, "relevance": …}
                row = json.loads(line)
                qid, docid, relevance = row["query_id"], row["docid"], row["relevance"]
            if qid == query_id:
                judgments[docid] = int(relevance)
    return judgments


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


def search(es, question, analyzer):
    """13장 실습 2절의 제목·본문 검색과 같은 요청을 보내 상위 10건을 받는다."""
    body = {
        "size": TOP_K,
        "_source": ["title"],
        "query": {
            "multi_match": {
                "query": question,
                "fields": ["title", "text"],
                "analyzer": analyzer,
            }
        },
    }
    try:
        response = es.search(index=INDEX, body=body)
    except NotFoundError:
        sys.exit(f"인덱스 {INDEX}가 없습니다. 12장 실습으로 먼저 색인하세요.")
    except BadRequestError as e:
        if e.error == "index_closed_exception":   # e.error: 응답의 오류 종류(error.type)
            sys.exit(f"인덱스 {INDEX}가 닫혀 있습니다. Kibana에서 POST /{INDEX}/_open을 실행하세요.")
        sys.exit(f"분석기 {analyzer}를 찾지 못했습니다. 동의어 분석기는 13장 실습 4절에서 추가합니다.")
    return response["hits"]["hits"]


def dcg(grades):
    """순위 r의 관련도를 log2(r + 1)로 나눠 더한다."""
    return sum(grade / log2(rank + 1) for rank, grade in enumerate(grades, start=1))


def dcg_formula(grades):
    """DCG 계산식을 글자로 보여 준다. 관련도가 0인 자리는 더해도 0이므로 뺀다."""
    terms = [f"{grade}/log2({rank + 1})" for rank, grade in enumerate(grades, start=1) if grade]
    return " + ".join(terms) or "0"


def main():
    parser = argparse.ArgumentParser(description="질문 하나의 BM25 검색 결과를 정답지로 채점한다")
    parser.add_argument("--query-id", default="1192", help="queries.jsonl의 질문 ID (기본 1192)")
    parser.add_argument("--analyzer", default="korean_text",
                        choices=["korean_text", "korean_search_synonyms"], help="검색 분석기")
    parser.add_argument("--qrels", type=Path, default=DATA / "qrels.jsonl", help="정답지 파일 (.jsonl 또는 .tsv)")
    args = parser.parse_args()

    question = read_question(args.query_id)
    judgments = read_judgments(args.qrels, args.query_id)
    es = connect()
    hits = search(es, question, args.analyzer)
    es.close()

    print(f"질문 {args.query_id} | {question}")
    print(f"정답지 {args.qrels.name} · 분석기 {args.analyzer} · 상위 {TOP_K}건\n")
    print("순위  문단 ID       점수   판정  제목")
    for rank, hit in enumerate(hits, start=1):
        label = judgments.get(hit["_id"], "-")   # 정답지에 없는 문단은 미판정(-)
        print(f"{rank:>4}  {hit['_id']:<11} {hit['_score']:>7.4f}  {label:>3}   {hit['_source']['title']}")
    print("판정: 1 관련 · 0 관련 없음 · - 정답지에 없음(미판정)\n")

    # 평가: 미판정 문단은 관련 없음(0)으로 친다
    ranked_ids = [hit["_id"] for hit in hits]
    grades = [judgments.get(docid, 0) for docid in ranked_ids]
    relevant_ranks = [rank for rank, grade in enumerate(grades, start=1) if grade >= 1]
    relevant_total = sum(grade >= 1 for grade in judgments.values())
    if not relevant_total:
        sys.exit("정답지에 이 질문의 관련 문단(관련도 1 이상)이 없어 지표를 계산할 수 없습니다.")

    first = relevant_ranks[0] if relevant_ranks else None
    recall = len(relevant_ranks) / relevant_total
    rr = 1 / first if first else 0.0
    ideal = sorted(judgments.values(), reverse=True)[:TOP_K]   # 정답지 기준으로 가장 좋은 순서
    dcg_value, idcg_value = dcg(grades), dcg(ideal)
    ndcg = dcg_value / idcg_value

    print(f"첫 정답 순위 | {f'{first}위 ({ranked_ids[first - 1]})' if first else f'상위 {TOP_K}건에 없음'}")
    print(f"Recall@{TOP_K}    | {len(relevant_ranks)}/{relevant_total} = {recall:.4f}")
    print(f"RR@{TOP_K}        | {f'1/{first}' if first else '0'} = {rr:.4f}")
    print(f"DCG@{TOP_K}       | {dcg_formula(grades)} = {dcg_value:.4f}")
    print(f"IDCG@{TOP_K}      | {dcg_formula(ideal)} = {idcg_value:.4f}")
    print(f"nDCG@{TOP_K}      | {dcg_value:.4f} / {idcg_value:.4f} = {ndcg:.4f}")


if __name__ == "__main__":
    main()
```

| 부분 | 하는 일 |
| --- | --- |
| `read_judgments()` | 정답지에서 이 질문의 줄만 골라 `{문단 ID: 관련도}`로 모읍니다. 파일 확장자가 `.tsv`면 TREC 형식으로, 아니면 JSONL로 읽습니다. |
| `search()` | 13장 2절의 `multi_match` 요청. `--analyzer`로 검색 분석기를 바꿉니다. 인덱스가 닫혀 있거나 분석기가 없으면 그에 맞는 안내를 출력하고 끝냅니다. |
| `judgments.get(…, "-")` | 정답지에 없는 문단은 표에 `-`(미판정)로 보이고, 지표 계산에서는 0으로 칩니다. |
| `relevant_ranks` | 관련도 1 이상인 문단이 나온 순위 목록. 첫 번째가 RR의 분모입니다. |
| `ideal` | 정답지의 관련도를 큰 순서로 늘어놓은 것. IDCG를 계산합니다. |

먼저 MIRACL 원본 판정(`qrels.tsv`)으로 채점합니다.

```bat
uv run labs/14_evaluation/evaluate_bm25.py --qrels data/miracl-ko-small/qrels.tsv
```

```text
질문 1192 | 혼다 미나코의 출생 병원은 어디인가요?
정답지 qrels.tsv · 분석기 korean_text · 상위 10건

순위  문단 ID       점수   판정  제목
   1  64649#0     13.8185    1   혼다 미나코
   2  64649#24    12.0179    0   혼다 미나코
   3  64649#5     11.4756    0   혼다 미나코
   4  64649#2      9.2761    0   혼다 미나코
   5  64649#3      9.2761    0   혼다 미나코
   6  64649#7      9.2761    0   혼다 미나코
   7  64649#19     9.2761    0   혼다 미나코
   8  64649#23     9.2761    0   혼다 미나코
   9  64649#28     9.2761    0   혼다 미나코
  10  64649#32     9.2761    0   혼다 미나코
판정: 1 관련 · 0 관련 없음 · - 정답지에 없음(미판정)

첫 정답 순위 | 1위 (64649#0)
Recall@10    | 1/1 = 1.0000
RR@10        | 1/1 = 1.0000
DCG@10       | 1/log2(2) = 1.0000
IDCG@10      | 1/log2(2) = 1.0000
nDCG@10      | 1.0000 / 1.0000 = 1.0000
```

원본 판정으로는 1위 문단이 정답이라 세 지표가 모두 1, 만점입니다. 이 결과만 보면 기본 검색이 이 질문을 완벽하게 해결한 것처럼 보입니다.

## 3. 본문을 읽고 다시 판정하기

> 📘 개념 [C2. 정답지 오류와 다시 판정하기](concept.md#c2-정답지-오류와-다시-판정하기)

정말 1위 문단에 출생 병원이 적혀 있는지 본문을 읽어 봅니다. `_mget`은 여러 문서를 ID로 한 번에 꺼냅니다. 2절에서 1위인 `64649#0`과 5위인 `64649#3`을 꺼냅니다.

```http Kibana
GET /rag-miracl-ko-bm25/_mget?_source=title,text
{
  "ids": ["64649#0", "64649#3"]
}
```

```text
{
  "docs": [
    {
      "_index": "rag-miracl-ko-bm25",
      "_id": "64649#0",
      …
      "_source": {
        "title": "혼다 미나코",
        "text": "혼다 미나코.(, 본명: 구도 미나코(), 1967년 7월 31일 ~ 2005년 11월 6일)는 일본의 가수이다. 그녀는 영국의 음악 그룹, 퀸의 브라이언 메이(Brian May)이나 게리 무어(Gary Moore) 등 다른 나라 뮤지션과 함께 일을 했던 적이 있다. 급성 골수성 백혈병으로 사망했다."
      }
    },
    {
      "_index": "rag-miracl-ko-bm25",
      "_id": "64649#3",
      …
      "_source": {
        "title": "혼다 미나코",
        "text": "1967년 7월 31일 오전 11시 17분 도쿄도 이타바시 구 가미아카쓰카 정(현 나리마스)의 나리마스 산원에서 체중 2.76kg로 태어났다. …"
      }
    }
  ]
}
```

판정 기준을 「질문의 답(출생 병원)이 본문에 직접 적혀 있으면 1, 아니면 0」으로 정하고 두 문단을 판정합니다.

| 기본 검색 순위 | 문단 | 본문에서 확인한 내용 | 원본 판정 | 다시 매긴 판정 |
| ---: | --- | --- | ---: | ---: |
| 1위 | `64649#0` | 인물 소개와 생몰 연도. 출생 병원 없음 | 1 | **0** |
| 5위 | `64649#3` | 나리마스 산원에서 태어났다는 설명 | 0 | **1** |

원본 판정은 두 문단의 판정이 뒤바뀌어 있습니다. 교재 정답지 `qrels.jsonl`은 이 두 줄을 이렇게 고친 것이고(1절), 나머지 판정은 원본과 같습니다. 고친 내용은 `data/miracl-ko-small/README.md`의 「정답지 수정」에 기록해 두었습니다.

> [!NOTE]
> 실습 데이터 파일은 여러 장에서 함께 쓰므로 직접 고치지 않습니다. 정답지를 고쳐 보고 싶으면 직접 해보기 1번처럼 사본을 만들어 고치고 `--qrels`로 지정합니다.

## 4. 교재 정답지로 다시 채점하기

> 📘 개념 [C4. RR과 MRR — 첫 정답이 얼마나 빨리](concept.md#c4-rr과-mrr--첫-정답이-얼마나-빨리) · [C5. DCG·IDCG·nDCG — 관련도 높은 문단이 앞에 모였나](concept.md#c5-dcgidcgndcg--관련도-높은-문단이-앞에-모였나)

같은 검색 결과를 교재 정답지로 채점합니다. `--qrels`를 빼면 `qrels.jsonl`을 씁니다.

```bat
uv run labs/14_evaluation/evaluate_bm25.py
```

```text
질문 1192 | 혼다 미나코의 출생 병원은 어디인가요?
정답지 qrels.jsonl · 분석기 korean_text · 상위 10건

순위  문단 ID       점수   판정  제목
   1  64649#0     13.8185    0   혼다 미나코
   2  64649#24    12.0179    0   혼다 미나코
   3  64649#5     11.4756    0   혼다 미나코
   4  64649#2      9.2761    0   혼다 미나코
   5  64649#3      9.2761    1   혼다 미나코
   6  64649#7      9.2761    0   혼다 미나코
   7  64649#19     9.2761    0   혼다 미나코
   8  64649#23     9.2761    0   혼다 미나코
   9  64649#28     9.2761    0   혼다 미나코
  10  64649#32     9.2761    0   혼다 미나코
판정: 1 관련 · 0 관련 없음 · - 정답지에 없음(미판정)

첫 정답 순위 | 5위 (64649#3)
Recall@10    | 1/1 = 1.0000
RR@10        | 1/5 = 0.2000
DCG@10       | 1/log2(6) = 0.3869
IDCG@10      | 1/log2(2) = 1.0000
nDCG@10      | 0.3869 / 1.0000 = 0.3869
```

검색 결과는 2절과 똑같고, 판정 열만 바뀌었습니다. 첫 정답 순위가 1위에서 **5위**로 바뀌어 RR@10은 0.2, nDCG@10은 0.3869가 됩니다. Recall@10은 관련 문단 하나를 상위 10건 안에서 찾았으므로 그대로 1입니다.

계산기로 확인해 봅니다. `log2(6)`은 약 2.585이므로 `1 ÷ 2.585 = 0.3869`입니다. 관련 문단이 하나뿐이라 IDCG는 그 문단이 1위에 있을 때의 `1/log2(2) = 1`이고, nDCG는 DCG와 같습니다.

## 5. 동의어 검색 채점하기

> 📘 개념 [C4. RR과 MRR — 첫 정답이 얼마나 빨리](concept.md#c4-rr과-mrr--첫-정답이-얼마나-빨리) · [C5. DCG·IDCG·nDCG — 관련도 높은 문단이 앞에 모였나](concept.md#c5-dcgidcgndcg--관련도-높은-문단이-앞에-모였나)

13장 5절의 동의어 검색을 같은 정답지로 채점합니다.

```bat
uv run labs/14_evaluation/evaluate_bm25.py --analyzer korean_search_synonyms
```

```text
질문 1192 | 혼다 미나코의 출생 병원은 어디인가요?
정답지 qrels.jsonl · 분석기 korean_search_synonyms · 상위 10건

순위  문단 ID       점수   판정  제목
   1  64649#0     13.8185    0   혼다 미나코
   2  64649#24    12.0179    0   혼다 미나코
   3  64649#5     11.4756    0   혼다 미나코
   4  64649#3      9.7618    1   혼다 미나코
   5  64649#2      9.2761    0   혼다 미나코
   …
  10  64649#32     9.2761    0   혼다 미나코
판정: 1 관련 · 0 관련 없음 · - 정답지에 없음(미판정)

첫 정답 순위 | 4위 (64649#3)
Recall@10    | 1/1 = 1.0000
RR@10        | 1/4 = 0.2500
DCG@10       | 1/log2(5) = 0.4307
IDCG@10      | 1/log2(2) = 1.0000
nDCG@10      | 0.4307 / 1.0000 = 0.4307
```

| 검색 | 정답 순위 | Recall@10 | RR@10 | nDCG@10 |
| --- | ---: | ---: | ---: | ---: |
| 기본 검색 (`korean_text`) | 5위 | 1.0000 | 0.2000 | 0.3869 |
| 동의어 검색 (`korean_search_synonyms`) | 4위 | 1.0000 | 0.2500 | 0.4307 |

두 검색 모두 유일한 정답 문단을 상위 10건에서 찾았으므로 Recall@10은 1입니다. 동의어 검색에서 정답 문단이 한 계단 올라 RR@10과 nDCG@10이 높아졌습니다.

## 6. _rank_eval로 검산하기

> 📘 개념 [C7. Elasticsearch의 _rank_eval](concept.md#c7-elasticsearch의-_rank_eval)

Elasticsearch의 `_rank_eval`로 4절의 nDCG@10을 계산해, 스크립트 값과 같은지 확인합니다. `request`에는 13장 2절의 검색 쿼리를, `ratings`에는 3절에서 다시 판정한 두 문단을 넣습니다.

```http Kibana
GET /rag-miracl-ko-bm25/_rank_eval
{
  "requests": [
    {
      "id": "1192",
      "request": {
        "query": {
          "multi_match": {
            "query": "혼다 미나코의 출생 병원은 어디인가요?",
            "fields": ["title", "text"],
            "analyzer": "korean_text"
          }
        }
      },
      "ratings": [
        { "_index": "rag-miracl-ko-bm25", "_id": "64649#0", "rating": 0 },
        { "_index": "rag-miracl-ko-bm25", "_id": "64649#3", "rating": 1 }
      ]
    }
  ],
  "metric": {
    "dcg": { "k": 10, "normalize": true }
  }
}
```

```text
{
  "metric_score": 0.38685280723454163,
  "details": {
    "1192": {
      "metric_score": 0.38685280723454163,
      "unrated_docs": [
        { "_index": "rag-miracl-ko-bm25", "_id": "64649#24" },
        { "_index": "rag-miracl-ko-bm25", "_id": "64649#5" },
        …
      ],
      "hits": [
        {
          "hit": { "_index": "rag-miracl-ko-bm25", "_id": "64649#0", "_score": 13.818518 },
          "rating": 0
        },
        {
          "hit": { "_index": "rag-miracl-ko-bm25", "_id": "64649#24", "_score": 12.017927 },
          "rating": null
        },
        …
      ],
      "metric_details": {
        "dcg": {
          "dcg": 0.38685280723454163,
          "ideal_dcg": 1.0,
          "normalized_dcg": 0.38685280723454163,
          "unrated_docs": 8
        }
      }
    }
  },
  "failures": {}
}
```

- `metric_score` 0.38685…가 4절의 nDCG@10 0.3869와 같습니다.
- `ratings`에 두 문단만 넣었으므로 나머지 8개는 `rating`이 `null`이고 `unrated_docs`에 모였습니다. 이 8개는 관련 없음(0)으로 계산됩니다.
- 이 정답지는 관련도가 0과 1뿐이라, 이득으로 `2^관련도 − 1`을 쓰는 `_rank_eval`과 관련도를 그대로 쓰는 스크립트가 같은 값을 냅니다(개념 C5).

## 7. 질문 50개로 검색 방식 비교하기

> 📘 개념 [C6. 질문별 지표의 평균과 공정한 비교](concept.md#c6-질문별-지표의-평균과-공정한-비교) · [C2. 정답지 오류와 다시 판정하기](concept.md#c2-정답지-오류와-다시-판정하기)

질문 하나로는 검색 방식의 좋고 나쁨을 말할 수 없습니다. [`labs/14_evaluation/evaluate_all.py`](../../labs/14_evaluation/evaluate_all.py)는 질문 50개를 모두 검색해 질문별 지표를 계산하고, 검색 방식마다 평균을 냅니다.

```python file=labs/14_evaluation/evaluate_all.py
"""14장 실습: 질문 50개 전체를 BM25로 검색하고, 검색 방식별 평균 지표를 비교한다.

교재 저장소 폴더에서 실행:
    uv run labs/14_evaluation/evaluate_all.py
"""

import json
import os
import sys
from math import log2
from pathlib import Path
from urllib.parse import urlparse

from dotenv import load_dotenv
from elasticsearch import AuthenticationException, BadRequestError, Elasticsearch, NotFoundError
from elasticsearch import ConnectionError as ESConnectionError

INDEX = "rag-miracl-ko-bm25"
DATA = Path(__file__).resolve().parents[2] / "data" / "miracl-ko-small"
TOP_K = 10

# 비교할 검색 방식: 이름 → (multi_match 방식, 검색 분석기)
METHODS = {
    "best_fields, korean_text": ("best_fields", "korean_text"),
    "best_fields, 동의어": ("best_fields", "korean_search_synonyms"),
    "cross_fields, korean_text": ("cross_fields", "korean_text"),
}


def read_jsonl(path):
    with path.open(encoding="utf-8") as file:
        return [json.loads(line) for line in file if line.strip()]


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


def search(es, question, match_type, analyzer):
    body = {
        "size": TOP_K,
        "_source": False,   # 채점에는 문단 ID만 있으면 된다
        "query": {
            "multi_match": {
                "query": question,
                "type": match_type,
                "fields": ["title", "text"],
                "analyzer": analyzer,
            }
        },
    }
    try:
        response = es.search(index=INDEX, body=body)
    except NotFoundError:
        sys.exit(f"인덱스 {INDEX}가 없습니다. 12장 실습으로 먼저 색인하세요.")
    except BadRequestError as e:
        if e.error == "index_closed_exception":   # e.error: 응답의 오류 종류(error.type)
            sys.exit(f"인덱스 {INDEX}가 닫혀 있습니다. Kibana에서 POST /{INDEX}/_open을 실행하세요.")
        sys.exit(f"분석기 {analyzer}를 찾지 못했습니다. 동의어 분석기는 13장 실습 4절에서 추가합니다.")
    return [hit["_id"] for hit in response["hits"]["hits"]]


def dcg(grades):
    return sum(grade / log2(rank + 1) for rank, grade in enumerate(grades, start=1))


def score(ranked_ids, judgments):
    """질문 하나의 Recall@10, RR@10, nDCG@10을 계산한다. 미판정 문단은 0으로 친다."""
    grades = [judgments.get(docid, 0) for docid in ranked_ids[:TOP_K]]
    relevant_ranks = [rank for rank, grade in enumerate(grades, start=1) if grade >= 1]
    relevant_total = sum(grade >= 1 for grade in judgments.values())
    recall = len(relevant_ranks) / relevant_total
    rr = 1 / relevant_ranks[0] if relevant_ranks else 0.0
    ndcg = dcg(grades) / dcg(sorted(judgments.values(), reverse=True)[:TOP_K])
    return recall, rr, ndcg


def main():
    queries = read_jsonl(DATA / "queries.jsonl")
    qrels = {}   # {질문 ID: {문단 ID: 관련도}}
    for row in read_jsonl(DATA / "qrels.jsonl"):
        qrels.setdefault(row["query_id"], {})[row["docid"]] = row["relevance"]

    es = connect()
    results = {}   # {방식 이름: [(질문 ID, 질문, recall, rr, ndcg), …]}
    for name, (match_type, analyzer) in METHODS.items():
        results[name] = [
            (q["query_id"], q["text"], *score(search(es, q["text"], match_type, analyzer), qrels[q["query_id"]]))
            for q in queries
        ]
    es.close()

    print(f"질문 {len(queries)}개 · 정답지 qrels.jsonl · 상위 {TOP_K}건 · 질문별 값의 평균\n")
    print(f"Recall@{TOP_K}  MRR@{TOP_K}  nDCG@{TOP_K}  검색 방식")   # 글자 폭이 다른 한글은 맨 뒤에 둔다
    for name, rows in results.items():
        n = len(rows)
        recall, mrr, ndcg = (sum(row[i] for row in rows) / n for i in (2, 3, 4))
        print(f"{recall:>9.4f}  {mrr:>6.4f}  {ndcg:>7.4f}  {name}")

    # 첫 번째 방식에서 정답을 상위 10건에 하나도 못 가져온 질문 — 실패 원인을 살펴볼 후보
    first = next(iter(results))
    misses = [(qid, text) for qid, text, _, rr, _ in results[first] if rr == 0]
    print(f"\n{first}에서 상위 {TOP_K}건에 정답이 없는 질문: {len(misses)}개")
    for qid, text in misses:
        print(f"  {qid:>4}  {text}")


if __name__ == "__main__":
    main()
```

| 부분 | 하는 일 |
| --- | --- |
| `METHODS` | 비교할 검색 방식. 이름과 (`multi_match` 방식, 검색 분석기)의 짝 |
| `qrels` | 정답지 전체를 `{질문 ID: {문단 ID: 관련도}}`로 모은 딕셔너리 |
| `score()` | 질문 하나의 Recall@10, RR@10, nDCG@10. 계산 방법은 `evaluate_bm25.py`와 같습니다. |
| `results` | 방식마다 질문 50개의 지표 목록. 평균을 내 한 줄로 출력합니다. |
| `misses` | 첫 번째 방식에서 RR이 0인(상위 10건에 정답이 없는) 질문 |

```bat
uv run labs/14_evaluation/evaluate_all.py
```

```text
질문 50개 · 정답지 qrels.jsonl · 상위 10건 · 질문별 값의 평균

Recall@10  MRR@10  nDCG@10  검색 방식
   0.8544  0.6091   0.6618  best_fields, korean_text
   0.8544  0.6101   0.6627  best_fields, 동의어
   0.8644  0.6324   0.6824  cross_fields, korean_text

best_fields, korean_text에서 상위 10건에 정답이 없는 질문: 5개
   184  명왕성을 처음 발견한 사람은 무엇인가?
   263  세상에서 가장 많은 희생자가 발생된 전쟁은 무엇인가?
    45  임진왜란이 끝난 날은 언제인가?
   606  조선에서 가장 어린 왕은 누구인가?
   806  그리스 신화에 등장하는 신은 몇 명인가?
```

1. 동의어 검색은 기본 검색보다 MRR@10이 0.001 높습니다. 질문 1192 하나에서 RR이 0.2→0.25로 오른 것이 50개 평균에 반영된 값입니다. 13장 직접 해보기 1번에서 「창건」 규칙을 더했더라도 50개 질문에는 「창건」이 없으므로 결과는 같습니다.
2. `cross_fields`는 세 지표 모두 가장 높습니다. 13장에서 질문 하나로 본 효과가 질문 50개에서도 확인됐습니다.
3. 정답을 못 찾은 질문 5개를 `uv run labs/14_evaluation/evaluate_bm25.py --query-id 45`처럼 질문 ID를 바꿔 가며 하나씩 채점해 봅니다. 그리고 관련도 1로 판정된 문단의 본문을 `_mget`이나 `_doc`으로 읽어 봅니다. 개념 C2의 표처럼, 판정이 의심스러운 질문(184, 45)과 일부만 관련된 질문(606, 806), 질문과 본문이 다른 낱말을 쓴 질문(263)이 섞여 있습니다.

## 직접 해보기

> 📘 개념 [C2. 정답지 오류와 다시 판정하기](concept.md#c2-정답지-오류와-다시-판정하기) · [C7. Elasticsearch의 _rank_eval](concept.md#c7-elasticsearch의-_rank_eval) · [C6. 질문별 지표의 평균과 공정한 비교](concept.md#c6-질문별-지표의-평균과-공정한-비교)

1. 질문 184 「명왕성을 처음 발견한 사람은 무엇인가?」를 `evaluate_bm25.py --query-id 184`로 채점하고, 관련도 1인 `21905#40`과 10위의 `167547#0`을 읽어 다시 판정해 보세요. 정답지 사본을 만들어 고친 뒤 다시 채점하면 지표가 어떻게 바뀌나요?
2. 6절의 `_rank_eval` 요청에서 `metric`을 `mean_reciprocal_rank`와 `recall`로 바꿔 실행하고, 4절의 RR@10·Recall@10과 같은지 확인해 보세요.
3. `evaluate_all.py`의 `METHODS`에 `"cross_fields, 동의어"`를 더해 실행해 보세요. `cross_fields, korean_text`와 비교해 결과가 어떤가요? 왜 그런가요?

<details>
<summary>1번 풀이</summary>

```bat
uv run labs/14_evaluation/evaluate_bm25.py --query-id 184
```

```text
질문 184 | 명왕성을 처음 발견한 사람은 무엇인가?
정답지 qrels.jsonl · 분석기 korean_text · 상위 10건

순위  문단 ID       점수   판정  제목
   1  21905#2     18.6718    0   명왕성
   …
   9  21905#5     14.3001    0   명왕성
  10  167547#0    14.2897    0   클라이드 톰보
판정: 1 관련 · 0 관련 없음 · - 정답지에 없음(미판정)

첫 정답 순위 | 상위 10건에 없음
Recall@10    | 0/1 = 0.0000
RR@10        | 0 = 0.0000
DCG@10       | 0 = 0.0000
IDCG@10      | 1/log2(2) = 1.0000
nDCG@10      | 0.0000 / 1.0000 = 0.0000
```

```http Kibana
GET /rag-miracl-ko-bm25/_mget?_source=title,text
{
  "ids": ["21905#40", "167547#0"]
}
```

`21905#40`은 「처음으로 명왕성을 **방문한** 탐사선은 NASA의 뉴 허라이즌스」, `167547#0`은 「클라이드 윌리엄 톰보(…)는 명왕성을 **발견한** 미국의 천문학자」입니다. 질문의 답은 `167547#0`에 있으므로 판정이 뒤바뀌어 있습니다.

정답지 사본을 실습 폴더에 만듭니다.

```bat Windows
copy data\miracl-ko-small\qrels.jsonl labs\14_evaluation\my_qrels.jsonl
```

```bash macOS
cp data/miracl-ko-small/qrels.jsonl labs/14_evaluation/my_qrels.jsonl
```

이 사본은 교재 저장소의 `.gitignore`에 들어 있어 Git에 기록되지 않고, `git pull`로 교재를 새로 받아도 그대로 남습니다.

VS Code에서 `labs/14_evaluation/my_qrels.jsonl`을 열고 `Ctrl`+`F`(macOS는 `Cmd`+`F`)로 `"184"`를 찾습니다. 질문 184의 판정 중 두 줄(서로 떨어져 있습니다)의 `relevance`를 아래처럼 바꾸고 저장합니다.

```text
{"query_id": "184", "docid": "167547#0", "relevance": 1}
{"query_id": "184", "docid": "21905#40", "relevance": 0}
```

```bat
uv run labs/14_evaluation/evaluate_bm25.py --query-id 184 --qrels labs/14_evaluation/my_qrels.jsonl
```

```text
…
첫 정답 순위 | 10위 (167547#0)
Recall@10    | 1/1 = 1.0000
RR@10        | 1/10 = 0.1000
DCG@10       | 1/log2(11) = 0.2891
IDCG@10      | 1/log2(2) = 1.0000
nDCG@10      | 0.2891 / 1.0000 = 0.2891
```

검색 결과는 그대로인데, 정답지를 고치자 「정답을 못 찾은 질문」이 「10위에서 찾은 질문」으로 바뀌었습니다. 이렇게 정답지를 고쳤다면 비교하는 모든 검색 방식을 고친 정답지로 다시 채점해야 합니다(개념 C2).

</details>

<details>
<summary>2번 풀이</summary>

6절 요청의 `metric` 부분만 바꿉니다.

```http Kibana
GET /rag-miracl-ko-bm25/_rank_eval
{
  "requests": [ … 6절과 같음 … ],
  "metric": {
    "mean_reciprocal_rank": { "k": 10, "relevant_rating_threshold": 1 }
  }
}
```

`metric_score`가 0.2이고, `metric_details`에 `"first_relevant": 5`가 나옵니다. `"recall": { "k": 10, "relevant_rating_threshold": 1 }`로 바꾸면 `metric_score`는 1.0이고 `"relevant_docs_retrieved": 1`, `"relevant_docs": 1`입니다. 4절의 RR@10 0.2000, Recall@10 1.0000과 같습니다.

</details>

<details>
<summary>3번 풀이</summary>

`METHODS`에 한 줄을 더합니다.

```python
METHODS = {
    "best_fields, korean_text": ("best_fields", "korean_text"),
    "best_fields, 동의어": ("best_fields", "korean_search_synonyms"),
    "cross_fields, korean_text": ("cross_fields", "korean_text"),
    "cross_fields, 동의어": ("cross_fields", "korean_search_synonyms"),
}
```

```text
Recall@10  MRR@10  nDCG@10  검색 방식
   0.8544  0.6091   0.6618  best_fields, korean_text
   0.8544  0.6101   0.6627  best_fields, 동의어
   0.8644  0.6324   0.6824  cross_fields, korean_text
   0.8644  0.6324   0.6824  cross_fields, 동의어
```

두 `cross_fields` 방식의 값이 같습니다. 동의어 규칙이 걸리는 질문은 1192 하나뿐입니다. 이 질문은 `cross_fields`만으로도 근거 문단이 이미 1위(13.9149)라서, 동의어를 더해도 RR과 nDCG가 1 그대로입니다. 확인했으면 더한 줄을 지워 원래대로 돌려놓습니다.

</details>

## 완료 확인

- [ ] `queries.jsonl`, `qrels.jsonl`, `qrels.tsv`에서 질문 1192와 그 판정을 찾았다.
- [ ] 원본 판정으로 채점하면 1위·만점, 교재 정답지로 채점하면 5위(RR 0.2, nDCG 0.3869)인 것을 확인했다.
- [ ] `_mget`으로 두 문단의 본문을 읽고, 판정이 뒤바뀐 이유를 설명할 수 있다.
- [ ] 동의어 검색이 4위(RR 0.25, nDCG 0.4307)인 것을 확인했다.
- [ ] `_rank_eval`의 `metric_score`가 스크립트의 nDCG@10과 같은 것을 확인했다.
- [ ] `evaluate_all.py`로 질문 50개의 평균 지표를 비교하고, 정답을 못 찾은 질문을 살펴봤다.

## 정리

- 같은 검색 결과라도 정답지에 따라 질문 1192의 첫 정답 순위가 1위에서 5위로 바뀌었습니다. 지표를 믿기 전에 정답지를 확인해야 합니다.
- 정답지는 본문만 읽고 정한 기준으로 다시 판정하며, 원본 판정을 보존하고 고친 내용을 기록합니다.
- Recall@10은 근거를 가져왔는지, RR@10은 첫 근거가 얼마나 위인지, nDCG@10은 관련 문단이 얼마나 앞에 모였는지 봅니다.
- `_rank_eval`로 Elasticsearch 안에서 같은 지표를 계산해 스크립트를 검산할 수 있습니다.
- 질문 50개 평균으로 보면 동의어 한 줄의 효과는 아주 작고, `cross_fields`가 세 방식 중 가장 좋았습니다. 정답을 못 찾은 질문을 살펴보면 정답지 문제와 어휘 불일치가 섞여 있습니다.
- 이 표는 17장에서 벡터 검색(16장)과 RRF를 같은 조건으로 채점해 비교할 기준점입니다.

## 문제가 생겼을 때

> 📘 개념 [C1. 정답지 — 질문과 문단 쌍의 관련도](concept.md#c1-정답지--질문과-문단-쌍의-관련도) · [C6. 질문별 지표의 평균과 공정한 비교](concept.md#c6-질문별-지표의-평균과-공정한-비교)

| 증상 | 확인할 것 |
| --- | --- |
| `uv run`에서 `Failed to spawn: labs/…` | 교재 저장소 폴더 밖에서 실행했습니다. 터미널 줄 앞의 경로가 `rag-search-textbook`으로 끝나는지 보고, 아니면 1장 6절처럼 그 폴더로 옮긴 뒤 다시 실행합니다. |
| `연결 실패`·`인증 실패`·`내 컴퓨터(localhost)에만 접속합니다` | 1장 「문제가 생겼을 때」의 `check_es.py` 항목과 같습니다. Elasticsearch가 켜져 있는지, `.env`가 맞는지 확인합니다. |
| `분석기 korean_search_synonyms를 찾지 못했습니다` | 13장 실습 4절의 동의어 분석기 추가를 하지 않았습니다. 12장 7절에서 인덱스를 다시 만들었다면 13장 4절도 다시 해야 합니다. |
| `인덱스 rag-miracl-ko-bm25가 닫혀 있습니다` | 13장 4절에서 닫은 인덱스를 다시 열지 않았습니다. Kibana에서 `POST /rag-miracl-ko-bm25/_open`을 실행합니다. |
| `분석기 korean_text를 찾지 못했습니다` | `rag-miracl-ko-bm25`에 `korean_text` 분석기가 없습니다. `index_corpus.py`보다 먼저 같은 이름의 인덱스에 문서를 넣어서, 인덱스가 다이내믹 매핑으로 만들어진 경우입니다. 12장 7절대로 지우고 다시 색인한 뒤 13장 4절을 다시 합니다. |
| 점수가 교재와 조금 다르고, 지표 평균도 조금 다르다 | 덮어쓴 옛 문서가 통계에 남아 있습니다. `GET /rag-miracl-ko-bm25/_stats/docs`의 `deleted`가 0인지 보고, 아니면 12장 7절과 13장 4절을 다시 합니다. |
| 순위가 한두 칸 다르지만 점수는 같다 | 동점 문단끼리의 순서입니다. 12장 7절처럼 전체를 한 번에 색인하면 교재와 같아집니다. |
| `FileNotFoundError` (`--qrels` 사용 시) | `--qrels`의 경로는 저장소 폴더 기준입니다. 파일 이름과 폴더를 확인합니다. |
| Windows에서 사본을 만드는 `copy`가 덮어쓸지 묻는다 | `my_qrels.jsonl` 사본이 이미 있습니다. 고쳐 둔 사본을 그대로 두려면 `N`, 교재 정답지로 사본을 새로 만들어 처음부터 고치려면 `Y`를 입력하고 `Enter`를 누릅니다. macOS의 `cp`는 묻지 않고 덮어씁니다. |
| `json.decoder.JSONDecodeError` (사본 정답지) | 고친 줄의 따옴표·쉼표·중괄호를 확인합니다. 한 줄에 JSON 객체 하나여야 합니다. |
| `queries.jsonl에 질문 …가 없습니다` | `--query-id`에는 `queries.jsonl`의 `query_id` 값(예: `184`)을 넣습니다. |
| 정답지를 고쳤는데 `evaluate_all.py` 결과가 그대로다 | `evaluate_all.py`는 늘 `data/miracl-ko-small/qrels.jsonl`을 읽습니다. 사본으로 전체를 채점하려면 `main()`의 `DATA / "qrels.jsonl"`을 `Path("labs/14_evaluation/my_qrels.jsonl")`로 바꿉니다(저장소 폴더에서 실행하므로 이 경로로 찾습니다). 출력 첫 줄의 「정답지 qrels.jsonl」은 코드에 적힌 글자라 바꾼 뒤에도 그대로 나옵니다. |
| `_rank_eval` 결과가 스크립트와 다르다 | `ratings`에 넣은 판정, `k`, 검색 쿼리(`analyzer`, `type`)가 같은지 확인합니다. 관련도가 2 이상인 판정이 있으면 이득을 정하는 방식(개념 C5)이 달라 값도 다릅니다. |
