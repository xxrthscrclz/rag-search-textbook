"""17장 실습(선택): Elasticsearch에 내장된 RRF(retriever.rrf)로 BM25와 kNN을 합친다.

교재 저장소 폴더에서 실행:
    uv run labs/17_rrf_rerank/es_rrf.py
    질문 벡터를 미리 계산한 파일에서 찾기 (평가 질문 50개만):
        uv run labs/17_rrf_rerank/es_rrf.py --precomputed

retriever.rrf는 기본(basic) 라이선스에서는 막혀 있고, 체험판(trial) 라이선스가 켜져 있을 때만 된다.
"""

import argparse
import os
import sys
from pathlib import Path
from urllib.parse import urlparse

import numpy as np
from dotenv import load_dotenv
from elasticsearch import AuthenticationException, AuthorizationException, Elasticsearch
from elasticsearch import ConnectionError as ESConnectionError

DATA = Path(__file__).resolve().parents[2] / "data" / "miracl-ko-small"
MODEL_NAME = "BAAI/bge-m3"
MODEL_REVISION = "5617a9f61b028005a4858fdac845db406aefb181"  # 교재 출력과 같은 모델 버전
INDEX = "rag-miracl-ko-bge-m3-title-body"
QUESTION = "혼다 미나코의 출생 병원은 어디인가요?"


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
    """질문 벡터를 만든다 (16장 vector_search.py와 같다)."""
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
    parser = argparse.ArgumentParser(description="Elasticsearch 내장 RRF로 검색한다 (체험판 라이선스 필요)")
    parser.add_argument("--question", default=QUESTION)
    parser.add_argument("--precomputed", action="store_true", help="질문 벡터를 미리 계산한 파일에서 찾는다")
    args = parser.parse_args()

    es = connect()
    license_type = es.license.get()["license"]["type"]
    print(f"라이선스: {license_type}")
    question_vector = embed_question(args.question, args.precomputed)

    # rrf.py와 같은 설정: 각 검색에서 10개씩 받아(rank_window_size) 1 / (60 + 순위)로 합친다
    retriever = {
        "rrf": {
            "rank_constant": 60,
            "rank_window_size": 10,
            "retrievers": [
                {"standard": {"query": {"multi_match": {"query": args.question, "fields": ["title", "text"]}}}},
                {"knn": {"field": "embedding", "query_vector": question_vector, "k": 10, "num_candidates": 50}},
            ],
        }
    }
    try:
        response = es.search(index=INDEX, retriever=retriever, size=10, source=["title"])
    except AuthorizationException as error:
        print(f"\n요청이 거절되었습니다: {error.body['error']['reason']}")
        sys.exit("retriever.rrf는 체험판(trial) 라이선스에서만 됩니다. rrf.py로 Python에서 계산하세요.")
    es.close()

    print(f"질문: {args.question}\n")
    for rank, hit in enumerate(response["hits"]["hits"], start=1):
        print(f"{rank:>2}위 {hit['_id']:<10} {hit['_score']:.6f}  {hit['_source']['title']}")


if __name__ == "__main__":
    main()
