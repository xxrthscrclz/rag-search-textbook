"""16장 참고: 저장소에 들어 있는 「미리 계산한 벡터」 파일을 만든 코드.

교재 저장소 폴더에서 실행 (저장소의 파일을 내 컴퓨터에서 계산한 값으로 덮어씁니다):
    uv run labs/16_vector_search/save_embeddings.py

만드는 파일 (data/miracl-ko-small/embeddings/)
    bge-m3-passages-text.npz        문단 1,000개 · 본문만 임베딩
    bge-m3-passages-title-text.npz  문단 1,000개 · 「제목 + 줄바꿈 + 본문」 임베딩
    bge-m3-queries.npz              평가 질문 50개
"""

import json
import os
import time
from pathlib import Path

import numpy as np

# 모델을 불러오기 전에 둔다 (15장: safetensors 사본을 또 받지 않게 하는 설정)
os.environ.setdefault("DISABLE_SAFETENSORS_CONVERSION", "1")

from sentence_transformers import SentenceTransformer

DATA = Path(__file__).resolve().parents[2] / "data" / "miracl-ko-small"
OUT = DATA / "embeddings"
MODEL_NAME = "BAAI/bge-m3"
MODEL_REVISION = "5617a9f61b028005a4858fdac845db406aefb181"  # 교재 출력과 같은 모델 버전


def read_jsonl(path):
    with path.open(encoding="utf-8") as file:
        return [json.loads(line) for line in file if line.strip()]


def encode(model, texts):
    start = time.perf_counter()
    vectors = model.encode(texts, batch_size=16, normalize_embeddings=True, show_progress_bar=True)
    print(f"  {len(texts):,}개 · {time.perf_counter() - start:.1f}초")
    return vectors.astype(np.float32)


passages = read_jsonl(DATA / "corpus.jsonl")
queries = read_jsonl(DATA / "queries.jsonl")
model = SentenceTransformer(MODEL_NAME, revision=MODEL_REVISION)
OUT.mkdir(exist_ok=True)

# 문단 벡터 두 가지. ids의 순서가 vectors의 행 순서다 (corpus.jsonl 순서 그대로)
for name, make_input in [
    ("text", lambda p: p["text"]),
    ("title-text", lambda p: f"{p['title']}\n{p['text']}"),
]:
    print(f"문단 임베딩 ({name})")
    np.savez(
        OUT / f"bge-m3-passages-{name}.npz",
        ids=np.array([p["docid"] for p in passages]),
        vectors=encode(model, [make_input(p) for p in passages]),
        model=np.array(MODEL_NAME),
    )

# 질문 벡터. 질문 문장도 함께 저장해 두면 문장으로 찾아 쓸 수 있다
print("질문 임베딩")
np.savez(
    OUT / "bge-m3-queries.npz",
    ids=np.array([q["query_id"] for q in queries]),
    texts=np.array([q["text"] for q in queries]),
    vectors=encode(model, [q["text"] for q in queries]),
    model=np.array(MODEL_NAME),
)

for path in sorted(OUT.glob("*.npz")):
    print(f"{path.name}  {path.stat().st_size / 1024 / 1024:.1f}MB")
