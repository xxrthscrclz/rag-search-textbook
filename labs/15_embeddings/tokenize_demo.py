"""15장 실습: bge-m3가 문장을 어떤 토큰 조각으로 나누는지 보고, 세 문장의 유사도를 비교한다.

교재 저장소 폴더에서 실행:
    uv run labs/15_embeddings/tokenize_demo.py

파일 이름을 tokenize.py로 하지 않는 이유: Python 기본 모듈 tokenize와 이름이 겹쳐
다른 패키지가 이 파일을 잘못 불러온다.
"""

import os
from math import hypot, sumprod

# 모델을 불러오기 전에 둔다 (safetensors 사본을 또 받지 않게 하는 설정, embeddings.py 참고)
os.environ.setdefault("DISABLE_SAFETENSORS_CONVERSION", "1")

from sentence_transformers import SentenceTransformer

MODEL_NAME = "BAAI/bge-m3"
MODEL_REVISION = "5617a9f61b028005a4858fdac845db406aefb181"  # 교재 출력과 같은 모델 버전

original = "난 인위적인 소개팅보다 자만추 스타일이야."
rewritten = "난 인위적인 소개팅보다 자연스럽게 사람을 만나서 친해지는 방식을 선호해."
reference = "소개팅처럼 억지로 짜인 자리보다는 학교, 직장, 모임 등 일상에서 자연스럽게 인연이 생기는 것을 좋아한다."
sentences = [original, rewritten, reference]


def cosine_similarity(left, right):
    return sumprod(left, right) / (hypot(*left) * hypot(*right))


model = SentenceTransformer(MODEL_NAME, revision=MODEL_REVISION)

for sentence in sentences:
    pieces = model.tokenizer.tokenize(sentence)  # 모델이 실제로 읽는 토큰 조각
    print(f"\n토큰화: {sentence}")
    print(f"  조각 {len(pieces)}개:", pieces)

vectors = model.encode(sentences, normalize_embeddings=True)

print("\n코사인 유사도")
print(f"  원문 ↔ 풀어 쓴 문장: {cosine_similarity(vectors[0], vectors[1]):.4f}")
print(f"  원문 ↔ 기준 문장: {cosine_similarity(vectors[0], vectors[2]):.4f}")
print(f"  풀어 쓴 문장 ↔ 기준 문장: {cosine_similarity(vectors[1], vectors[2]):.4f}")
