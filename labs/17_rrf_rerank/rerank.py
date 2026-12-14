"""17장 실습: 리랭커(bge-reranker-v2-m3)가 질문과 문장 쌍마다 매기는 관련도 점수를 본다.

교재 저장소 폴더에서 실행:
    uv run labs/17_rrf_rerank/rerank.py

처음 실행하면 리랭커 모델(약 2.3GB)을 내려받습니다.
"""

import math
import os

# 모델을 불러오기 전에 둔다 (15장: safetensors 사본을 또 받지 않게 하는 설정)
os.environ.setdefault("DISABLE_SAFETENSORS_CONVERSION", "1")

import torch
from sentence_transformers import CrossEncoder

RERANKER_NAME = "BAAI/bge-reranker-v2-m3"
RERANKER_REVISION = "953dc6f6f85a1b2dbfca4c34a2796e7dde08d41e"  # 교재 출력과 같은 모델 버전


def sigmoid(score):
    """원점수(-∞~∞)를 0~1 사이 값으로 바꾼다. 원점수가 클수록 1에 가깝다."""
    return 1 / (1 + math.exp(-score))


query = "대한민국의 수도는 어디인가?"
documents = [
    "서울은 대한민국의 수도이다.",
    "파리는 프랑스의 수도이다.",
    "고양이는 포유류이다.",
]

# CrossEncoder는 기본으로 sigmoid를 씌운 0~1 값을 돌려준다.
# activation_fn=Identity()는 아무것도 씌우지 않게 해서 모델의 원점수를 그대로 받는다.
reranker = CrossEncoder(RERANKER_NAME, revision=RERANKER_REVISION, activation_fn=torch.nn.Identity())

pairs = [(query, document) for document in documents]   # (질문, 문장) 쌍을 함께 넣는다
scores = reranker.predict(pairs)

print(f"질문: {query}")
ranked = sorted(zip(documents, scores), key=lambda pair: pair[1], reverse=True)
for rank, (document, score) in enumerate(ranked, start=1):
    print(f"{rank}위 {document}")
    print(f"   원점수 {score:8.4f} · sigmoid {sigmoid(score):.6f}")
