# 미리 계산한 bge-m3 벡터

`BAAI/bge-m3`(1,024차원, `normalize_embeddings=True`)로 미리 계산한 벡터다. 모델을 내려받지 못했거나 계산이 느린 컴퓨터에서 16·17·18장 실습을 따라 할 때 쓴다. 모델을 돌릴 수 없는 컴퓨터(torch가 설치되지 않는 Intel 맥·macOS 13 이하, 모델 계산이 매우 느리거나 실패할 수 있는 Windows ARM)는 `uv sync --extra ui`로 numpy·streamlit만 설치한 뒤 이 파일로 진행한다(15장 실습 1절). 17장 `compare_methods.py`와 18장 검색 화면은 모델을 돌릴 수 있는 컴퓨터에서도 이 파일의 질문 벡터를 쓴다. 질문 벡터는 평가 질문 50개뿐이고, 리랭커 점수는 들어 있지 않다. 만든 코드는 `labs/16_vector_search/save_embeddings.py`다.

| 파일 | 내용 | 배열 |
|---|---|---|
| `bge-m3-passages-text.npz` | `corpus.jsonl` 문단 1,000개, 본문만 임베딩 | `ids`, `vectors` (1000×1024), `model` |
| `bge-m3-passages-title-text.npz` | 문단 1,000개, `f"{title}\n{text}"` 임베딩 | `ids`, `vectors` (1000×1024), `model` |
| `bge-m3-queries.npz` | `queries.jsonl` 질문 50개 | `ids`, `texts`, `vectors` (50×1024), `model` |

- 모델 버전은 Hugging Face 커밋 `5617a9f61b028005a4858fdac845db406aefb181`이다. 15~17장 실습 코드의 `MODEL_REVISION`과 같다.
- 벡터는 float32이고, 행 순서는 `ids`의 순서이며 원본 JSONL 파일의 순서와 같다.
- `corpus.jsonl`이나 `queries.jsonl`을 고치면 이 파일들도 `save_embeddings.py`로 다시 만들어야 한다. 실습 코드는 `ids`가 `corpus.jsonl`의 순서와 다르면 멈춘다.
- 계산 장치(CPU·GPU)에 따라 직접 계산한 값과 소수 여섯째 자리쯤이 다를 수 있다. 순위에는 거의 영향이 없다.
- 이 벡터는 `corpus.jsonl`의 제목·본문과 `queries.jsonl`의 질문에서 계산한 것이다. 원본 글의 출처와 라이선스는 상위 폴더 [`README.md`](../README.md)의 「출처와 라이선스」를 따른다.
