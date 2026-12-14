# Elasticsearch로 배우는 RAG 검색

Elasticsearch로 RAG(Retrieval-Augmented Generation)의 검색 단계를 처음부터 끝까지 직접 만들어 보는 교재입니다.
문서를 색인하고, BM25·벡터 검색으로 근거를 찾고, 두 결과를 합쳐 순위를 다듬고, 검색 품질을 숫자로 평가합니다.

장마다 PDF가 **세 가지**로 나뉘어 있습니다. 필요한 것만 골라 보면 됩니다.

| PDF | 내용 | 이럴 때 |
| --- | --- | --- |
| **개념 정리** | 실습에서 하는 일의 「왜」와 「무엇」만 모음 | 실습 전에 읽기, 복습과 정리 |
| **실습** | 따라 할 순서만 모음. 단계마다 관련 개념 번호(📘 C1…) 표시 | 실습할 때 옆에 띄워 두고 따라 하기 |
| **실습 + 개념 정리** | 가로 방향 A4. 왼쪽은 실습, 오른쪽은 그 단계의 개념 | 처음 공부할 때, 혼자 복습할 때 |

실습에서 다루는 코드와 설정은 PDF에 실려 있고, 실행하는 파일은 `labs/`에 장별로, 3부 데이터는 `data/`에 들어 있습니다.

교재 전체의 구성·원본 강의 자료와의 대응·실습 환경은 [교재 안내 PDF](pdf/00_교재_안내.pdf)(원고 [guide/교재_안내.md](guide/교재_안내.md))에 모았습니다.

## 차례

### 1부 · 기초

| 장 | 제목 | 개념 정리 | 실습 | 실습 + 개념 정리 | 실습 코드 |
| --- | --- | --- | --- | --- | --- |
| 1 | 실습 환경 준비 | [PDF](pdf/개념정리/01_실습_환경_준비_개념정리.pdf) · [원고](chapters/01_setup/concept.md) | [PDF](pdf/실습/01_실습_환경_준비_실습.pdf) · [원고](chapters/01_setup/lab.md) | [PDF](pdf/실습과_개념정리/01_실습_환경_준비_실습과_개념정리.pdf) | [labs/01_setup](labs/01_setup) |
| 2 | 색인과 검색 기초 | [PDF](pdf/개념정리/02_색인과_검색_기초_개념정리.pdf) · [원고](chapters/02_index_search/concept.md) | [PDF](pdf/실습/02_색인과_검색_기초_실습.pdf) · [원고](chapters/02_index_search/lab.md) | [PDF](pdf/실습과_개념정리/02_색인과_검색_기초_실습과_개념정리.pdf) | [labs/02_index_search](labs/02_index_search) |
| 3 | 매핑·템플릿·분석기 | [PDF](pdf/개념정리/03_매핑_템플릿_분석기_개념정리.pdf) · [원고](chapters/03_mapping_analyzer/concept.md) | [PDF](pdf/실습/03_매핑_템플릿_분석기_실습.pdf) · [원고](chapters/03_mapping_analyzer/lab.md) | [PDF](pdf/실습과_개념정리/03_매핑_템플릿_분석기_실습과_개념정리.pdf) | [labs/03_mapping_analyzer](labs/03_mapping_analyzer) |
| 4 | 집계 | [PDF](pdf/개념정리/04_집계_개념정리.pdf) · [원고](chapters/04_aggregations/concept.md) | [PDF](pdf/실습/04_집계_실습.pdf) · [원고](chapters/04_aggregations/lab.md) | [PDF](pdf/실습과_개념정리/04_집계_실습과_개념정리.pdf) | [labs/04_aggregations](labs/04_aggregations) |
| 5 | significant_terms로 특징 찾기 | [PDF](pdf/개념정리/05_significant_terms로_특징_찾기_개념정리.pdf) · [원고](chapters/05_significant_terms/concept.md) | [PDF](pdf/실습/05_significant_terms로_특징_찾기_실습.pdf) · [원고](chapters/05_significant_terms/lab.md) | [PDF](pdf/실습과_개념정리/05_significant_terms로_특징_찾기_실습과_개념정리.pdf) | [labs/05_significant_terms](labs/05_significant_terms) |
| 6 | 종합 실습: 주문 데이터 검색과 분석 | [PDF](pdf/개념정리/06_종합_실습_주문_데이터_검색과_분석_개념정리.pdf) · [원고](chapters/06_ecommerce_project/concept.md) | [PDF](pdf/실습/06_종합_실습_주문_데이터_검색과_분석_실습.pdf) · [원고](chapters/06_ecommerce_project/lab.md) | [PDF](pdf/실습과_개념정리/06_종합_실습_주문_데이터_검색과_분석_실습과_개념정리.pdf) | [labs/06_ecommerce_project](labs/06_ecommerce_project) |

### 2부 · 로그와 보안 관제

| 장 | 제목 | 개념 정리 | 실습 | 실습 + 개념 정리 | 실습 코드 |
| --- | --- | --- | --- | --- | --- |
| 7 | Filebeat로 로그 모으고 대시보드로 보기 | [PDF](pdf/개념정리/07_Filebeat로_로그_모으기_개념정리.pdf) · [원고](chapters/07_filebeat/concept.md) | [PDF](pdf/실습/07_Filebeat로_로그_모으기_실습.pdf) · [원고](chapters/07_filebeat/lab.md) | [PDF](pdf/실습과_개념정리/07_Filebeat로_로그_모으기_실습과_개념정리.pdf) | [labs/07_filebeat](labs/07_filebeat) |
| 8 | SIEM으로 보안 모니터링 구조 잡기 | [PDF](pdf/개념정리/08_SIEM_구조_잡기_개념정리.pdf) · [원고](chapters/08_siem_overview/concept.md) | [PDF](pdf/실습/08_SIEM_구조_잡기_실습.pdf) · [원고](chapters/08_siem_overview/lab.md) | [PDF](pdf/실습과_개념정리/08_SIEM_구조_잡기_실습과_개념정리.pdf) | [labs/08_siem_overview](labs/08_siem_overview) |
| 9 | 탐지 규칙으로 경보 만들고 Webhook으로 보내기 | [PDF](pdf/개념정리/09_탐지_규칙과_경보_전송_개념정리.pdf) · [원고](chapters/09_detection_rules/concept.md) | [PDF](pdf/실습/09_탐지_규칙과_경보_전송_실습.pdf) · [원고](chapters/09_detection_rules/lab.md) | [PDF](pdf/실습과_개념정리/09_탐지_규칙과_경보_전송_실습과_개념정리.pdf) | [labs/09_detection_rules](labs/09_detection_rules) |
| 10 | 대응 앱으로 경보를 받아 계정 차단하기 | [PDF](pdf/개념정리/10_경보로_계정_차단하기_개념정리.pdf) · [원고](chapters/10_response_app/concept.md) | [PDF](pdf/실습/10_경보로_계정_차단하기_실습.pdf) · [원고](chapters/10_response_app/lab.md) | [PDF](pdf/실습과_개념정리/10_경보로_계정_차단하기_실습과_개념정리.pdf) | [labs/10_response_app](labs/10_response_app) |

### 3부 · RAG 검색

| 장 | 제목 | 개념 정리 | 실습 | 실습 + 개념 정리 | 실습 코드 |
| --- | --- | --- | --- | --- | --- |
| 11 | RAG 검색 개론과 Python·Nori | [PDF](pdf/개념정리/11_RAG_검색_개론과_Python_Nori_개념정리.pdf) · [원고](chapters/11_python_nori/concept.md) | [PDF](pdf/실습/11_RAG_검색_개론과_Python_Nori_실습.pdf) · [원고](chapters/11_python_nori/lab.md) | [PDF](pdf/실습과_개념정리/11_RAG_검색_개론과_Python_Nori_실습과_개념정리.pdf) | [labs/11_python_nori](labs/11_python_nori) |
| 12 | 검색용 문서 색인 | [PDF](pdf/개념정리/12_검색용_문서_색인_개념정리.pdf) · [원고](chapters/12_indexing/concept.md) | [PDF](pdf/실습/12_검색용_문서_색인_실습.pdf) · [원고](chapters/12_indexing/lab.md) | [PDF](pdf/실습과_개념정리/12_검색용_문서_색인_실습과_개념정리.pdf) | [labs/12_indexing](labs/12_indexing) |
| 13 | BM25 키워드 검색 | [PDF](pdf/개념정리/13_BM25_키워드_검색_개념정리.pdf) · [원고](chapters/13_bm25/concept.md) | [PDF](pdf/실습/13_BM25_키워드_검색_실습.pdf) · [원고](chapters/13_bm25/lab.md) | [PDF](pdf/실습과_개념정리/13_BM25_키워드_검색_실습과_개념정리.pdf) | [labs/13_bm25](labs/13_bm25) |
| 14 | 검색 평가 | [PDF](pdf/개념정리/14_검색_평가_개념정리.pdf) · [원고](chapters/14_evaluation/concept.md) | [PDF](pdf/실습/14_검색_평가_실습.pdf) · [원고](chapters/14_evaluation/lab.md) | [PDF](pdf/실습과_개념정리/14_검색_평가_실습과_개념정리.pdf) | [labs/14_evaluation](labs/14_evaluation) |
| 15 | 토큰화와 임베딩 | [PDF](pdf/개념정리/15_토큰화와_임베딩_개념정리.pdf) · [원고](chapters/15_embeddings/concept.md) | [PDF](pdf/실습/15_토큰화와_임베딩_실습.pdf) · [원고](chapters/15_embeddings/lab.md) | [PDF](pdf/실습과_개념정리/15_토큰화와_임베딩_실습과_개념정리.pdf) | [labs/15_embeddings](labs/15_embeddings) |
| 16 | 벡터 검색 | [PDF](pdf/개념정리/16_벡터_검색_개념정리.pdf) · [원고](chapters/16_vector_search/concept.md) | [PDF](pdf/실습/16_벡터_검색_실습.pdf) · [원고](chapters/16_vector_search/lab.md) | [PDF](pdf/실습과_개념정리/16_벡터_검색_실습과_개념정리.pdf) | [labs/16_vector_search](labs/16_vector_search) |
| 17 | RRF로 합치고 리랭커로 다듬기 | [PDF](pdf/개념정리/17_RRF와_리랭킹_개념정리.pdf) · [원고](chapters/17_rrf_rerank/concept.md) | [PDF](pdf/실습/17_RRF와_리랭킹_실습.pdf) · [원고](chapters/17_rrf_rerank/lab.md) | [PDF](pdf/실습과_개념정리/17_RRF와_리랭킹_실습과_개념정리.pdf) | [labs/17_rrf_rerank](labs/17_rrf_rerank) |
| 18 | 검색 절차 정리와 검색 화면 | [PDF](pdf/개념정리/18_검색_절차와_검색_화면_개념정리.pdf) · [원고](chapters/18_review_search_ui/concept.md) | [PDF](pdf/실습/18_검색_절차와_검색_화면_실습.pdf) · [원고](chapters/18_review_search_ui/lab.md) | [PDF](pdf/실습과_개념정리/18_검색_절차와_검색_화면_실습과_개념정리.pdf) | [labs/18_review_search_ui](labs/18_review_search_ui) |

## 준비물

- Windows 10 이상 또는 macOS 컴퓨터 (Apple Silicon·Intel 모두 가능. 단 Intel 맥과 macOS 13 이하에서는 15장의 AI 모델 패키지(torch)가 설치되지 않아, 15장의 모델 실습은 출력 예시로 읽고 16장부터 18장까지는 교재 저장소에 들어 있는 미리 계산한 벡터(`--precomputed`)로 실습합니다. Windows ARM(Snapdragon 등)은 x64용 Python·Elasticsearch·Kibana를 에뮬레이션으로 돌리므로 Windows 11이어야 하고, 모델 계산이 매우 느리거나 실패하면 같은 방법으로 진행합니다)
- 메모리 8GB 이상 권장 (Elasticsearch·Kibana·AI 모델을 함께 띄웁니다. 8GB라면 1장 8절에서 Elasticsearch 힙을 2GB로 정합니다)
- 디스크 사용률 85% 아래 (256GB 디스크라면 약 40GB 이상 여유)
- GitHub 계정

## 교재 구성

- **1부 · 기초 (1~6장)**: 실습 환경을 만들고, Kibana Dev Tools로 색인·검색·매핑·분석기·집계를 익힙니다. 6장은 주문 데이터로 푸는 종합 실습입니다.
- **2부 · 로그와 보안 관제 (7~10장)**: Filebeat로 로그를 모아 대시보드로 보고, SIEM 탐지 규칙으로 경보를 만들어 대응 앱까지 연결합니다. 경보를 Webhook으로 보내려면 9장에서 Elastic의 30일 무료 체험판(Trial)을 켭니다. 같은 메이저 버전(8.x)에서 한 번만 켤 수 있으므로 9장 전에는 켜지 않습니다.
- **3부 · RAG 검색 (11~18장)**: 한국어 위키백과 문단 1,000개와 질문 50개로 색인 → BM25 → 검색 평가(nDCG·MRR·Recall) → 임베딩과 벡터 검색 → RRF·리랭커 → 검색 화면까지 RAG의 검색 단계를 만듭니다.

모든 실습은 **내 컴퓨터 한 대**에서 돌아갑니다. 별도의 계산 서버나 유료 서비스가 필요 없습니다. 임베딩·리랭커 모델(bge-m3, bge-reranker-v2-m3)도 내 컴퓨터에서 돌리며, 처음 실행할 때 모두 약 4.6GB를 내려받습니다(bge-m3는 15장, 리랭커는 17장).

## 실습 시작하기

처음이라면 1장 실습을 처음부터 따라 합니다. 요약하면 VS Code·Python·uv·Git을 설치하고(1장 1~4절), 교재 저장소를 내려받아 패키지를 설치합니다(1장 6절).

```bash
git clone https://github.com/xxrthscrclz/rag-search-textbook.git
cd rag-search-textbook
uv sync
cp .env.example .env
```

Windows 명령 프롬프트에서는 `cp` 대신 `copy`를 씁니다. 이어서 Elasticsearch·Kibana를 설치해 켜고(1장 8~10절), `.env`의 `ES_PASSWORD=` 뒤에 `elastic` 비밀번호를 적어 저장한 뒤 접속을 확인합니다(1장 11절).

```bash
uv run labs/01_setup/check_es.py
```

`Elasticsearch 연결 성공`과 서버 버전 `8.19.21`이 나오면 준비가 끝난 것입니다. 15장부터는 AI 모델 패키지가 필요해 `uv sync --all-extras`로 한 번 더 설치하고, 그 뒤로는 `uv sync`를 다시 할 때도 `--all-extras`를 붙입니다(모델을 돌릴 수 없는 컴퓨터는 `--extra ui`, 15장 실습 1절).

## 폴더

```text
chapters/   교재 원고 (Markdown) — 장마다 폴더 하나: chapter.yml · concept.md · lab.md (그림은 images/)
labs/       장별 실습 코드
data/       3부 실습 데이터 (MIRACL 한국어 소규모 평가셋, 본문은 위키백과 CC BY-SA 3.0)
pdf/        PDF — 장별 개념정리/ · 실습/ · 실습과_개념정리/, 교재 안내(00_교재_안내.pdf)
guide/      교재 안내 원고
build/      원고 → PDF 변환 도구
```

## PDF 다시 만들기

Node.js와 Google Chrome이 필요합니다.

```bash
cd build
npm install
node build.mjs
node guide.mjs      # 교재 안내 PDF (pdf/00_교재_안내.pdf) — 장 PDF를 만든 다음에
```

`node build.mjs`는 모든 장을, `node build.mjs 01`은 1장만 만듭니다. 장마다 PDF 세 가지가 함께 만들어집니다. Chrome 위치는 macOS 기본 경로를 씁니다. 다른 곳에 있으면 `CHROME` 환경 변수로 알려 줍니다(Windows 예: `set CHROME=C:\Program Files\Google\Chrome\Application\chrome.exe`).

원고 작성 규칙(머리말 항목, 상자·코드 표기법)은 [build/WRITING.md](build/WRITING.md)에 있습니다.

## 출처

국민대학교 2026학년도 2학기 실전프로젝트 강의 자료([jinrang2/2609_kookmin_rag](https://github.com/jinrang2/2609_kookmin_rag))를 바탕으로 다시 구성했습니다.

3부 실습 데이터는 MIRACL([project-miracl/miracl](https://github.com/project-miracl/miracl), 데이터 카드 Apache-2.0)의 한국어 평가셋에서 골랐습니다. 문단 본문은 한국어 위키백과(2019년 2월 덤프) 기여자들이 쓴 글이라 [CC BY-SA 3.0](https://creativecommons.org/licenses/by-sa/3.0/)을 따릅니다. 자세한 출처와 다시 공개할 때의 조건은 [data/miracl-ko-small/README.md](data/miracl-ko-small/README.md)의 「출처와 라이선스」에 있습니다.

PDF에 쓴 글꼴 Pretendard와 D2Coding은 SIL Open Font License 1.1을 따릅니다. 라이선스 전문은 글꼴 파일과 함께 [build/assets/fonts](build/assets/fonts)에 있습니다.
