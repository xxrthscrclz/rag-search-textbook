"""8장 실습: 실패를 일부러 만들어 보려고 잘못된 줄 두 개를 logs/spring.log 끝에 덧붙인다.

① JSON이 중간에 끊긴 줄     → Filebeat가 해석하지 못한다 → error.message 를 단 문서로 저장된다
② source.ip 가 IP가 아닌 줄 → Elasticsearch가 저장을 거부한다 → Filebeat가 버리고 경고를 남긴다

교재 저장소 폴더에서 실행:
    uv run labs/08_siem_overview/append_bad_lines.py
"""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]  # 교재 저장소 폴더 (labs/08_siem_overview의 두 단계 위)
SPRING_LOG = ROOT / "logs" / "spring.log"


def show(path: Path) -> str:
    """지금 폴더 기준의 짧은 경로로 보여 준다."""
    try:
        return str(path.resolve().relative_to(Path.cwd()))
    except ValueError:
        return str(path)


def main() -> None:
    if not SPRING_LOG.exists():
        raise SystemExit(f"{show(SPRING_LOG)} 파일이 없습니다. 7장의 로그 생성기를 먼저 실행하세요.")

    now = datetime.now().astimezone().isoformat(timespec="milliseconds")
    common = {"@timestamp": now, "event.dataset": "spring.application"}

    # ① 마지막 } 를 잘라 JSON을 망가뜨린다
    broken = json.dumps({**common, "message": "JSON이 중간에 끊긴 줄"}, ensure_ascii=False)[:-1]
    # ② JSON은 멀쩡하지만 source.ip 값이 IP가 아니다 (각 자리는 0~255)
    bad_ip = json.dumps({**common, "source.ip": "999.1.2.3", "message": "IP 형식이 아닌 source.ip"},
                        ensure_ascii=False)

    with SPRING_LOG.open("a", encoding="utf-8", newline="\n") as log_file:
        log_file.write(broken + "\n")
        log_file.write(bad_ip + "\n")

    print(f"{show(SPRING_LOG)} 끝에 잘못된 줄 2개를 덧붙였습니다.")
    print(f"  ① JSON이 끊긴 줄       : {broken[-40:]}")
    print(f"  ② IP가 아닌 source.ip  : {bad_ip[-60:]}")


if __name__ == "__main__":
    main()
