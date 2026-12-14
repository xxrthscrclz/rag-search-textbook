"""15장 실습: 질문 세 개를 임베딩하고, 두 개씩 짝지어 코사인 유사도를 직접 계산한다.

교재 저장소 폴더에서 실행:
    uv run labs/15_embeddings/cosine_similarity.py
"""

import os
from itertools import combinations
from math import hypot, sumprod

# 모델을 불러오기 전에 둔다 (safetensors 사본을 또 받지 않게 하는 설정, embeddings.py 참고)
os.environ.setdefault("DISABLE_SAFETENSORS_CONVERSION", "1")

from sentence_transformers import SentenceTransformer

MODEL_NAME = "BAAI/bge-m3"
MODEL_REVISION = "5617a9f61b028005a4858fdac845db406aefb181"  # 교재 출력과 같은 모델 버전


def cosine_similarity(left, right):
    """두 벡터의 내적을 각 벡터 길이의 곱으로 나눈다. 1에 가까울수록 방향이 비슷하다."""
    return sumprod(left, right) / (hypot(*left) * hypot(*right))


questions = [
    "혼다 미나코의 출생 병원은 어디인가요?",
    "혼다 미나코의 출생지는 어디인가요?",
    "인간의 몸에는 몇 개의 뼈가 있는가?",
]

model = SentenceTransformer(MODEL_NAME, revision=MODEL_REVISION)
vectors = model.encode(questions, normalize_embeddings=True)

for i, j in combinations(range(len(questions)), 2):
    left, right = vectors[i], vectors[j]
    print(f"{questions[i]}  ↔  {questions[j]}")
    print(f"  코사인 유사도 {cosine_similarity(left, right):.4f} · 내적 {sumprod(left, right):.4f}")
