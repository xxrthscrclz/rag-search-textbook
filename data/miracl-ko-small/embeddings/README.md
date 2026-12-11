# 미리 계산한 bge-m3 벡터

`BAAI/bge-m3`(1,024차원, `normalize_embeddings=True`)로 미리 계산한 벡터다. 모델을 내려받지 못했거나 계산이 느린 컴퓨터에서 16·17·18장 실습을 따라 할 때 쓴다. 만든 코드는 `labs/16_vector_search/save_embeddings.py`다.

| 파일 | 내용 | 배열 |
|---|---|---|
| `bge-m3-passages-text.npz` | `corpus.jsonl` 문단 1,000개, 본문만 임베딩 | `ids`, `vectors` (1000×1024), `model` |
| `bge-m3-passages-title-text.npz` | 문단 1,000개, `f"{title}\n{text}"` 임베딩 | `ids`, `vectors` (1000×1024), `model` |
| `bge-m3-queries.npz` | `queries.jsonl` 질문 50개 | `ids`, `texts`, `vectors` (50×1024), `model` |

- 벡터는 float32이고, 행 순서는 `ids`의 순서이며 원본 JSONL 파일의 순서와 같다.
- `corpus.jsonl`이나 `queries.jsonl`을 고치면 이 파일들도 `save_embeddings.py`로 다시 만들어야 한다. 실습 코드는 `ids`가 `corpus.jsonl`의 순서와 다르면 멈춘다.
- 계산 장치(CPU·GPU)에 따라 직접 계산한 값과 소수 여섯째 자리쯤이 다를 수 있다. 순위에는 거의 영향이 없다.
