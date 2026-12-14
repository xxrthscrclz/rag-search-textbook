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
MODEL_REVISION = "5617a9f61b028005a4858fdac845db406aefb181"  # 교재 출력과 같은 모델 버전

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

    model = SentenceTransformer(MODEL_NAME, revision=MODEL_REVISION)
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
