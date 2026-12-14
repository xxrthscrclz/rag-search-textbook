# 18장 실습 · 검색 절차 정리와 검색 화면

지금까지 만든 검색 절차를 체크리스트로 점검하고, 같은 절차를 브라우저에서 확인하는 **검색 검증 화면**을 Streamlit으로 띄웁니다. 화면은 세 탭으로 이루어집니다.

| 탭 | 하는 일 |
| --- | --- |
| 청크 둘러보기 | 제목·본문 키워드와 문서 번호로 청크를 찾고 본문 읽기 |
| 질문과 정답지 | 질문의 정답지(관련도)와 해당 청크 본문 읽기 |
| 검색 비교 | BM25·kNN·RRF·리랭킹의 순위와 지표를 한 화면에서 비교 |

> [!NOTE]
> 17장까지 마친 상태에서 시작합니다. 검색 화면은 16장 6절에서 만든 `rag-miracl-ko-bge-m3-title-body` 인덱스와 저장소의 미리 계산한 질문 벡터를 쓰므로 bge-m3 모델은 띄우지 않고, 리랭킹을 켤 때만 17장의 리랭커를 불러옵니다. 그래서 모델을 돌릴 수 없는 컴퓨터(15장 1절)에서도 **리랭킹** 체크박스를 빼면 모두 따라 할 수 있습니다. Elasticsearch와 Kibana를 켜 두고, 명령은 교재 저장소 폴더의 터미널에서 실행합니다. 표시 없는 명령 상자는 Windows와 macOS에서 같습니다.

## 1. 검색 절차 체크리스트로 점검하기

> 📘 개념 [C1. 검색 절차 한눈에 보기](concept.md#c1-검색-절차-한눈에-보기) · [C2. 인덱스와 문단 ID — 단계를 잇는 열쇠](concept.md#c2-인덱스와-문단-id--단계를-잇는-열쇠)

✅ 표시는 이 교재가 미리 준비해 둔 것입니다. 실제 프로젝트를 처음 시작할 때는 직접 해야 합니다. 빈 칸은 여러분이 11~17장에서 직접 한 작업입니다. 빠진 것이 있으면 해당 장으로 돌아갑니다.

**검색·평가 데이터 준비**

- ✅ 검색할 원본 데이터를 확보한다 (MIRACL 한국어 코퍼스).
- ✅ 원문에서 텍스트를 뽑아 청크로 나누고, 청크 ID·제목·본문을 `corpus.jsonl`에 정리한다.
- ✅ 평가 질문을 골라 질문 ID와 함께 `queries.jsonl`에 정리한다.
- ✅ 질문별 관련 청크와 관련도로 초기 정답지 `qrels.jsonl`을 준비한다.
- ✅ 제목별 분류표 `facets-by-title.json`과 미리 계산한 벡터 파일을 준비한다.

**청크 색인**

- [ ] 임베딩 모델과 리랭커를 내 컴퓨터에 설치한다 (15장, 17장).
- [ ] Elasticsearch에 접속하고 Kibana에서 인덱스와 데이터를 확인한다 (11장).
- [ ] 제목·본문을 Nori 분석기로 BM25 인덱스에 색인한다 (12장).
- [ ] 제목·본문을 임베딩해 같은 청크 ID로 벡터 인덱스에 색인하고, 분류 필드도 함께 넣는다 (16장).
- [ ] 색인된 청크 수를 세고, 청크 ID로 제목과 본문을 조회해 점검한다 (12장, 16장).

**정답지 확인**

- [ ] 질문의 `query_id`를 찾고 정답지에 등록된 청크 ID를 확인한다 (14장).
- [ ] 검색한 청크와 정답지의 청크 본문을 읽고, 근거가 있는지 판단해 필요하면 관련도를 고친다 (14장).

**후보 검색과 정렬**

- [ ] BM25로 겹치는 토큰으로 상위 청크를 찾고, 「병원」과 「산원」처럼 표현이 다르면 동의어 적용 전후를 비교한다 (13장).
- [ ] 질문 벡터로 kNN 검색을 하고, 후보 수와 최소 유사도에 따라 남는 청크를 확인한다 (16장, 17장).
- [ ] 분류 필터를 BM25와 kNN에 같은 조건으로 주고 전후를 비교한다 (17장).
- [ ] RRF로 두 결과를 청크 ID로 합치고, 리랭커로 상위 후보를 다시 정렬한다 (17장).

**검색 평가와 개선**

- [ ] 청크 ID를 정답지와 대조해 Recall@10, MRR@10, nDCG@10을 계산한다 (14장, 17장).
- [ ] 근거 청크가 후보에서 빠졌는지, 후보에 있지만 순위가 낮은지 나눠 본다.
- [ ] 설정을 하나씩 바꿔 다시 평가하고, 달라진 지표를 청크 순위로 설명한다.

Kibana에서 혼다 미나코 질문의 두 청크를 한 번에 읽어 봅니다.

```http Kibana
GET /rag-miracl-ko-bge-m3-title-body/_mget?_source=title,text
{
  "ids": ["64649#0", "64649#3"]
}
```

응답의 `docs`에서 첫 번째 문서(`64649#0`)는 인물 소개(`혼다 미나코.(, 본명: 구도 미나코(), …`), 두 번째 문서(`64649#3`)는 출생 병원 문단(`… 나리마스 산원에서 체중 2.76kg로 태어났다.`)입니다.

## 2. 검색 화면 실행하기

> 📘 개념 [C5. Streamlit 실행과 설정](concept.md#c5-streamlit-실행과-설정)

Streamlit은 15장 1절에서 `uv sync --all-extras`(모델을 돌릴 수 없는 컴퓨터는 `uv sync --extra ui`)로 함께 설치했습니다. Elasticsearch가 켜져 있고 16장 6절에서 만든 `rag-miracl-ko-bge-m3-title-body` 인덱스(17장에서 쓴 인덱스)가 있어야 합니다. 교재 저장소 폴더에서 실행합니다.

```bat
uv run streamlit run labs/18_review_search_ui/search_ui.py --server.address localhost
```

처음 실행하면 `Welcome to Streamlit!` 안내와 함께 이메일 주소(`Email:`)를 묻습니다. Streamlit의 소식·홍보 메일을 받을 주소라 실습에는 필요 없으므로 비워 두고 `Enter`를 누릅니다. 사용 통계를 모은다는 안내(`Summary:`, 끄는 방법은 개념 C5)가 지나간 뒤 다음 내용이 나오고 브라우저가 열립니다. 브라우저가 열리지 않으면 `URL` 줄의 주소를 직접 엽니다.

```text
2026-12-11 14:10:11.200 Uvicorn server started on localhost:8501

  You can now view your Streamlit app in your browser.

  URL: http://localhost:8501
```

첫 줄은 Streamlit 안의 웹 서버가 켜졌다는 기록이고, 날짜와 시각은 실행할 때마다 다릅니다. `URL` 줄이 `localhost` 하나만 나오면 내 컴퓨터에서만 접속받는 상태입니다. 이 터미널은 화면을 쓰는 동안 켜 둡니다. 다른 명령이 필요하면 VS Code 터미널 창의 `+`로 새 터미널을 열어 실행합니다.

`URL` 줄 아래에는 `Help agents write better Streamlit apps?`로 시작하는 두 줄이 나옵니다. AI 코딩 도구가 쓸 Streamlit 설명 자료(skills)를 설치해 보라는 선택 사항이므로 무시해도 됩니다. AI 코딩 도구가 설치된 컴퓨터에서는 브라우저 화면 오른쪽 위에도 `Help agents write better apps` 창이 떠서 입력 칸 일부를 가리므로, 창의 `×`를 눌러 닫습니다. macOS에서는 이어서 `For better performance, install the Watchdog module` 안내와 `$ xcode-select --install`, `$ pip install watchdog` 두 줄도 나옵니다. Watchdog은 코드 파일이 바뀐 것을 더 빨리 알아채게 해 주는 선택 패키지이고, macOS에서는 Streamlit과 함께 설치되지 않습니다. 없어도 Streamlit이 파일을 주기적으로 확인하므로, 안내된 두 명령은 실행하지 않아도 됩니다.

> [!WARNING]
> `--server.address localhost`를 빼면 같은 네트워크의 다른 컴퓨터도 이 화면에 접속할 수 있고, 터미널에 내 컴퓨터의 네트워크 주소가 표시됩니다. Windows에서는 이때 **Windows 보안 경고** 창도 뜰 수 있습니다. 실습할 때는 항상 붙입니다. 끌 때는 터미널에서 `Ctrl`+`C`를 누릅니다(macOS도 `Cmd`가 아니라 `Ctrl`입니다). `Stopping...`이 나오고 명령을 입력하는 줄로 돌아오면 꺼진 것입니다.

## 3. 코드 읽기

> 📘 개념 [C4. Streamlit — Python만으로 만드는 화면](concept.md#c4-streamlit--python만으로-만드는-화면)

[`labs/18_review_search_ui/search_ui.py`](../../labs/18_review_search_ui/search_ui.py) 전체입니다. 검색 계산은 17장 `rrf.py`·`compare_methods.py`와 같고, 화면 부분만 더해졌습니다. 접속 부분은 11장 2절과 같습니다. 인증서 검증을 끄므로(`verify_certs=False`) `ES_URL`이 `localhost`가 아니면 접속하지 않고 화면에 오류만 보여 줍니다. 다른 컴퓨터의 서버에 접속할 때는 `ca_certs`로 인증서를 확인합니다(1장 C13).

```python file=labs/18_review_search_ui/search_ui.py
"""18장 실습: 검색 검증 화면 — 청크 둘러보기 · 질문과 정답지 · 검색 방식 비교.

교재 저장소 폴더에서 실행 (--server.address localhost: 내 컴퓨터에서만 접속받는다):
    uv run streamlit run labs/18_review_search_ui/search_ui.py --server.address localhost

브라우저에서 http://localhost:8501 을 엽니다. 끌 때는 터미널에서 Ctrl+C.
"""

import json
import os
import re
from math import log2
from pathlib import Path
from urllib.parse import urlparse

import numpy as np
import streamlit as st
from dotenv import load_dotenv
from elasticsearch import ApiError, Elasticsearch, TransportError

DATA = Path(__file__).resolve().parents[2] / "data" / "miracl-ko-small"
RERANKER_NAME = "BAAI/bge-reranker-v2-m3"
RERANKER_REVISION = "953dc6f6f85a1b2dbfca4c34a2796e7dde08d41e"  # 교재 출력과 같은 모델 버전
INDEX = "rag-miracl-ko-bge-m3-title-body"   # 16장 인덱스: Nori 텍스트 + 벡터 + 분류
TOP_K = 10
RANK_CONSTANT = 60
PAGE_SIZE = 25
TOPICS = ["(전체)", "과학·기술", "역사·정치", "지리·장소", "문화·스포츠", "사회·제도"]


# ───────── 준비: 접속과 데이터 (한 번만 만들고 다시 쓴다) ─────────

@st.cache_resource
def connect():
    load_dotenv()
    if not os.environ.get("ES_PASSWORD"):
        raise RuntimeError(".env 파일이 없거나 ES_PASSWORD가 비어 있습니다. 교재 1장 11절을 보세요.")
    if urlparse(os.environ["ES_URL"]).hostname not in ("localhost", "127.0.0.1"):
        raise RuntimeError("인증서 검증을 끄므로 내 컴퓨터(localhost)에만 접속합니다. .env의 ES_URL을 확인하세요.")
    return Elasticsearch(
        os.environ["ES_URL"],
        basic_auth=(os.environ["ES_USERNAME"], os.environ["ES_PASSWORD"]),
        verify_certs=False,   # 실습용: 내 컴퓨터의 자체 서명 인증서라 검증을 끈다
        ssl_show_warn=False,
        request_timeout=10,
    )


@st.cache_resource
def load_reranker():
    os.environ.setdefault("DISABLE_SAFETENSORS_CONVERSION", "1")   # 15장: safetensors 사본을 또 받지 않게
    from sentence_transformers import CrossEncoder

    return CrossEncoder(RERANKER_NAME, revision=RERANKER_REVISION)


@st.cache_data
def load_dataset():
    """질문 50개, 정답지, 미리 계산한 질문 벡터를 읽는다."""
    def read_jsonl(name):
        with (DATA / name).open(encoding="utf-8") as file:
            return [json.loads(line) for line in file if line.strip()]

    qrels = {}
    for row in read_jsonl("qrels.jsonl"):
        qrels.setdefault(row["query_id"], {})[row["docid"]] = row["relevance"]
    saved = np.load(DATA / "embeddings" / "bge-m3-queries.npz")
    vectors = {qid: vector.tolist() for qid, vector in zip(saved["ids"], saved["vectors"])}
    return read_jsonl("queries.jsonl"), qrels, vectors


def get_chunks(es, ids):
    """문단 ID 목록으로 제목·본문·분류를 한 번에 가져온다 (Kibana의 _mget)."""
    docs = es.mget(index=INDEX, ids=list(ids), source=["title", "text", "topic", "article_type"])["docs"]
    return {doc["_id"]: doc["_source"] for doc in docs if doc.get("found")}


def chunk_sort_key(chunk_id):
    """「64649#3」을 (64649, 3)으로 바꿔 문서 번호 → 문단 번호 순서로 정렬한다."""
    doc, _, number = chunk_id.partition("#")
    return (int(doc), int(number)) if doc.isdecimal() and number.isdecimal() else (0, 0)


def format_text(text):
    """마침표 뒤에서 줄을 바꿔 읽기 쉽게 만든다."""
    return re.sub(r"(\.[”’\"」』)\]]*)(?:[ \t]+(?=\S)|(?=[가-힣]))", r"\1\n", text)


def show_chunk(chunk_id, chunk):
    with st.container(border=True):
        st.markdown(f"**{chunk['title']}** · `{chunk_id}` · {chunk.get('topic', '')} · {chunk.get('article_type', '')}")
        st.text(format_text(chunk["text"]))


# ───────── 탭 1: 색인된 청크 둘러보기 ─────────

def tab_chunks(es):
    search_col, doc_col, page_col = st.columns([3, 1, 1])
    keyword = search_col.text_input("제목+본문으로 찾기", placeholder="예: 나리마스 산원").strip()
    doc_number = doc_col.text_input("문서 번호", placeholder="예: 64649").strip()

    query = {"multi_match": {"query": keyword, "fields": ["title", "text"]}} if keyword else {"match_all": {}}
    hits = es.search(index=INDEX, query=query, size=1000, source=False)["hits"]["hits"]
    ids = sorted((h["_id"] for h in hits if not doc_number or h["_id"].partition("#")[0] == doc_number),
                 key=chunk_sort_key)
    if not ids:
        st.info("표시할 청크가 없습니다.")
        return

    page_count = (len(ids) + PAGE_SIZE - 1) // PAGE_SIZE
    page = page_col.number_input("페이지", 1, page_count, 1)
    page_ids = ids[(page - 1) * PAGE_SIZE: page * PAGE_SIZE]
    st.caption(f"청크 {len(ids):,}개 중 {(page - 1) * PAGE_SIZE + 1}–{(page - 1) * PAGE_SIZE + len(page_ids)}번째"
               f" · {page}/{page_count}쪽 · 줄을 누르면 아래에 본문이 나옵니다")

    chunks = get_chunks(es, page_ids)
    rows = [{"청크 ID": i, "제목": chunks[i]["title"], "본문": chunks[i]["text"]} for i in page_ids]
    event = st.dataframe(rows, hide_index=True, on_select="rerun", selection_mode="single-row",
                         key=f"chunks-{keyword}-{doc_number}-{page}")
    selected = event.selection.rows
    chosen = page_ids[selected[0]] if selected else page_ids[0]
    show_chunk(chosen, chunks[chosen])


# ───────── 탭 2: 질문과 정답지 ─────────

def tab_qrels(es, query, judgments):
    st.markdown(f"질문 **{query['query_id']}** · {query['text']}")
    ids = sorted(judgments, key=lambda d: (-judgments[d], chunk_sort_key(d)))   # 관련 문단을 위로
    chunks = get_chunks(es, ids)
    rows = [{"관련도": judgments[i], "청크 ID": i, "제목": chunks.get(i, {}).get("title", "(색인에 없음)")}
            for i in ids]
    st.caption(f"정답지에 판정이 있는 청크 {len(ids)}개 (관련도 1 = 관련, 0 = 관련 없음)")
    event = st.dataframe(rows, hide_index=True, on_select="rerun", selection_mode="single-row",
                         key=f"qrels-{query['query_id']}")
    selected = event.selection.rows
    chosen = ids[selected[0]] if selected else ids[0]
    if chosen in chunks:
        show_chunk(chosen, chunks[chosen])


# ───────── 탭 3: 검색 방식 비교와 평가 ─────────

def search_all(es, question, vector, options):
    """BM25 · kNN · RRF · (리랭킹) 결과를 방식별 문단 ID 목록으로 돌려준다 (17장 rrf.py와 같은 설정)."""
    filters = [{"term": {"topic": options["topic"]}}] if options["topic"] != "(전체)" else []
    query = {"multi_match": {"query": question, "fields": ["title", "text"]}}
    if filters:
        query = {"bool": {"must": query, "filter": filters}}
    knn = {"field": "embedding", "query_vector": vector, "k": TOP_K, "num_candidates": 50}
    if options["similarity"] > -1:
        knn["similarity"] = options["similarity"]
    if filters:
        knn["filter"] = filters
    bm25 = [h["_id"] for h in es.search(index=INDEX, query=query, size=TOP_K, source=False)["hits"]["hits"]]
    knn_ids = [h["_id"] for h in es.search(index=INDEX, knn=knn, size=TOP_K, source=False)["hits"]["hits"]]

    scores = {}
    for ids, weight in ((bm25, options["bm25_weight"]), (knn_ids, options["knn_weight"])):
        for rank, docid in enumerate(ids, start=1):
            scores[docid] = scores.get(docid, 0.0) + weight / (RANK_CONSTANT + rank)
    fused = sorted(scores, key=scores.get, reverse=True)[:TOP_K]
    lists = {"BM25": bm25, "kNN": knn_ids, "RRF": fused}

    if options["rerank"] and fused:
        chunks = get_chunks(es, fused)
        pairs = [(question, f"{chunks[d]['title']}\n{chunks[d]['text']}") for d in fused]
        rerank_scores = load_reranker().predict(pairs)
        lists["리랭킹"] = [d for d, _ in sorted(zip(fused, rerank_scores), key=lambda p: p[1], reverse=True)]
    return lists


def metrics(ranked_ids, judgments):
    """Recall@10, RR@10, nDCG@10 (14장과 같은 계산)."""
    def dcg(grades):
        return sum(g / log2(rank + 1) for rank, g in enumerate(grades, start=1))

    grades = [judgments.get(d, 0) for d in ranked_ids[:TOP_K]]
    found = [rank for rank, g in enumerate(grades, start=1) if g >= 1]
    total = sum(g >= 1 for g in judgments.values())
    ideal = dcg(sorted(judgments.values(), reverse=True)[:TOP_K])
    return {"Recall@10": len(found) / total if total else 0.0,
            "RR@10": 1 / found[0] if found else 0.0,
            "nDCG@10": dcg(grades) / ideal if ideal else 0.0}


def tab_compare(es, query, judgments, vector):
    c1, c2, c3, c4, c5 = st.columns(5)
    options = {
        "bm25_weight": c1.number_input("BM25 가중치", 0.0, 1.0, 1.0, 0.05),
        "knn_weight": c2.number_input("kNN 가중치", 0.0, 1.0, 1.0, 0.05),
        "similarity": c3.number_input("kNN 최소 유사도 (-1 = 끔)", -1.0, 1.0, -1.0, 0.05),
        "topic": c4.selectbox("주제 필터", TOPICS),
        "rerank": c5.checkbox("리랭킹", help="처음 켜면 리랭커 모델을 불러오느라 시간이 걸립니다"),
    }
    lists = search_all(es, query["text"], vector, options)

    def mark(docid):   # 정답지의 관련 문단에 ✅, 관련 없음 판정에 ✖, 판정 없음은 표시 없음
        grade = judgments.get(docid)
        return f"{docid} ✅" if grade else f"{docid} ✖" if grade == 0 else docid

    st.markdown(f"질문 **{query['query_id']}** · {query['text']}")
    table = [{"순위": rank + 1, **{m: mark(ids[rank]) if rank < len(ids) else "" for m, ids in lists.items()}}
             for rank in range(TOP_K)]
    st.dataframe(table, hide_index=True)
    st.caption("✅ 정답지의 관련 문단 · ✖ 관련 없음으로 판정된 문단 · 표시 없음 = 판정 없음")

    st.subheader("평가 지표")
    st.dataframe([{"검색 방식": m, **{k: round(v, 4) for k, v in metrics(ids, judgments).items()}}
                  for m, ids in lists.items()], hide_index=True)

    candidates = sorted({d for ids in lists.values() for d in ids}, key=chunk_sort_key)
    chosen = st.selectbox("본문을 읽을 청크", candidates) if candidates else None
    if chosen:
        show_chunk(chosen, get_chunks(es, [chosen])[chosen])


# ───────── 화면 조립 ─────────

def main():
    st.set_page_config(page_title="검색 검증 도구", layout="wide")
    st.title("검색 검증 도구")
    try:
        es = connect()
        count = es.count(index=INDEX)["count"]
    except RuntimeError as error:
        st.error(str(error))
        return
    except ApiError as error:
        if error.status_code == 401:   # .env를 고친 뒤에는 화면을 껐다 켜야 새 값을 읽는다
            st.error("인증 실패: .env의 ES_USERNAME, ES_PASSWORD를 고친 뒤 Ctrl+C로 끄고 다시 실행하세요.")
            return
        st.error(f"Elasticsearch 요청 실패 · HTTP {error.status_code} · 16장에서 {INDEX}를 색인했는지 확인하세요.")
        return
    except TransportError:
        st.error("Elasticsearch에 연결할 수 없습니다. 서버가 켜져 있는지 확인하세요.")
        return

    queries, qrels, vectors = load_dataset()
    with st.sidebar:
        st.caption(f"인덱스 `{INDEX}` · 청크 {count:,}개")
        query = st.selectbox("평가 질문 (50개)", queries,
                             format_func=lambda q: f"{q['query_id']} · {q['text']}",
                             index=next(i for i, q in enumerate(queries) if q["query_id"] == "1192"))

    chunks_tab, qrels_tab, compare_tab = st.tabs(["청크 둘러보기", "질문과 정답지", "검색 비교"])
    with chunks_tab:
        tab_chunks(es)
    with qrels_tab:
        tab_qrels(es, query, qrels[query["query_id"]])
    with compare_tab:
        tab_compare(es, query, qrels[query["query_id"]], vectors[query["query_id"]])


if __name__ == "__main__":
    main()
```

| 부분 | 하는 일 |
| --- | --- |
| `connect()`, `load_reranker()` | `@st.cache_resource`로 접속과 리랭커를 한 번만 만든다 |
| `load_dataset()` | `@st.cache_data`로 질문·정답지·질문 벡터를 한 번만 읽는다 |
| `tab_chunks()` | 키워드(`multi_match`)와 문서 번호 필터로 청크를 찾고 25개씩 쪽을 나눈다. 표에서 한 줄을 고르면 본문을 보여 준다 |
| `tab_qrels()` | 고른 질문의 정답지를 관련도 순으로 보여 주고, `_mget`으로 본문을 가져온다 |
| `search_all()`, `metrics()` | 가중치·최소 유사도·주제 필터·리랭킹 옵션으로 네 목록을 만들고 채점한다 |
| `main()` | 사이드바의 질문 선택, 세 탭 배치 |

질문 벡터는 미리 계산한 파일에서 읽으므로 질문 선택 상자에는 평가 질문 50개가 나옵니다. 문단 본문은 마침표 뒤에서 줄을 바꿔(`format_text()`) 읽기 쉽게 보여 줍니다.

## 4. 화면에서 검증하기

> 📘 개념 [C3. 검색을 개선하는 순서](concept.md#c3-검색을-개선하는-순서)

사이드바의 질문은 처음에 「혼다 미나코의 출생 병원은 어디인가요?」로 골라져 있습니다.

1. **청크 둘러보기** 탭의 **제목+본문으로 찾기** 칸에 `나리마스 산원`을 입력하고 `Enter`를 누릅니다. 청크 2개가 나오고, `64649#3`을 고르면 아래에 본문이 나옵니다.
2. **질문과 정답지** 탭에서 질문 `1192`의 정답지를 봅니다. `64649#3`이 관련도 1, `64649#0`이 관련도 0입니다.
3. **검색 비교** 탭에서 기본 설정(가중치 1 · 1, 최소 유사도 끔, 주제 필터 없음, 리랭킹 끔)으로 순위 표를 봅니다. 근거 문단 `64649#3`(✅ 표시)이 BM25 5위, kNN 1위, RRF 2위입니다.

![검색 비교 탭 — 기본 설정에서 질문 1192의 BM25·kNN·RRF 순위](images/search-compare.png "75%")

4. **리랭킹** 체크박스를 켭니다. 처음에는 리랭커를 불러오느라 시간이 걸립니다(Apple M4 맥에서 길게는 30초쯤). 리랭킹 열에서 `64649#3`이 1위가 됩니다. `uv sync --extra ui`로 설치한 컴퓨터에서는 `No module named 'sentence_transformers'` 오류가 화면에 나오므로, 체크를 끄고 이 단계는 출력 예시로 읽습니다.
5. 지표 표가 17장 `compare_methods.py --question` 결과와 같은지 확인합니다. 화면의 `RR@10`은 터미널의 `MRR@10` 칸과 같은 값이고(질문이 하나라 평균이 곧 RR), 화면의 `리랭킹`은 터미널의 `RRF+리랭킹`입니다. 화면은 `0.2000`을 `0.2`, `1.0000`을 `1`처럼 끝의 0을 빼고 보여 줍니다.

```text
질문 1192 · 혼다 미나코의 출생 병원은 어디인가요?
정답지의 관련 문단: 64649#3(관련도 1)

  BM25: 64649#3 5위
  kNN: 64649#3 1위
  RRF: 64649#3 2위
  RRF+리랭킹: 64649#3 1위

Recall@10  MRR@10  nDCG@10  놓친 질문  검색 방식
   1.0000  0.2000   0.3869          0  BM25
   1.0000  1.0000   1.0000          0  kNN
   1.0000  0.5000   0.6309          0  RRF
   1.0000  1.0000   1.0000          0  RRF+리랭킹
```

화면의 숫자가 터미널과 다르면 설정(가중치·필터·최소 유사도)이 같은지, 같은 인덱스를 쓰는지부터 확인합니다.

## 직접 해보기

> 📘 개념 [C4. Streamlit — Python만으로 만드는 화면](concept.md#c4-streamlit--python만으로-만드는-화면) · [C3. 검색을 개선하는 순서](concept.md#c3-검색을-개선하는-순서)

1. 사이드바에서 「세상에서 가장 많은 희생자가 발생된 전쟁은 무엇인가?」를 고르고, 검색 비교 탭에서 BM25 가중치를 0으로 바꿔 보세요. RRF 열이 어느 열과 같아지나요?
2. 사이드바에서 「일본에는 총 몇개의 성이 있나요?」를 고르고 검색 비교 탭에서 리랭킹을 켜 보세요. 리랭킹 1위 청크를 청크 둘러보기 탭에서 찾아 읽고(**제목+본문으로 찾기** 칸을 비우고 **문서 번호** 칸에 청크 ID의 `#` 앞 숫자를 넣으면 그 문서의 청크만 남습니다), 정답지 판정이 맞는지 의견을 적어 보세요.
3. 화면에 기능 하나를 더해 보세요. 예: 검색 비교 탭에 「상위 몇 개를 비교할지」(Top K) 숫자 입력을 추가하기. AI 도구에 `search_ui.py`와 원하는 기능을 알려 주고 코드를 받아도 됩니다. 바꾼 뒤 기본값(10)에서 숫자가 4절과 같은지 확인합니다. 파일을 저장하면 화면 오른쪽 위에 `File change.` 안내와 **Rerun** 버튼이 나오고, 누르면 고친 코드로 화면을 다시 그립니다. 확인했으면 파일을 원래대로 되돌립니다.

<details>
<summary>1번 풀이</summary>

kNN 열과 같아집니다. BM25 몫이 0이 되어 RRF 점수가 kNN 순위로만 정해지기 때문입니다. 근거 문단 `10336#0`이 RRF 6위에서 1위로 올라갑니다. 다만 이 설정은 BM25를 쓰지 않는 것과 같으므로, 다른 질문에서 BM25가 찾던 문단을 잃을 수 있습니다(17장 C4).

</details>

<details>
<summary>2번 풀이</summary>

리랭킹 1위는 `209710#16`(일본의 성)으로, 천수(天守)가 지금까지 남아 있는 성곽 12곳을 설명하는 문단입니다. 정답지는 성씨를 설명한 `125635#8`(일본 이름)을 관련 있다고 보고 `209710#16`은 0으로 판정했습니다. 질문의 「성」이 성씨와 성곽 두 뜻으로 읽히므로, 질문을 만든 사람의 뜻이 성씨였다면 정답지가 맞고 리랭커가 틀렸습니다. 질문이 애매하면 정답지에 그 이유를 기록해 두는 것이 좋습니다(14장 C2).

</details>

<details>
<summary>3번 풀이</summary>

`TOP_K` 상수를 쓰는 곳을 위젯 값으로 바꿉니다. 예를 들어 검색 비교 탭의 옵션 칸에 `top_k = st.number_input("Top K", min_value=1, max_value=50, value=10)`을 두고, `search_all()`의 `size`·`k`와 `metrics()`의 자르는 개수에 이 값을 넘깁니다. `num_candidates`는 `k` 이상이어야 하므로 `max(50, top_k)`로 둡니다(16장 C2). 기본값 10에서 4절의 지표와 같으면 바르게 고친 것입니다.

</details>

## 완료 확인

- [ ] 검색 절차 체크리스트의 빈 칸을 모두 확인했다.
- [ ] `--server.address localhost`로 검색 화면을 띄워 `http://localhost:8501`이 열렸다.
- [ ] 청크 둘러보기 탭에서 `나리마스 산원`으로 `64649#3`을 찾아 본문을 읽었다.
- [ ] 검색 비교 탭의 순위와 지표가 17장 터미널 결과와 같았다.
- [ ] 화면을 `Ctrl`+`C`로 껐다.

## 정리

- 검색 절차를 데이터 준비, 색인, 후보 검색, 합치기·정렬, 평가로 나눠 점검했습니다.
- 같은 문단 ID가 인덱스·정답지·화면을 모두 잇습니다.
- Streamlit은 파일을 다시 실행하며 화면을 그리므로, 접속·모델·데이터를 캐시에 둡니다.
- 화면은 내 컴퓨터(`localhost`)에서만 띄우고, 화면의 숫자는 터미널 결과와 대조해 검증합니다.

## 문제가 생겼을 때

> 📘 개념 [C5. Streamlit 실행과 설정](concept.md#c5-streamlit-실행과-설정)

| 증상 | 확인할 것 |
| --- | --- |
| `Failed to spawn: streamlit` | 교재 저장소 폴더 밖에서 실행했거나, streamlit이 설치되지 않았습니다. 먼저 터미널 줄 앞의 경로가 `rag-search-textbook`으로 끝나는지 보고, 아니면 그 폴더로 옮겨 다시 실행합니다. 그 폴더에서도 같으면 `uv sync --all-extras`를, 모델을 돌릴 수 없는 컴퓨터는 `uv sync --extra ui`를 실행합니다(15장 1절). |
| `missing ScriptRunContext` 경고와 `to view this Streamlit app on a browser`가 든 안내가 나오고 화면이 열리지 않은 채 끝난다 | `uv run labs/18_review_search_ui/search_ui.py`처럼 `streamlit run` 없이 실행했습니다. 2절의 `uv run streamlit run … --server.address localhost` 명령으로 실행합니다. |
| 리랭킹을 켜면 화면에 `No module named 'sentence_transformers'`가 나온다 | 모델 패키지가 없습니다. `uv sync --all-extras`를 실행합니다. 모델을 돌릴 수 없는 컴퓨터는 리랭킹을 끄고 나머지 기능만 씁니다. |
| 화면에 `Elasticsearch에 연결할 수 없습니다.`, `인증 실패`, `내 컴퓨터(localhost)에만 접속합니다`, 또는 `.env 파일이 없거나 ES_PASSWORD가 비어 있습니다.`가 나온다 | 1장 「문제가 생겼을 때」의 `check_es.py` 항목과 같습니다. Elasticsearch가 켜져 있는지, 교재 저장소 폴더의 `.env`에 `ES_PASSWORD`가 맞게 들어 있는지 확인합니다. 화면은 처음 읽은 `.env` 값을 계속 쓰므로, `.env`를 고쳤다면 `Ctrl`+`C`로 끄고 다시 실행합니다. |
| 화면에 `Elasticsearch 요청 실패 · HTTP 404`가 나온다 | 인덱스가 없습니다. 16장 6절의 `index_bge_m3.py --title`(모델을 돌릴 수 없는 컴퓨터는 `--title --precomputed`)로 색인합니다. |
| 주소가 `http://localhost:8502`로 나온다, 또는 `Port 8501 is not available` | 이미 띄운 화면이 8501 포트를 쓰고 있습니다. 그 터미널에서 `Ctrl`+`C`로 끄고 다시 실행합니다. 포트를 따로 정하지 않았다면 Streamlit이 다음 포트(8502)로 띄우므로 그 주소를 열어도 됩니다. `--server.port`로 정한 포트가 쓰이고 있으면 `Port … is not available`이 나오고 멈춥니다. |
| 리랭킹을 켜면 오래 멈춘다 | 처음 한 번은 리랭커를 불러옵니다. 모델을 받은 적이 없다면 2.3GB를 내려받습니다(17장). |
| 설정 파일(`config.toml`)을 바꿨는데 반영되지 않는다 | `.streamlit/` 폴더 안(홈 폴더, 명령을 실행한 폴더, 실행할 파일이 있는 폴더 중 하나)에 있어야 읽힙니다. 고친 뒤에는 `Ctrl`+`C`로 끄고 다시 실행합니다(개념 C5). |
| 터미널에 `Network URL`, `External URL`이 나온다, 또는 Windows에서 **Windows 보안 경고** 창이 뜬다 | `--server.address localhost`가 빠졌습니다. Windows 보안 경고 창은 **취소**를 눌러 닫습니다. 화면을 끄고 옵션을 붙여 다시 실행합니다. |
