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
MODEL_NAME = "BAAI/bge-m3"
MODEL_REVISION = "5617a9f61b028005a4858fdac845db406aefb181"  # 교재 출력과 같은 모델 버전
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

    model = SentenceTransformer(MODEL_NAME, revision=MODEL_REVISION)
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
