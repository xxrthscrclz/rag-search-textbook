"""11장 실습: MIRACL 코퍼스(JSONL)에서 문단 한 건을 읽고, 그 문단을 판정한 질문을 찾는다.

교재 저장소 폴더에서 실행:
    uv run labs/11_python_nori/read_corpus.py
"""

import json
from pathlib import Path
from pprint import pprint

# 이 파일 위치(labs/11_python_nori)에서 두 단계 위가 저장소 폴더다
DATA = Path(__file__).resolve().parents[2] / "data" / "miracl-ko-small"
DOCID = "64649#3"   # 찾을 문단 ID

# 1) corpus.jsonl은 한 줄에 JSON 객체 하나다. 한 줄씩 읽어 딕셔너리로 바꾼다.
with (DATA / "corpus.jsonl").open(encoding="utf-8") as file:
    for line in file:
        row = json.loads(line)
        if row["docid"] == DOCID:
            article_id, chunk_number = row["docid"].rsplit("#", 1)   # "64649#3" → "64649", "3"
            pprint({
                "title": row["title"],
                "article_id": article_id,
                "chunk_index": int(chunk_number),
                "text": row["text"],
            }, sort_dicts=False)
            break
    else:   # break 없이 끝까지 읽었다면 찾지 못한 것이다
        print(f"{DOCID} 문단이 없습니다.")

# 2) 정답지(qrels.jsonl)에서 이 문단을 판정한 질문을 찾고, 질문 문장은 queries.jsonl에서 가져온다
with (DATA / "queries.jsonl").open(encoding="utf-8") as file:
    questions = {q["query_id"]: q["text"] for q in map(json.loads, file)}

with (DATA / "qrels.jsonl").open(encoding="utf-8") as file:
    for line in file:
        judgment = json.loads(line)
        if judgment["docid"] == DOCID:
            qid = judgment["query_id"]
            print(f"\n질문 {qid} | {questions[qid]} | 관련도 {judgment['relevance']}")
