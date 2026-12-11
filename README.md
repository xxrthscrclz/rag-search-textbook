# Elasticsearch로 배우는 RAG 검색

Elasticsearch로 RAG(Retrieval-Augmented Generation)의 검색 단계를 처음부터 끝까지 직접 만들어 보는 교재입니다.
문서를 색인하고, BM25·벡터 검색으로 근거를 찾고, 두 결과를 합쳐 순위를 다듬고, 검색 품질을 숫자로 평가합니다.

장마다 PDF가 **세 가지**로 나뉘어 있습니다. 필요한 것만 골라 보면 됩니다.

| PDF | 내용 | 이럴 때 |
| --- | --- | --- |
| **개념 정리** | 실습에서 하는 일의 「왜」와 「무엇」만 모음 | 수업 전 예습, 시험·복습 |
| **실습** | 따라 할 순서만 모음. 단계마다 관련 개념 번호(📘 C1…) 표시 | 실습 시간에 옆에 띄워 두고 따라 하기 |
| **실습 + 개념 정리** | 가로 방향 A4. 왼쪽은 실습, 오른쪽은 그 단계의 개념 | 처음 공부할 때, 혼자 복습할 때 |

실습 코드와 설정 파일은 PDF 안에 **전부** 들어 있어 PDF만 보고도 따라 할 수 있습니다. 같은 파일이 `labs/`에 장별로 들어 있습니다.

## 차례

| 장 | 제목 | 개념 정리 | 실습 | 실습 + 개념 정리 | 실습 코드 |
| --- | --- | --- | --- | --- | --- |
| 1 | 실습 환경 준비 | [PDF](pdf/개념정리/01_실습_환경_준비_개념정리.pdf) · [원고](chapters/01_setup/concept.md) | [PDF](pdf/실습/01_실습_환경_준비_실습.pdf) · [원고](chapters/01_setup/lab.md) | [PDF](pdf/실습과_개념정리/01_실습_환경_준비_실습과_개념정리.pdf) | [labs/01_setup](labs/01_setup) |

> 나머지 장은 작성 중입니다.

## 준비물

- Windows 10 이상 또는 macOS 컴퓨터 (Apple Silicon·Intel 모두 가능)
- 디스크 사용률 85% 아래 (256GB 디스크라면 약 40GB 이상 여유)
- GitHub 계정

## 앞으로 다룰 내용

1장의 환경 위에서 RAG의 검색 단계를 차례로 만듭니다: 문서 색인 → BM25 키워드 검색(한국어 Nori) → 정답지로 검색 품질 평가(nDCG·MRR·Recall) → 임베딩과 벡터 검색 → RRF로 결과 합치기·리랭커로 순서 다듬기 → 검색 화면.

## 실습 시작하기

```bash
git clone https://github.com/xxrthscrclz/rag-search-textbook.git
cd rag-search-textbook
uv sync
cp .env.example .env
uv run labs/01_setup/check_es.py
```

1장 8~10절에서 Elasticsearch를 설치하고 켠 뒤에 실행합니다. Windows 명령 프롬프트에서는 `cp` 대신 `copy`를 씁니다. `.env`를 만든 뒤 `ES_PASSWORD=` 뒤에 Elasticsearch 비밀번호를 적어야 `check_es.py`가 접속합니다. 자세한 설치 과정은 1장을 보세요.

## 폴더

```text
chapters/   교재 원고 (Markdown) — 장마다 폴더 하나: chapter.yml · concept.md · lab.md · images/
labs/       장별 실습 코드
pdf/        장별 PDF — 개념정리/ · 실습/ · 실습과_개념정리/
build/      원고 → PDF 변환 도구
```

## PDF 다시 만들기

Node.js와 Google Chrome이 필요합니다.

```bash
cd build
npm install
node build.mjs
```

`node build.mjs`는 모든 장을, `node build.mjs 01`은 1장만 만듭니다. 장마다 PDF 세 가지가 함께 만들어집니다. Chrome 위치는 macOS 기본 경로를 씁니다. 다른 곳에 있으면 `CHROME` 환경 변수로 알려 줍니다(Windows 예: `set CHROME=C:\Program Files\Google\Chrome\Application\chrome.exe`).

원고 작성 규칙(머리말 항목, 상자·코드 표기법)은 [build/WRITING.md](build/WRITING.md)에 있습니다.

## 출처

국민대학교 2026학년도 2학기 실전프로젝트 강의 자료([jinrang2/2609_kookmin_rag](https://github.com/jinrang2/2609_kookmin_rag))를 바탕으로 다시 구성했습니다.
