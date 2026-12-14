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
