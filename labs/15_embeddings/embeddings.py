"""15장 실습: bge-m3 모델로 문장 두 개를 벡터(임베딩)로 바꾼다.

교재 저장소 폴더에서 실행:
    uv run labs/15_embeddings/embeddings.py

처음 실행하면 모델(약 2.3GB)을 내려받습니다.
"""

import os
from math import hypot

# bge-m3 저장소에는 .bin 형식의 가중치만 있다. 이 설정이 없으면 transformers가 같은
# 모델을 safetensors 형식으로 한 번 더(약 2.3GB) 내려받는다. 모델을 불러오기 전에 둔다.
os.environ.setdefault("DISABLE_SAFETENSORS_CONVERSION", "1")

from sentence_transformers import SentenceTransformer

MODEL_NAME = "BAAI/bge-m3"
# 모델이 새로 올라와도 교재와 같은 결과가 나오도록 버전(커밋)을 고정한다
MODEL_REVISION = "5617a9f61b028005a4858fdac845db406aefb181"  # 교재 출력과 같은 모델 버전

sentences = [
    "서울은 대한민국의 수도이다.",
    "The capital of France is Paris.",
]

# 처음에는 인터넷에서 내려받고, 다음부터는 내 컴퓨터에 저장된 사본을 읽는다
model = SentenceTransformer(MODEL_NAME, revision=MODEL_REVISION)
print("계산 장치:", model.device)

# 여러 문장을 목록으로 한 번에 넣는다. normalize_embeddings=True는 벡터 길이를 1로 맞춘다
vectors = model.encode(sentences, normalize_embeddings=True)
print("벡터 모양:", vectors.shape)  # (문장 수, 차원 수)

for sentence, vector in zip(sentences, vectors):
    print(f"\n{sentence}")
    print("  앞 5개 값:", [round(float(x), 4) for x in vector[:5]])
    print(f"  벡터 길이: {hypot(*vector):.4f}")
