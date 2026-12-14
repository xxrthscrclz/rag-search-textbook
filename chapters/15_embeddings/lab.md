# 15장 실습 · 토큰화와 임베딩

이번 장에서는 임베딩 모델 **bge-m3**를 내 컴퓨터에 내려받아, 문장을 숫자 1,024개짜리 벡터로 바꿔 봅니다. 벡터끼리 코사인 유사도를 재 보고, 모델이 문장을 어떤 조각으로 읽는지 들여다본 뒤, 한 번 계산한 벡터를 다시 쓰는 캐시를 만듭니다. 문단 1,000개를 벡터로 색인하는 일은 16장에서 합니다.

> 📘 개념 [C6. 벡터는 언제 만드는가 — 색인과 검색](concept.md#c6-벡터는-언제-만드는가--색인과-검색)

| 파일 | 하는 일 |
| --- | --- |
| [`embeddings.py`](../../labs/15_embeddings/embeddings.py) | 문장 두 개를 벡터로 바꾸고 모양·길이 확인 |
| [`cosine_similarity.py`](../../labs/15_embeddings/cosine_similarity.py) | 질문 세 개의 코사인 유사도 계산 |
| [`tokenize_demo.py`](../../labs/15_embeddings/tokenize_demo.py) | 모델의 토큰 조각 보기, 풀어 쓴 문장과 유사도 비교 |
| [`embedding_cache.py`](../../labs/15_embeddings/embedding_cache.py) | 질문 벡터 LRU 캐시 |

> [!NOTE]
> 원본 강의 자료는 학교 서버가 임베딩을 계산해 주었습니다. 이 교재는 **같은 모델(bge-m3)을 각자 컴퓨터에서** 돌리므로 별도 계정이나 서버 접속 정보가 필요 없습니다. Elasticsearch와 Kibana는 2절에서만 쓰므로, 2절 전에 켜 둡니다. 명령은 교재 저장소 폴더를 VS Code로 열어 그 터미널에서 실행합니다. `uv run …`처럼 `Windows`·`macOS` 표시가 없는 명령 상자는 두 운영체제에서 똑같이 실행합니다.

## 1. 모델 패키지 설치와 디스크 확인

> 📘 개념 [C5. 내 컴퓨터에서 모델 돌리기](concept.md#c5-내-컴퓨터에서-모델-돌리기)

### 디스크 여유 확인

이 장과 17장에서 쓰는 두 모델은 **처음 한 번 약 4.6GB**(bge-m3 약 2.3GB + 리랭커 약 2.3GB)를 내려받습니다. 모델 패키지(PyTorch 등)도 1GB 가까이 차지합니다. 내려받은 뒤에도 디스크 사용률이 **85% 아래**여야 Elasticsearch가 정상으로 동작합니다(1장 C14). Windows는 파일 탐색기 **내 PC**의 C: 드라이브, macOS는 **시스템 설정 → 일반 → 저장 공간**에서 여유 공간을 확인합니다.

> [!TIP]
> 교재를 모두 마친 뒤 두 모델이 차지한 공간을 비우려면, 교재 저장소 폴더에서 `uv run hf cache ls`로 받아 둔 모델을 보고 `uv run hf cache rm model/BAAI/bge-m3 model/BAAI/bge-reranker-v2-m3`로 지웁니다. `Proceed with deletion? [y/N]`이라고 확인을 물으면 `y`를 입력합니다. 지운 뒤 모델을 쓰는 코드를 실행하면 다시 내려받습니다.

### 패키지 설치

1장에서 한 `uv sync`는 기본 패키지(Elasticsearch 클라이언트, 9·10장 웹 앱용 FastAPI 등)만 설치했습니다. 임베딩 모델을 돌리는 `sentence-transformers`와 18장 검색 화면용 `streamlit`은 **추가 패키지(extras)**로 따로 묶여 있습니다. 교재 저장소 폴더에서 다음을 실행합니다.

```bat Windows
cd /d C:\workspace\rag-search-textbook
uv sync --all-extras
```

```bash macOS
cd ~/workspace/rag-search-textbook
uv sync --all-extras
```

`--all-extras`는 `pyproject.toml`의 추가 패키지 묶음(`models`, `ui`)을 모두 설치하라는 뜻입니다. 처음에는 PyTorch 등을 내려받느라 몇 분 걸립니다. torch 설치에서 오류가 나거나 Windows ARM 컴퓨터라면 아래 「모델을 돌릴 수 없는 컴퓨터」를 봅니다. 설치가 끝나면 다음 명령으로 확인합니다.

```bat
uv run python -c "import sentence_transformers as st, torch; print(st.__version__, torch.__version__)"
```

```text
5.7.0 2.15.0
```

앞의 `5.7.0`이 sentence-transformers, 뒤의 `2.15.0`이 torch의 버전입니다. 버전은 저장소의 `uv.lock`에 적힌 대로 설치되므로 보통 위와 같습니다. 오류 없이 버전 두 개가 나오면 됩니다.

Windows에서는 torch 버전 끝에 `2.15.0+cpu`처럼 `+cpu`가 붙습니다. Windows용 기본 PyTorch가 CPU로만 계산하는 판이라는 표시입니다. 이 교재의 실습은 CPU로 충분합니다. Windows에서 이 명령이 `Microsoft Visual C++ Redistributable is not installed` 안내와 `[WinError 126]` 오류로 끝나면 「문제가 생겼을 때」를 봅니다.

> [!WARNING]
> 앞으로 `uv sync`를 다시 실행할 때도 **`--all-extras`를 붙입니다**(아래 「모델을 돌릴 수 없는 컴퓨터」에 해당하면 그 대신 `--extra ui`). 붙이지 않으면 uv가 「목록에 없는 패키지」로 보고 sentence-transformers와 streamlit을 지웁니다.

### 모델을 돌릴 수 없는 컴퓨터

모델을 계산하는 패키지 PyTorch(`torch`)에는 정해진 컴퓨터용 설치 파일만 있습니다(개념 C5). 다음 표의 맥에서는 `uv sync --all-extras`가 torch에서 멈추고, 추가 패키지가 **하나도 설치되지 않습니다.**

| 컴퓨터 | 확인하는 곳 |
| --- | --- |
| Intel 맥 | **Apple 메뉴 → 이 Mac에 관하여**의 칩(프로세서)이 Intel |
| macOS 13(Ventura) 이하의 맥 | 같은 창의 macOS 버전이 13 이하 |

이때 나오는 오류는 다음과 같습니다(뒤에 `hint:`로 시작하는 설명이 이어집니다).

```text
error: Distribution `torch==2.15.0 @ registry+https://pypi.org/simple` can't be installed because it doesn't have a source distribution or wheel for the current platform
```

**Windows ARM 컴퓨터**(Snapdragon 등)는 사정이 다릅니다. **설정 → 시스템 → 정보**의 시스템 종류가 「ARM 기반 프로세서」이면 여기에 해당합니다. 이 컴퓨터에서는 1장에서 설치한 x64 Python이 에뮬레이션으로 돌아갑니다. torch가 설치되더라도 모델 계산이 매우 느리거나 실패할 수 있고, 그때는 같은 방법(`uv sync --extra ui` + `--precomputed`)으로 진행합니다.

이런 컴퓨터는 검색 화면 패키지 묶음(`ui`)만 설치합니다. streamlit과 함께, 미리 계산한 벡터 파일을 읽는 numpy(숫자 배열을 다루는 Python 패키지)도 설치됩니다.

```bat
uv sync --extra ui
```

그다음 15장은 2절만 따라 하고, 16~18장은 저장소의 **미리 계산한 bge-m3 벡터**(`data/miracl-ko-small/embeddings/`, 16장 개념 C5)로 진행합니다. Python 실습에 `--precomputed`를 붙이면 모델 대신 이 파일을 읽습니다. 질문 벡터는 평가 질문 50개(`queries.jsonl`)에만 있어서, 교재에 나오는 질문은 모두 들어 있지만 직접 지은 질문은 검색할 수 없습니다. 리랭커는 질문과 문단을 함께 넣어 그때그때 계산하므로(17장 C7) 미리 계산한 파일이 없습니다.

| 장 | `--precomputed`로 할 수 있는 것 | 할 수 없는 것 (출력 예시로 읽기) |
| --- | --- | --- |
| 15장 | 2절 Kibana 사용자 사전 | 3~6절과 직접 해보기 (문장을 모델로 직접 임베딩) |
| 16장 | Kibana 실습 전부, `vector_search.py --precomputed`, `index_bge_m3.py --precomputed`(`--title` 포함) | 2절 가)의 직접 계산, 7절 `save_embeddings.py`, 50개 밖의 질문 |
| 17장 | Kibana 실습 전부, `rrf.py --precomputed`(필터·가중치·최소 유사도 포함), `es_rrf.py --precomputed`(체험판일 때), `compare_methods.py --no-rerank` | `rerank.py`, `rrf.py --rerank`, `compare_methods.py`의 RRF+리랭킹 줄 |
| 18장 | 검색 화면 전체 (평가 질문 50개) | 검색 비교 탭의 **리랭킹** 체크박스 |

나중에 모델을 돌릴 수 있는 컴퓨터로 옮기면 `uv sync --all-extras`로 모두 설치할 수 있습니다.

## 2. BM25의 한계 다시 보기 — 사용자 사전

> 📘 개념 [C1. BM25의 한계 — 낱말이 다르면 놓친다](concept.md#c1-bm25의-한계--낱말이-다르면-놓친다)

Kibana Dev Tools에서 신조어 `얼죽아`(얼어 죽어도 아이스 아메리카노)가 어떻게 나뉘는지 봅니다. 두 요청을 차례로 실행합니다. 두 번째 요청은 Nori 토크나이저에 사용자 사전 규칙(`user_dictionary_rules`)을 하나 넣은 것입니다.

```http Kibana
POST /_analyze
{
  "tokenizer": "nori_tokenizer",
  "text": "얼죽아"
}

POST /_analyze
{
  "tokenizer": {
    "type": "nori_tokenizer",
    "user_dictionary_rules": ["얼죽아"]
  },
  "text": "얼죽아"
}
```

응답의 `tokens` 목록에서 `token` 값만 추려 보면 다음과 같습니다.

| 요청 | 토큰 |
| --- | --- |
| 기본 Nori | `얼` `죽` `아` |
| 사용자 사전에 `얼죽아` 등록 | `얼죽아` |

기본 Nori는 사전에 없는 말을 세 토큰으로 쪼갭니다. 이대로 색인하면 `얼죽아` 검색이 `얼`이나 `아`만 겹치는 문서에도 걸릴 수 있습니다. 사용자 사전에 등록하면 한 토큰으로 만들 수 있지만, 이미 색인된 문서에는 쪼개진 토큰이 저장되어 있으므로 사전을 바꾼 뒤 **다시 색인**해야 합니다. 이런 사전 관리 없이 뜻으로 찾는 방법이 이제부터 만드는 임베딩입니다.

## 3. 문장을 벡터로 — 첫 임베딩

> 📘 개념 [C2. 벡터와 임베딩](concept.md#c2-벡터와-임베딩)

[`labs/15_embeddings/embeddings.py`](../../labs/15_embeddings/embeddings.py) 전체입니다. 한국어 문장과 영어 문장을 한 번에 벡터로 바꿉니다.

```python file=labs/15_embeddings/embeddings.py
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
```

> [!IMPORTANT]
> 코드 위쪽의 `os.environ.setdefault("DISABLE_SAFETENSORS_CONVERSION", "1")` 줄은 **지우지 마세요.** 이 줄이 없으면 같은 모델을 다른 형식으로 2.3GB 더 내려받습니다(개념 C5). 이 장의 모든 코드가 모델을 불러오기 전에 이 줄을 둡니다.

실행합니다. **처음 실행할 때는** 모델 파일(`pytorch_model.bin` 등)을 내려받는 진행 막대가 나오고, 인터넷 속도에 따라 몇 분 걸립니다. 두 번째부터는 내려받지 않고 바로 시작합니다.

```bat
uv run labs/15_embeddings/embeddings.py
```

```text
Warning: You are sending unauthenticated requests to the HF Hub. Please set a HF_TOKEN to enable higher rate limits and faster downloads.
Loading weights: 100%|██████████| 391/391 [00:00<00:00, 49052.52it/s]
계산 장치: mps:0
벡터 모양: (2, 1024)

서울은 대한민국의 수도이다.
  앞 5개 값: [0.0012, 0.064, -0.0308, -0.0015, -0.0147]
  벡터 길이: 1.0000

The capital of France is Paris.
  앞 5개 값: [0.0257, 0.0515, -0.0293, 0.027, -0.0249]
  벡터 길이: 1.0000
```

| 출력 | 뜻 |
| --- | --- |
| `Warning: … HF_TOKEN …` | Hugging Face에 로그인하지 않고 모델 정보를 확인했다는 안내. 공개 모델이라 토큰 없이 받을 수 있으므로 무시합니다 |
| `Loading weights` | 저장된 모델 파일을 메모리에 올리는 진행 막대 |
| `UserWarning: … cache-system uses symlinks …` | Windows에서 처음 내려받을 때 나올 수 있는 안내. 무시해도 됩니다(「문제가 생겼을 때」) |
| `계산 장치` | `mps:0`은 Apple Silicon GPU, `cpu`는 CPU, `cuda:0`은 NVIDIA GPU. 장치마다 벡터 값의 끝자리가 아주 조금 다를 수 있습니다 |
| `벡터 모양: (2, 1024)` | 문장 2개 × 숫자 1,024개 |
| `벡터 길이: 1.0000` | `normalize_embeddings=True`로 길이를 1로 맞췄음 |

`model.encode()`에 문장 **목록**을 넣으면 여러 문장을 한 번에 계산합니다. 색인할 때는 이렇게 묶어서 넣고, 검색할 때는 질문 하나를 넣습니다.

코드의 `MODEL_REVISION`은 받을 모델 버전을 커밋으로 고정해, 언제 받아도 교재와 같은 파일을 받게 합니다. 다른 버전을 쓰면 점수가 조금 달라질 수 있습니다(개념 C5).

## 4. 코사인 유사도 직접 계산하기

> 📘 개념 [C3. 코사인 유사도와 정규화](concept.md#c3-코사인-유사도와-정규화)

[`labs/15_embeddings/cosine_similarity.py`](../../labs/15_embeddings/cosine_similarity.py)는 질문 세 개를 임베딩하고 두 개씩 짝지어 코사인 유사도를 계산합니다. 공식(내적 ÷ 길이의 곱)을 Python 기본 함수로 그대로 옮겼습니다. `sumprod`는 같은 자리끼리 곱해 더하고(내적), `hypot`은 제곱해 더한 뒤 제곱근을 씌웁니다(길이).

```python file=labs/15_embeddings/cosine_similarity.py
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
```

```bat
uv run labs/15_embeddings/cosine_similarity.py
```

```text
혼다 미나코의 출생 병원은 어디인가요?  ↔  혼다 미나코의 출생지는 어디인가요?
  코사인 유사도 0.8523 · 내적 0.8523
혼다 미나코의 출생 병원은 어디인가요?  ↔  인간의 몸에는 몇 개의 뼈가 있는가?
  코사인 유사도 0.3515 · 내적 0.3515
혼다 미나코의 출생지는 어디인가요?  ↔  인간의 몸에는 몇 개의 뼈가 있는가?
  코사인 유사도 0.3578 · 내적 0.3578
```

이 절부터는 출력 예시에서 `Warning`과 `Loading weights` 줄을 생략합니다.

- 같은 인물의 출생을 묻는 두 질문은 0.85로 높고, 뼈 개수 질문과는 0.35 안팎입니다.
- 관련 없는 질문끼리도 0이 아닙니다. 유사도는 같은 모델 안에서 **크고 작음을 비교**하는 데 씁니다.
- 벡터를 정규화했으므로 코사인 유사도와 내적이 같습니다. 그래서 정규화한 벡터는 내적만으로 비교할 수 있습니다.

## 5. 모델은 문장을 어떻게 나누나 — 토큰 조각

> 📘 개념 [C4. 모델의 토큰화 — 하위 낱말 조각](concept.md#c4-모델의-토큰화--하위-낱말-조각)

줄임말 `자만추`(자연스러운 만남 추구)가 든 원문, 그것을 풀어 쓴 문장, 비교 기준 문장을 준비했습니다. 모델의 토크나이저가 세 문장을 어떻게 나누는지 보고, 세 쌍의 코사인 유사도를 비교합니다. 특히 **풀어 쓴 뒤 기준 문장과의 유사도가 어떻게 달라지는지** 봅니다.

```python file=labs/15_embeddings/tokenize_demo.py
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
```

```bat
uv run labs/15_embeddings/tokenize_demo.py
```

```text
토큰화: 난 인위적인 소개팅보다 자만추 스타일이야.
  조각 14개: ['▁난', '▁인', '위', '적인', '▁소개', '팅', '보다', '▁자', '만', '추',
    '▁스타일', '이', '야', '.']

토큰화: 난 인위적인 소개팅보다 자연스럽게 사람을 만나서 친해지는 방식을 선호해.
  조각 20개: ['▁난', '▁인', '위', '적인', '▁소개', '팅', '보다', '▁자연스럽게',
    '▁사람을', '▁만나', '서', '▁친', '해', '지는', '▁방식', '을', '▁선', '호', '해', '.']

토큰화: 소개팅처럼 억지로 짜인 자리보다는 학교, 직장, 모임 등 일상에서 자연스럽게
        인연이 생기는 것을 좋아한다.
  조각 30개: ['▁소개', '팅', '처럼', '▁', '억', '지로', '▁', '짜', '인', '▁자리',
    '보다는', '▁학교', ',', '▁직장', ',', '▁모', '임', '▁등', '▁일상', '에서',
    '▁자연스럽게', '▁인', '연', '이', '▁생기', '는', '▁것을', '▁좋아', '한다', '.']

코사인 유사도
  원문 ↔ 풀어 쓴 문장: 0.8216
  원문 ↔ 기준 문장: 0.6551
  풀어 쓴 문장 ↔ 기준 문장: 0.7944
```

- `자만추`는 `▁자` `만` `추` 세 조각으로 쪼개졌습니다. 조각 사전에 없는 말이라 글자 단위로 나뉜 것입니다. `▁`는 앞에 띄어쓰기가 있던 낱말의 시작 표시입니다.
- 풀어 쓴 문장에는 `▁자연스럽게`처럼 기준 문장과 같은 조각이 생겼습니다. 기준 문장과의 유사도가 **0.6551 → 0.7944**로 올라갔습니다.
- 모델에는 사용자 사전을 넣을 수 없으므로, 낯선 줄임말은 **풀어 써서** 모델이 아는 조각으로 바꾸는 것이 효과적입니다. 사람도 낯선 말을 풀어 주면 더 잘 알아듣는 것과 같습니다.

## 6. 질문 벡터 캐시 만들기

> 📘 개념 [C7. 임베딩 캐시 — 계산을 아끼는 방법](concept.md#c7-임베딩-캐시--계산을-아끼는-방법)

같은 질문은 같은 벡터가 되므로, 한 번 계산한 벡터를 저장해 두었다가 다시 씁니다. [`labs/15_embeddings/embedding_cache.py`](../../labs/15_embeddings/embedding_cache.py)는 `(모델 이름, 질문)`을 키로 벡터를 최대 128개까지 메모리에 저장하고, 넘치면 가장 오래 쓰지 않은 항목부터 지웁니다(LRU).

```python file=labs/15_embeddings/embedding_cache.py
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
```

```bat
uv run labs/15_embeddings/embedding_cache.py
```

```text
모델 계산 ·   34.619ms · 혼다 미나코의 출생 병원은 어디인가요?
모델 계산 ·   26.900ms · 인간의 몸에는 몇 개의 뼈가 있는가?
캐시 적중 ·    0.004ms · 혼다 미나코의 출생 병원은 어디인가요?

벡터 차원: 1024
1번과 3번 벡터가 같은가요? True
캐시에 저장된 벡터: 2개
```

- 세 번째 질문은 첫 질문과 같아서 모델을 거치지 않고 캐시에서 꺼냈습니다. 계산 시간이 수십 ms에서 1ms보다 훨씬 짧게 줄었습니다. 시간 값은 실행할 때마다, 컴퓨터마다 다르고, CPU만 쓰는 컴퓨터에서는 「모델 계산」 쪽이 더 깁니다.
- `model.encode("준비 운동")`은 비교를 공정하게 하려는 줄입니다. 모델의 첫 계산에는 장치를 준비하는 시간이 더해지기 때문입니다.
- 이 캐시는 메모리에 있으므로 프로그램이 끝나면 사라집니다. 16장에서는 계산한 벡터를 **파일로 저장**해 두고 다시 쓰는 방법을 봅니다.

## 직접 해보기

> 📘 개념 [C2. 벡터와 임베딩](concept.md#c2-벡터와-임베딩) · [C4. 모델의 토큰화 — 하위 낱말 조각](concept.md#c4-모델의-토큰화--하위-낱말-조각) · [C7. 임베딩 캐시 — 계산을 아끼는 방법](concept.md#c7-임베딩-캐시--계산을-아끼는-방법)

1. `cosine_similarity.py`의 `questions`를 가상 학사 안내의 세 문장 「이미 신청한 강의를 다른 강의로 바꿀 수 있나요?」, 「수강 정정 기간에는 신청 과목을 변경할 수 있다.」, 「도서관은 밤 10시까지 문을 연다.」로 바꿔 실행해 보세요. 질문과 근거 문장의 유사도가 질문과 도서관 문장의 유사도보다 높게 나오나요?
2. `tokenize_demo.py`의 `sentences`에 `"얼죽아"`를 넣어 모델이 어떤 조각으로 나누는지 보고, 2절의 기본 Nori 결과와 비교해 보세요.
3. `embedding_cache.py`의 `MAX_CACHE_SIZE`를 `1`로 바꿔 실행하면 세 번째 질문이 「캐시 적중」인지 「모델 계산」인지 예상해 보고, 실행해 확인해 보세요.

세 문제 모두 실습 파일을 고쳐 저장한 뒤 다시 실행합니다. 확인했으면 고친 곳을 원래대로 되돌립니다.

<details>
<summary>1번 풀이</summary>

```text
이미 신청한 강의를 다른 강의로 바꿀 수 있나요?  ↔  수강 정정 기간에는 신청 과목을 변경할 수 있다.
  코사인 유사도 0.6887 · 내적 0.6887
이미 신청한 강의를 다른 강의로 바꿀 수 있나요?  ↔  도서관은 밤 10시까지 문을 연다.
  코사인 유사도 0.4035 · 내적 0.4035
수강 정정 기간에는 신청 과목을 변경할 수 있다.  ↔  도서관은 밤 10시까지 문을 연다.
  코사인 유사도 0.4532 · 내적 0.4532
```

뜻을 가진 낱말 가운데 겹치는 것은 「신청」 하나뿐인데도 질문과 근거 문장(0.69)이 질문과 도서관 문장(0.40)보다 훨씬 가깝게 나옵니다. 「강의를 바꾸다」와 「과목을 변경하다」의 뜻이 가깝다는 것을 모델이 벡터로 나타낸 것입니다.

</details>

<details>
<summary>2번 풀이</summary>

모델은 `['▁', '얼', '죽', '아']`로 나눕니다. 맨 앞 `▁`는 낱말 시작 표시이고, 나머지는 기본 Nori와 마찬가지로 한 글자씩입니다. Nori는 사용자 사전으로 `얼죽아`를 한 토큰으로 만들 수 있지만, 모델의 조각 사전은 학습 때 정해져 있어 낱말을 등록해 쓸 수 없습니다. 모델에게는 「얼어 죽어도 아이스 아메리카노」처럼 풀어 쓴 문장을 주는 편이 뜻을 더 잘 전합니다.

</details>

<details>
<summary>3번 풀이</summary>

「모델 계산」입니다. 두 번째 질문을 넣는 순간 캐시가 2개가 되어 한도(1개)를 넘으므로, 가장 오래 쓰지 않은 첫 질문이 지워집니다. 세 번째 질문은 캐시에 없어 다시 계산합니다.

```text
모델 계산 ·   33.781ms · 혼다 미나코의 출생 병원은 어디인가요?
모델 계산 ·   27.008ms · 인간의 몸에는 몇 개의 뼈가 있는가?
모델 계산 ·   27.675ms · 혼다 미나코의 출생 병원은 어디인가요?

벡터 차원: 1024
1번과 3번 벡터가 같은가요? True
캐시에 저장된 벡터: 1개
```

시간 값은 실행할 때마다 다릅니다. 다시 계산해도 1번과 3번 벡터는 같습니다. 같은 모델에 같은 글을 넣으면 같은 벡터가 나오기 때문이고, 이것이 캐시를 써도 되는 이유입니다.

</details>

## 완료 확인

- [ ] `uv sync --all-extras` 후 sentence-transformers와 torch 버전이 출력된다.
- [ ] Kibana에서 사용자 사전 유무에 따라 `얼죽아`의 토큰이 달라지는 것을 확인했다.
- [ ] `embeddings.py`가 `벡터 모양: (2, 1024)`과 `벡터 길이: 1.0000`을 출력했다.
- [ ] `cosine_similarity.py`에서 출생 질문 두 개의 유사도가 뼈 질문보다 높게 나왔다.
- [ ] `tokenize_demo.py`에서 `자만추`가 쪼개지는 것과, 풀어 쓴 뒤 유사도가 오르는 것을 확인했다.
- [ ] `embedding_cache.py`에서 세 번째 질문이 「캐시 적중」으로 나왔다.

## 정리

- 임베딩 모델 패키지는 `uv sync --all-extras`로 설치하고, 모델은 처음 실행할 때 내려받아 내 컴퓨터에 저장해 둡니다.
- 모델을 불러오기 전에 `DISABLE_SAFETENSORS_CONVERSION`을 설정해 같은 모델을 두 번 받지 않게 합니다.
- `model.encode(문장 목록, normalize_embeddings=True)`는 길이 1인 1,024차원 벡터를 돌려주고, 정규화한 벡터의 내적이 곧 코사인 유사도입니다.
- 모델은 조각 사전으로 글을 나누므로, 줄임말은 풀어 쓰면 뜻이 잘 전해집니다.
- 같은 질문의 벡터는 캐시에 저장해 두고 다시 씁니다.

## 문제가 생겼을 때

> 📘 개념 [C5. 내 컴퓨터에서 모델 돌리기](concept.md#c5-내-컴퓨터에서-모델-돌리기)

| 증상 | 확인할 것 |
| --- | --- |
| `uv sync`에서 `… found in current directory or any parent directory`, 또는 `uv run`에서 `Failed to spawn: labs/…` | 교재 저장소 폴더 밖에서 실행했습니다. 터미널 줄 앞의 경로가 `rag-search-textbook`으로 끝나는지 보고, 아니면 1절처럼 `cd`로 그 폴더로 옮기거나 교재 저장소를 연 VS Code 창의 터미널에서 다시 실행합니다. |
| `ModuleNotFoundError: No module named 'sentence_transformers'` | 추가 패키지가 설치되지 않았습니다. 교재 저장소 폴더에서 `uv sync --all-extras`를 실행합니다. 예전에 `uv sync`만 다시 실행했다면 그때 지워진 것입니다. |
| `uv sync --all-extras`가 torch에서 실패한다 (`doesn't have a source distribution or wheel for the current platform`) | torch 2.15에는 **Intel 맥**과 **macOS 13 이하**용 설치 파일이 없습니다. `uv sync --extra ui`로 검색 화면 패키지만 설치하고, 16~18장은 `--precomputed`로 진행합니다. 할 수 있는 것과 없는 것은 1절 「모델을 돌릴 수 없는 컴퓨터」의 표에 있습니다. |
| Windows에서 `Microsoft Visual C++ Redistributable is not installed` 안내 뒤 `OSError: [WinError 126] … c10.dll …`로 끝난다 | torch를 실행하는 데 필요한 Microsoft C++ 파일(`msvcp140.dll`)이 컴퓨터에 없습니다. Microsoft의 [지원되는 최신 Visual C++ 재배포 가능 패키지 다운로드](https://learn.microsoft.com/ko-kr/cpp/windows/latest-supported-vc-redist) 페이지에서 **X64** 줄의 링크(`vc_redist.x64.exe`)로 내려받아 설치하고, 새 터미널에서 다시 실행합니다. Windows ARM 컴퓨터도 x64 Python을 쓰므로 같은 X64 파일을 설치합니다. |
| Windows ARM(Snapdragon 등)에서 모델 계산이 매우 느리거나 실패한다 | 1장에서 설치한 x64 Python이 에뮬레이션으로 돌아가기 때문입니다. `uv sync --extra ui`로 검색 화면 패키지만 설치하고 `--precomputed`로 진행합니다(1절 「모델을 돌릴 수 없는 컴퓨터」). |
| 모델을 내려받다가 멈추거나 `ConnectionError`, `SSL` 오류가 난다 | 인터넷 연결을 확인하고 다시 실행합니다. 받다 만 파일은 이어서 받습니다. 회사·학교 네트워크에서 `huggingface.co` 접속이 막혀 있다면 다른 네트워크에서 한 번 받아 둡니다. 그 뒤에는 인터넷 없이도 실행됩니다. |
| `No space left on device`, 또는 모델을 받은 뒤 Elasticsearch 색인이 막힌다 | 디스크가 부족합니다. 두 모델에 약 4.6GB가 필요하고, 받은 뒤에도 사용률이 85% 아래여야 합니다(1장 C14). |
| 같은 모델을 한 번 더 내려받는다 (`model.safetensors`) | 코드에서 `DISABLE_SAFETENSORS_CONVERSION` 줄이 빠졌거나 `from sentence_transformers …`보다 아래에 있습니다. 모델을 불러오기 전에 두어야 합니다. |
| Windows에서 `cache-system uses symlinks` 경고가 나온다 | 개발자 모드가 꺼진 Windows에서는 심볼릭 링크(다른 파일을 가리키는 링크 파일)를 만들 수 없다는 안내입니다. 모델은 링크 없이 실제 파일로 정상 저장되므로 무시해도 됩니다. 같은 모델의 여러 판을 받을 때는 파일을 판마다 따로 저장해 디스크를 더 쓰지만, 모델마다 한 판만 받는 이 교재에서는 차이가 거의 없습니다. |
| 실행이 매우 느리거나 컴퓨터가 버벅인다 | 메모리가 부족할 수 있습니다. 모델 하나를 쓰는 실습이 CPU로 약 2GB, Apple Silicon 맥의 GPU로 약 4GB를 쓰므로(개념 C5) 브라우저 탭 등 다른 프로그램을 닫고 다시 실행합니다. |
| `계산 장치: cpu`로 나오는데 GPU가 있다 | Windows의 기본 PyTorch는 CPU용입니다(버전 끝의 `+cpu`). 이 교재의 실습은 CPU로도 충분히 돌아가므로 그대로 진행해도 됩니다. |
