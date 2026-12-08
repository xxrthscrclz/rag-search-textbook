# Elasticsearch로 배우는 RAG 검색

Elasticsearch로 RAG(Retrieval-Augmented Generation)의 검색 단계를 처음부터 끝까지 직접 만들어 보는 교재입니다.
문서를 색인하고, BM25·벡터 검색으로 근거를 찾고, 두 결과를 합쳐 순위를 다듬고, 검색 품질을 숫자로 평가합니다.

장마다 PDF 하나로 나뉘어 있어 지금 공부하는 장만 열어 보면 됩니다. 실습 코드는 `labs/`에 장별로 들어 있습니다.

## 차례

| 장 | 제목 | PDF | 실습 |
| --- | --- | --- | --- |
| 1 | 실습 환경 준비 | [01_실습_환경_준비.pdf](pdf/01_실습_환경_준비.pdf) | [labs/01_setup](labs/01_setup) |

> 나머지 장은 작성 중입니다.

## 실습 시작하기

```bash
git clone https://github.com/xxrthscrclz/rag-search-textbook.git
cd rag-search-textbook
uv sync
cp .env.example .env    # Windows: copy .env.example .env  →  ES_PASSWORD 입력
uv run labs/01_setup/check_es.py
```

자세한 설치 과정은 1장을 보세요.

## 폴더

```text
chapters/   교재 원고 (Markdown) — PDF의 원본
labs/       장별 실습 코드
pdf/        장별 PDF
build/      원고 → PDF 변환 도구
```

## PDF 다시 만들기

Node.js와 Google Chrome이 필요합니다.

```bash
cd build
npm install
node build.mjs        # 모든 장
node build.mjs 01     # 1장만
```

원고 작성 규칙(머리말 항목, 상자·코드 표기법)은 [build/WRITING.md](build/WRITING.md)에 있습니다.

## 출처

국민대학교 2026학년도 2학기 실전프로젝트 강의 자료([jinrang2/2609_kookmin_rag](https://github.com/jinrang2/2609_kookmin_rag))를 바탕으로 다시 구성했습니다.
