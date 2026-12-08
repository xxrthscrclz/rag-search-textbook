# 원고 작성 규칙

장 하나 = `chapters/NN_이름.md` 파일 하나 = PDF 하나입니다. GitHub에서도 그대로 읽히도록 GitHub 문법만 씁니다.

## 머리말 (front matter)

```yaml
---
chapter: 1                 # 장 번호
part: 1                    # 1 기초 · 2 검색 · 3 생성 · A 부록 (부마다 색이 다름)
pdf: 01_실습_환경_준비       # 만들어질 PDF 이름
title: 실습 환경 준비
subtitle: 한 줄 소개
goals:                     # 첫 쪽 「이 장에서 배우는 것」
  - …
prereq: 먼저 볼 장
lab: labs/01_setup         # 실습 폴더
data: 사용 데이터 (선택)
---

# 1장. 실습 환경 준비        ← GitHub용 제목. PDF에서는 첫 쪽이 대신하므로 빠짐
```

## 본문

- `## 1. 제목` 처럼 번호를 붙인 절은 첫 쪽 차례에 들어가고 번호 상자로 표시됩니다. `## 정리`, `## 직접 해보기`, `## 완료 확인` 은 번호 없이 씁니다.
- 상자: `> [!NOTE]` 참고 · `> [!TIP]` 팁 · `> [!IMPORTANT]` 중요 · `> [!WARNING]` 주의 · `> [!CAUTION]` 위험
- 코드: ` ```bat Windows `, ` ```bash macOS `, ` ```http Kibana ` 처럼 언어 뒤에 꼬리표를 붙이면 오른쪽 위에 표시됩니다.
- 실행 결과는 ` ```text ` 로 씁니다 (어두운 상자).
- 그림 그리기: ` ```mermaid ` (GitHub에서도 그려짐).
- 그림 파일: `chapters/images/NN/` 에 두고 `![설명](images/NN/파일.png)` — 설명이 그림 아래 캡션이 됩니다.
- 풀이: `<details><summary>3번 풀이</summary> … </details>` — GitHub에서는 접히고, PDF에서는 점선 상자로 펼쳐집니다.
- 체크리스트: `- [ ] 항목`
- 레포 안 파일 링크(`../labs/…`)는 PDF에서 GitHub 주소로 바뀝니다.
