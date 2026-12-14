"""15장 실습: 한 번 계산한 질문 벡터를 메모리에 저장해 두고 다시 쓴다 (LRU 캐시).

교재 저장소 폴더에서 실행:
    uv run labs/15_embeddings/embedding_cache.py
"""

import os
import time
from collections import OrderedDict

# 모델을 불러오기 전에 둔다 (safetensors 사본을 또 받지 않게 하는 설정, embeddings.py 참고)
os.environ.setdefault("DISABLE_SAFETENSORS_CONVERSION", "1")

from sentence_transformers import SentenceTransformer

MODEL_NAME = "BAAI/bge-m3"
MODEL_REVISION = "5617a9f61b028005a4858fdac845db406aefb181"  # 교재 출력과 같은 모델 버전
MAX_CACHE_SIZE = 128  # 저장해 둘 벡터의 최대 개수

model = SentenceTransformer(MODEL_NAME, revision=MODEL_REVISION)
model.encode("준비 운동")  # 첫 계산에만 드는 준비 시간을 비교에서 빼려고 한 번 미리 돌린다

embedding_cache = OrderedDict()  # 넣은 순서를 기억하는 사전


def embed(text):
    """캐시에 있으면 꺼내 쓰고, 없으면 모델로 계산해 캐시에 넣는다."""
    key = (MODEL_NAME, text)  # 모델이 바뀌면 벡터도 달라지므로 모델 이름을 키에 함께 넣는다
    if key in embedding_cache:
        embedding_cache.move_to_end(key)  # 방금 쓴 항목을 맨 뒤(가장 최근)로 옮긴다
        return embedding_cache[key], "캐시 적중"

    vector = model.encode(text, normalize_embeddings=True)
    embedding_cache[key] = vector
    if len(embedding_cache) > MAX_CACHE_SIZE:
        embedding_cache.popitem(last=False)  # 가장 오래 쓰지 않은 맨 앞 항목을 지운다 (LRU)
    return vector, "모델 계산"


questions = [
    "혼다 미나코의 출생 병원은 어디인가요?",
    "인간의 몸에는 몇 개의 뼈가 있는가?",
    "혼다 미나코의 출생 병원은 어디인가요?",  # 첫 질문과 같은 질문
]

vectors = []
for question in questions:
    start = time.perf_counter()
    vector, how = embed(question)
    elapsed_ms = (time.perf_counter() - start) * 1000
    vectors.append(vector)
    print(f"{how} · {elapsed_ms:8.3f}ms · {question}")

print(f"\n벡터 차원: {len(vectors[0])}")
print(f"1번과 3번 벡터가 같은가요? {(vectors[0] == vectors[2]).all()}")
print(f"캐시에 저장된 벡터: {len(embedding_cache)}개")
