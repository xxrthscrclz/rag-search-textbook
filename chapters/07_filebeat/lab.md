# 7장 실습 · Filebeat로 로그 모으고 대시보드로 보기

웹 서버(Nginx)와 앱(Spring Boot)이 남긴 것처럼 꾸민 **샘플 로그**를 Python으로 만들고, **Filebeat**로 Elasticsearch에 모은 뒤, Kibana에서 검색하고 차트로 봅니다. 실제 Nginx나 Spring 앱은 설치하지 않습니다. 여기서 모은 로그는 8장(SIEM 구조), 9장(탐지 규칙과 경보), 10장(대응 앱)에서 그대로 씁니다.

> 📘 개념 [C1. 로그 — 시스템이 남기는 사건 기록](concept.md#c1-로그--시스템이-남기는-사건-기록)

```mermaid
flowchart LR
    G["generate_sample_logs.py"] --> L["logs/nginx.log<br/>logs/spring.log"]
    L --> F["Filebeat"]
    F --> E[("Elasticsearch<br/>filebeat-8.19.21")]
    E --> K["Kibana<br/>Discover · 대시보드"]
```

> [!IMPORTANT]
> 1장에서 설치한 **Elasticsearch와 Kibana가 켜져 있어야** 합니다(1장 8·9절의 실행 명령). 이번 장에서는 터미널을 하나 더 열어 Filebeat를 실행하므로, 모두 세 개(Elasticsearch, Kibana, Filebeat)가 켜진 상태가 됩니다. 명령은 1장처럼 Windows 명령 프롬프트(cmd)와 macOS 터미널로 나눠 적었습니다. 운영체제 표시가 없는 명령 상자(`uv run …`)는 Windows와 macOS에서 같습니다.

## 1. 샘플 로그 만들기

> 📘 개념 [C2. 프록시 — 요청을 대신 전달하는 서버](concept.md#c2-프록시--요청을-대신-전달하는-서버) · [C4. 두 가지 로그 형식 — 접근 로그와 JSON 로그](concept.md#c4-두-가지-로그-형식--접근-로그와-json-로그)

[`labs/07_filebeat/generate_sample_logs.py`](../../labs/07_filebeat/generate_sample_logs.py)는 요청 하나를 Nginx 접근 로그 한 줄과 Spring JSON 로그 한 줄로 함께 기록합니다. 실제로 네트워크 요청을 보내지는 않고 파일만 씁니다.

```python file=labs/07_filebeat/generate_sample_logs.py
"""7장 실습: Filebeat·SIEM 실습에 쓸 샘플 로그를 만든다 (실제 요청은 보내지 않는다).

같은 요청을 두 가지 형식으로 함께 기록한다.
    logs/nginx.log   Nginx 접근 로그 — 정해진 순서의 텍스트
    logs/spring.log  Spring Boot 앱 로그 — 한 줄에 JSON 하나 (ECS 필드 이름)

교재 저장소 폴더에서 실행:
    최근 60분 로그를 새로 만들기:
        uv run labs/07_filebeat/generate_sample_logs.py
    최근 1분 로그를 뒤에 덧붙이기:
        uv run labs/07_filebeat/generate_sample_logs.py --minutes 1 --append
"""

from __future__ import annotations

import argparse
import json
import random
from collections import Counter
from dataclasses import dataclass, replace
from datetime import datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]  # 교재 저장소 폴더 (labs/07_filebeat의 두 단계 위)

PATHS = ("/api/products", "/api/orders", "/api/customers", "/api/documents/search")
METHODS = ("GET", "POST")
CLIENT_IPS = ("10.20.0.10", "10.20.0.11", "10.20.0.12", "10.20.0.13")  # 일반 사용자
# 공격 IP는 문서 예시용으로 예약된 주소다. 실제 공격자가 아니다.
ATTACK_IPS = ("198.51.100.23", "203.0.113.45", "203.0.113.66", "198.51.100.99")
SCAN_PATHS = (
    "/.env", "/.git/config", "/wp-login.php", "/phpmyadmin/",
    "/actuator/env", "/actuator/heapdump", "/admin", "/backup.sql",
    "/config.yml", "/server-status",
)
SQL_PATHS = (
    "/api/products?id=1%20OR%201%3D1",
    "/api/documents/search?q=%27%20UNION%20SELECT%20username%2Cpassword%20FROM%20users--",
    "/api/products?id=1%3BSELECT%20SLEEP%285%29--",
)
REFERRERS = (
    "-",
    "https://portal.example.com/",
    "https://admin.example.com/orders",
    "https://partner.example.com/search",
)
USER_AGENTS = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 "
    "Safari/537.36 Edg/128.0.0.0",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.6 Safari/605.1.15",
    "Mozilla/5.0 (iPhone; CPU iPhone OS 17_6 like Mac OS X) "
    "AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.6 Mobile/15E148 "
    "Safari/604.1",
    "Mozilla/5.0 (Linux; Android 14; SM-S921N) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Mobile "
    "Safari/537.36",
    "curl/8.10.1",
)
SCENARIO_NAMES = {
    "normal": "일반 요청",
    "account_attack": "계정 공격",
    "path_scan": "경로 스캔",
    "sql_injection": "SQL 인젝션 시도",
    "request_burst": "요청 폭주",
}
MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")


@dataclass(frozen=True)
class Request:
    """요청 하나. 같은 요청을 Nginx 로그와 Spring 로그에 한 줄씩 기록한다."""

    timestamp: datetime
    source_ip: str
    method: str
    url: str
    status: int
    response_bytes: int
    referrer: str
    user_agent: str
    scenario: str = "normal"
    category: str = "web"
    action: str = "http_request"
    user: str | None = None
    message: str = "Request completed"
    request_id: str = ""


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Nginx 접근 로그와 Spring Boot JSON 로그를 만듭니다.")
    parser.add_argument("--count", type=int, default=1_000, help="로그마다 만들 줄 수 (공격 포함, 기본 1000)")
    parser.add_argument("--attack-rate", type=float, default=0.25, help="공격 요청 비율 (기본 0.25, 공격은 100건 이상)")
    parser.add_argument("--error-rate", type=float, default=0.05, help="일반 요청 중 500 오류 비율 (기본 0.05)")
    parser.add_argument("--minutes", type=int, default=60, help="로그가 퍼져 있을 최근 시간 범위(분, 기본 60)")
    parser.add_argument("--end-time", type=str, help="마지막 로그 시각 (시간대 포함 ISO 8601). 생략하면 지금")
    parser.add_argument("--append", action="store_true", help="기존 로그 파일 뒤에 덧붙인다")
    parser.add_argument("--seed", type=int, default=42, help="난수 시드 (같으면 같은 내용)")
    parser.add_argument("--output-dir", type=Path, default=ROOT / "logs", help="출력 폴더 (기본: 저장소의 logs)")
    args = parser.parse_args()

    if args.count <= 0:
        parser.error("--count는 1 이상이어야 합니다.")
    if not 0.0 <= args.error_rate <= 1.0:
        parser.error("--error-rate는 0.0에서 1.0 사이여야 합니다.")
    if not 0.0 <= args.attack_rate <= 1.0:
        parser.error("--attack-rate는 0.0에서 1.0 사이여야 합니다.")
    if args.minutes <= 0:
        parser.error("--minutes는 1 이상이어야 합니다.")
    if round(args.count * args.attack_rate) < 100:
        parser.error("공격 요청이 100건 이상이어야 탐지 실습을 할 수 있습니다. --count나 --attack-rate를 늘리세요.")
    if args.end_time:
        try:
            args.end_time = datetime.fromisoformat(args.end_time)
        except ValueError:
            parser.error("--end-time은 2026-10-07T23:00:00+09:00 같은 ISO 8601 형식이어야 합니다.")
        if args.end_time.tzinfo is None:
            parser.error("--end-time에는 +09:00 같은 시간대가 필요합니다.")
    return args


def make_statuses(count: int, error_rate: float, rng: random.Random) -> list[int]:
    error_count = round(count * error_rate)
    statuses = [500] * error_count + [200] * (count - error_count)
    rng.shuffle(statuses)
    return statuses


def make_timestamps(count: int, minutes: int, rng: random.Random, end: datetime) -> list[datetime]:
    start = end - timedelta(minutes=minutes)
    return sorted(start + timedelta(seconds=rng.uniform(0, minutes * 60)) for _ in range(count))


def make_requests(args: argparse.Namespace) -> list[Request]:
    rng = random.Random(args.seed)
    end = args.end_time or datetime.now().astimezone().replace(microsecond=0)  # 지금 (내 컴퓨터 시간대)
    attack_count = round(args.count * args.attack_rate)
    normal_count = args.count - attack_count

    # 1) 일반 요청: 최근 --minutes 분 안에 고르게 퍼뜨린다
    requests = []
    for timestamp, status in zip(
        make_timestamps(normal_count, args.minutes, rng, end),
        make_statuses(normal_count, args.error_rate, rng),
    ):
        requests.append(Request(
            timestamp=timestamp, source_ip=rng.choice(CLIENT_IPS),
            method=rng.choices(METHODS, weights=(7, 3), k=1)[0],
            url=rng.choice(PATHS), status=status,
            response_bytes=rng.randint(500, 5_000) if status == 200 else rng.randint(100, 500),
            referrer=rng.choices(REFERRERS, weights=(35, 30, 20, 15), k=1)[0],
            user_agent=rng.choices(USER_AGENTS, weights=(35, 20, 15, 10, 15, 5), k=1)[0],
            user=rng.choice(("alice", "bob", "carol")),
            message="Request completed" if status == 200 else "Internal server error",
        ))

    # 2) 공격 요청: 네 무리로 나눠 최근 4분 안에, 무리마다 30초 안에 몰아 둔다.
    #    --minutes 1로 만들어도 탐지 규칙(최근 6분 조회)에 모두 걸리게 하려는 것이다.
    if attack_count:
        duration = min(args.minutes * 60, 240)
        attack_start = end - timedelta(seconds=duration)
        span = min(30, duration / 6)
        auth_count = attack_count // 4
        scan_count = attack_count // 5
        sql_count = attack_count * 15 // 100
        burst_count = attack_count - auth_count - scan_count - sql_count
        groups = (("account_attack", auth_count), ("path_scan", scan_count),
                  ("sql_injection", sql_count), ("request_burst", burst_count))
        for group_index, (scenario, size) in enumerate(groups):
            for index in range(size):
                timestamp = attack_start + timedelta(
                    seconds=group_index * duration / 5 + span * index / max(size - 1, 1)
                )
                request = Request(
                    timestamp=timestamp, source_ip=ATTACK_IPS[group_index],
                    method="GET", url="/api/products", status=200,
                    response_bytes=1200, referrer="-", user_agent="curl/8.10.1",
                    scenario=scenario,
                )
                if scenario == "account_attack":
                    # 로그인 실패를 반복하다 성공 → 관리자 화면 거부 → 고객 데이터 내려받기
                    if index < size - 3:
                        request = replace(request, method="POST", url="/api/auth/login",
                                          status=401, response_bytes=180,
                                          category="authentication", action="login_failed",
                                          user="admin", message="Invalid credentials")
                    elif index == size - 3:
                        request = replace(request, method="POST", url="/api/auth/login",
                                          category="authentication", action="login_success",
                                          user="admin", message="User logged in")
                    elif index == size - 2:
                        request = replace(request, url="/api/admin/settings", status=403,
                                          response_bytes=180, action="access_denied",
                                          user="admin", message="Insufficient permissions")
                    else:
                        request = replace(request, url="/api/customers/export", response_bytes=25_000_000,
                                          action="customer_export", user="admin",
                                          message="Customer export completed")
                elif scenario == "path_scan":
                    # 숨은 설정 파일·관리 경로를 차례로 찔러 본다 → 404
                    request = replace(request, url=SCAN_PATHS[index % len(SCAN_PATHS)],
                                      status=404, response_bytes=180, message="Resource not found")
                elif scenario == "sql_injection":
                    # 검색어에 SQL을 끼워 넣는다 → 입력 검증에서 403
                    request = replace(request, url=SQL_PATHS[index % len(SQL_PATHS)],
                                      status=403, response_bytes=180, user_agent="sqlmap/1.8.9",
                                      action="request_blocked", message="Request rejected by input validation")
                else:
                    # 상품 API에 요청을 쏟아붓는다 → 네 번에 한 번 429
                    request = replace(request, status=429 if index % 4 == 0 else 200,
                                      user_agent="python-requests/2.32.3",
                                      message="Rate limit exceeded" if index % 4 == 0 else "Request completed")
                requests.append(request)

    requests.sort(key=lambda request: request.timestamp)
    return [replace(request, request_id=f"{end.strftime('%Y%m%d%H%M%S')}-{rng.getrandbits(128):032x}")
            for request in requests]


def generate_nginx_log(output_file: Path, requests: list[Request], append: bool = False) -> int:
    """Nginx 기본 접근 로그 형식(combined)으로 쓴다. 500 오류 줄 수를 돌려준다."""
    with output_file.open("a" if append else "w", encoding="utf-8", newline="\n") as log_file:
        for request in requests:
            t = request.timestamp
            # 달 이름은 운영체제 언어와 관계없이 영어여야 Nginx 모듈이 읽는다
            nginx_time = f"{t.day:02d}/{MONTHS[t.month - 1]}/{t.strftime('%Y:%H:%M:%S %z')}"
            line = (
                f'{request.source_ip} - - [{nginx_time}] '
                f'"{request.method} {request.url} HTTP/1.1" {request.status} {request.response_bytes} '
                f'"{request.referrer}" "{request.user_agent}"'
            )
            log_file.write(line + "\n")
    return sum(request.status == 500 for request in requests)


def generate_spring_log(output_file: Path, requests: list[Request], append: bool = False) -> int:
    """한 줄에 JSON 하나(NDJSON)로 쓴다. 필드 이름은 ECS를 따른다. 500 오류 줄 수를 돌려준다."""
    with output_file.open("a" if append else "w", encoding="utf-8", newline="\n") as log_file:
        for request in requests:
            path, _, query = request.url.partition("?")
            event = {
                "@timestamp": request.timestamp.isoformat(timespec="milliseconds"),
                "ecs.version": "8.0.0",
                "event.kind": "event",
                "event.dataset": "spring.application",
                "event.category": [request.category],
                "event.type": ["start" if request.category == "authentication" else
                               "denied" if request.status in (401, 403, 429) else "access"],
                "event.action": request.action,
                "event.outcome": "success" if request.status < 400 else "failure",
                "service.name": "shop-api",
                "host.name": "lab-app-01",
                "source.ip": request.source_ip,
                "source.address": request.source_ip,
                "destination.ip": "10.20.1.10",
                "destination.port": 8080,
                "http.request.id": request.request_id,
                "http.request.method": request.method,
                "url.original": request.url,
                "url.path": path,
                "http.response.status_code": request.status,
                "http.response.body.bytes": request.response_bytes,
                "user_agent.original": request.user_agent,
                "log.level": "ERROR" if request.status >= 500 else "WARN" if request.status >= 400 else "INFO",
                "message": request.message,
                "tags": ["synthetic", "filebeat-lab"],
                "labels.lab_scenario": request.scenario,
            }
            if request.user:
                event["user.name"] = request.user
            if query:
                event["url.query"] = query
            log_file.write(json.dumps(event, ensure_ascii=False, separators=(",", ":")) + "\n")
    return sum(request.status == 500 for request in requests)


def show(path: Path) -> str:
    """지금 폴더 기준의 짧은 경로로 보여 준다."""
    try:
        return str(path.resolve().relative_to(Path.cwd()))
    except ValueError:
        return str(path)


def main() -> None:
    args = parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)
    nginx_file = args.output_dir / "nginx.log"
    spring_file = args.output_dir / "spring.log"

    requests = make_requests(args)
    nginx_errors = generate_nginx_log(nginx_file, requests, args.append)
    spring_errors = generate_spring_log(spring_file, requests, args.append)

    mode = "덧붙임" if args.append else "새로 만듦"
    print(f"Nginx : {show(nginx_file)} ({mode} {args.count}줄, 500 오류 {nginx_errors}건)")
    print(f"Spring: {show(spring_file)} ({mode} {args.count}줄, 500 오류 {spring_errors}건)")
    print(f"시간 범위: {requests[0].timestamp:%Y-%m-%d %H:%M:%S} ~ {requests[-1].timestamp:%H:%M:%S} ({requests[-1].timestamp:%z})")
    counts = Counter(request.scenario for request in requests)
    for scenario, name in SCENARIO_NAMES.items():
        print(f"  {name}({scenario}): {counts[scenario]}건")
    failed = sum(request.action == "login_failed" for request in requests)
    print(f"  └ 그중 로그인 실패 (198.51.100.23 / admin): {failed}건")


if __name__ == "__main__":
    main()
```

교재 저장소 폴더(`rag-search-textbook`)의 터미널에서 실행합니다.

```bat
uv run labs/07_filebeat/generate_sample_logs.py
```

```text
Nginx : logs/nginx.log (새로 만듦 1000줄, 500 오류 38건)
Spring: logs/spring.log (새로 만듦 1000줄, 500 오류 38건)
시간 범위: 2026-12-11 11:36:26 ~ 12:36:24 (+0900)
  일반 요청(normal): 750건
  계정 공격(account_attack): 62건
  경로 스캔(path_scan): 50건
  SQL 인젝션 시도(sql_injection): 37건
  요청 폭주(request_burst): 101건
  └ 그중 로그인 실패 (198.51.100.23 / admin): 59건
```

시간 범위는 실행한 시각을 끝으로 한 최근 60분입니다. 저장소 폴더에 `logs` 폴더가 생기고 두 파일이 만들어집니다. Windows에서는 출력의 경로가 `logs\nginx.log`처럼 `\`로 나옵니다. VS Code에서 두 파일을 열어 첫 줄을 비교해 보세요. 같은 요청이 형식만 달리해 기록되어 있습니다.

```text
10.20.0.11 - - [11/Dec/2026:11:36:26 +0900] "GET /api/customers HTTP/1.1" 200 1328 "https://portal.example.com/" "Mozilla/5.0 (Windows NT 10.0; …) … Edg/128.0.0.0"
```

```text
{"@timestamp":"2026-12-11T11:36:26.461+09:00","ecs.version":"8.0.0","event.kind":"event","event.dataset":"spring.application","event.category":["web"],…,"source.ip":"10.20.0.11",…,"url.original":"/api/customers",…,"http.response.status_code":200,…,"user.name":"carol"}
```

| 옵션 | 기본값 | 뜻 |
| --- | --- | --- |
| `--count` | `1000` | 로그마다 만들 줄 수 (공격 포함) |
| `--attack-rate` | `0.25` | 공격 요청 비율. 공격이 100건 이상이어야 합니다 |
| `--error-rate` | `0.05` | 일반 요청 중 500 오류 비율. 공격에서 나오는 401·403·404·429와는 따로 셉니다 |
| `--minutes` | `60` | 로그를 퍼뜨릴 최근 시간(분) |
| `--append` | 꺼짐 | 기존 파일을 지우지 않고 **뒤에 덧붙임** |
| `--output-dir` | 저장소의 `logs` | 출력 폴더 |

> [!NOTE]
> `logs/` 폴더는 실습할 때마다 새로 만드는 파일이라 Git에 기록하지 않습니다(저장소의 `.gitignore`에 들어 있습니다). 생성기가 제대로 동작하는지 확인하는 자동 시험도 있습니다. 「직접 해보기」 4번을 보세요.

## 2. Filebeat 내려받기

> 📘 개념 [C5. Filebeat — 파일을 읽어 보내는 수집기](concept.md#c5-filebeat--파일을-읽어-보내는-수집기)

Filebeat도 Elasticsearch와 **같은 버전(8.19.21)**을 씁니다. 1장에서 Elasticsearch를 푼 `C:\elk`(macOS는 `~/elk`)에 함께 풉니다. 이번에는 Windows도 터미널에서 내려받습니다(Windows 10 이후에는 `curl`이 들어 있습니다). 압축 파일은 약 50MB입니다.

```bat Windows
cd /d C:\elk
curl -LO https://artifacts.elastic.co/downloads/beats/filebeat/filebeat-8.19.21-windows-x86_64.zip
tar -xf filebeat-8.19.21-windows-x86_64.zip
cd filebeat-8.19.21-windows-x86_64
.\filebeat.exe version
```

```bash macOS
cd ~/elk
curl -LO https://artifacts.elastic.co/downloads/beats/filebeat/filebeat-8.19.21-darwin-aarch64.tar.gz
tar -xzf filebeat-8.19.21-darwin-aarch64.tar.gz
xattr -d -r com.apple.quarantine ~/elk/filebeat-8.19.21-darwin-aarch64
cd filebeat-8.19.21-darwin-aarch64
./filebeat version
```

```text
filebeat version 8.19.21 (arm64), libbeat 8.19.21 [8471e944… built 2026-08-26 15:33:57 +0000 UTC] (FIPS-distribution: false)
```

버전이 `8.19.21`이면 맞습니다. 괄호 안은 Windows와 Intel 맥에서 `amd64`로 나옵니다. macOS 명령의 넷째 줄(`xattr …`)은 1장 8절처럼 「인터넷에서 받은 파일」 표시를 지우는 명령으로, 아무것도 출력하지 않습니다. 터미널(`curl`)로 받은 파일에는 보통 이 표시가 붙지 않지만, 혹시 붙어 있을 때를 대비해 실행합니다.

- **Intel 맥**(1장 8절의 `uname -m`이 `x86_64`)은 macOS 명령 네 곳의 `aarch64`를 `x86_64`로 바꿉니다. 이후 명령의 폴더 이름도 `filebeat-8.19.21-darwin-x86_64`로 바꿔 읽습니다.
- Windows에서 브라우저로 받으려면 [Filebeat 8.19.21 내려받기](https://www.elastic.co/downloads/past-releases/filebeat-8-19-21) 페이지에서 같은 파일을 고릅니다. 1장처럼 압축을 `C:\elk`에 풀어야 이후 경로와 맞습니다. macOS는 1장처럼 터미널로 받습니다. Safari는 받은 압축 파일을 자동으로 풀어 버리기 때문입니다.

이번 장에서 Filebeat 명령은 모두 **Filebeat 폴더**(`C:\elk\filebeat-8.19.21-windows-x86_64`, macOS는 `~/elk/filebeat-8.19.21-darwin-aarch64`)에서 실행합니다. 다른 폴더에서 실행하면 Windows는 `'.\filebeat.exe'은(는) 내부 또는 외부 명령…이 아닙니다`, macOS는 `no such file or directory: ./filebeat`가 나옵니다. 로그 생성기 같은 `uv run` 명령은 **교재 저장소 폴더**에서 실행합니다. 터미널 두 개를 열어 하나는 Filebeat 폴더에, 하나는 교재 저장소 폴더에 두면 편합니다.

## 3. filebeat.yml 바꾸기

> 📘 개념 [C6. 입력 방식 두 가지 — filestream과 모듈](concept.md#c6-입력-방식-두-가지--filestream과-모듈) · [C7. 접속 설정과 키스토어](concept.md#c7-접속-설정과-키스토어)

Filebeat 폴더의 `filebeat.yml`은 Filebeat가 실행할 때 읽는 설정 파일입니다. 처음 들어 있는 파일은 설명용 주석이 대부분이라, 교재 저장소에 준비한 파일로 **통째로 바꿉니다.** 운영체제별로 경로만 다릅니다.

```yaml Windows file=labs/07_filebeat/windows/filebeat.yml
# 7장 Filebeat 설정 (Windows) — Filebeat 폴더의 filebeat.yml 을 이 내용으로 바꿉니다.
# 교재 저장소는 C:\workspace\rag-search-textbook, Elasticsearch는 C:\elk 에 있다고 봅니다.
# 다른 곳에 두었다면 경로 두 곳(paths, ssl.certificate_authorities)을 고칩니다.
# Windows 경로도 YAML에서는 \ 대신 / 로 적습니다.

# ① 직접 만든 앱 로그: 한 줄에 JSON 하나인 Spring 로그
filebeat.inputs:
  - type: filestream
    id: spring-log                # 입력의 이름. 어디까지 읽었는지 이 이름으로 기억합니다
    enabled: true
    paths:
      - "C:/workspace/rag-search-textbook/logs/spring.log"
    parsers:
      - ndjson:
          target: ""              # JSON 속성을 문서의 맨 위 필드로 둡니다
          overwrite_keys: true    # 로그의 @timestamp 등이 Filebeat 기본값보다 우선합니다
          add_error_key: true     # JSON을 못 읽은 줄에는 error.message 를 남깁니다
          expand_keys: true       # "log.level" 같은 점 이름을 log → level 구조로 펼칩니다

# ② 알려진 형식의 로그: modules.d 폴더의 모듈 설정(nginx.yml)을 불러옵니다
filebeat.config.modules:
  path: ${path.config}/modules.d/*.yml
  reload.enabled: false

# ③ 보낼 곳: Elasticsearch
output.elasticsearch:
  hosts: ["https://localhost:9200"]
  username: "elastic"
  password: "${ES_PWD}"           # 비밀번호는 키스토어에 넣어 두고 이름으로 부릅니다
  ssl.certificate_authorities:
    - "C:/elk/elasticsearch-8.19.21/config/certs/http_ca.crt"
  preset: latency                 # 새 로그를 바로바로 보냅니다 (실습용)

# ④ 예제 대시보드를 설치할 Kibana (setup 명령에서만 씁니다)
setup.kibana:
  host: "http://localhost:5601"
```

```yaml macOS file=labs/07_filebeat/macos/filebeat.yml
# 7장 Filebeat 설정 (macOS) — Filebeat 폴더의 filebeat.yml 을 이 내용으로 바꿉니다.
# 교재 저장소는 ~/workspace/rag-search-textbook, Elasticsearch는 ~/elk 에 있다고 봅니다.
# 다른 곳에 두었다면 경로 두 곳(paths, ssl.certificate_authorities)을 고칩니다.
# ${HOME} 은 Filebeat가 실행될 때 내 홈 폴더(/Users/내이름)로 바뀝니다.

# ① 직접 만든 앱 로그: 한 줄에 JSON 하나인 Spring 로그
filebeat.inputs:
  - type: filestream
    id: spring-log                # 입력의 이름. 어디까지 읽었는지 이 이름으로 기억합니다
    enabled: true
    paths:
      - "${HOME}/workspace/rag-search-textbook/logs/spring.log"
    parsers:
      - ndjson:
          target: ""              # JSON 속성을 문서의 맨 위 필드로 둡니다
          overwrite_keys: true    # 로그의 @timestamp 등이 Filebeat 기본값보다 우선합니다
          add_error_key: true     # JSON을 못 읽은 줄에는 error.message 를 남깁니다
          expand_keys: true       # "log.level" 같은 점 이름을 log → level 구조로 펼칩니다

# ② 알려진 형식의 로그: modules.d 폴더의 모듈 설정(nginx.yml)을 불러옵니다
filebeat.config.modules:
  path: ${path.config}/modules.d/*.yml
  reload.enabled: false

# ③ 보낼 곳: Elasticsearch
output.elasticsearch:
  hosts: ["https://localhost:9200"]
  username: "elastic"
  password: "${ES_PWD}"           # 비밀번호는 키스토어에 넣어 두고 이름으로 부릅니다
  ssl.certificate_authorities:
    - "${HOME}/elk/elasticsearch-8.19.21/config/certs/http_ca.crt"
  preset: latency                 # 새 로그를 바로바로 보냅니다 (실습용)

# ④ 예제 대시보드를 설치할 Kibana (setup 명령에서만 씁니다)
setup.kibana:
  host: "http://localhost:5601"
```

**교재 저장소 폴더**의 터미널에서 자기 운영체제의 파일을 Filebeat 폴더로 복사합니다. 원래 있던 `filebeat.yml`을 덮어씁니다.

```bat Windows
copy /Y labs\07_filebeat\windows\filebeat.yml C:\elk\filebeat-8.19.21-windows-x86_64\filebeat.yml
```

```bash macOS
cp labs/07_filebeat/macos/filebeat.yml ~/elk/filebeat-8.19.21-darwin-aarch64/filebeat.yml
```

> [!IMPORTANT]
> 교재 저장소를 1장과 다른 곳에 내려받았다면, 복사한 `filebeat.yml`의 `paths` 줄을 **자기 `logs/spring.log`의 실제 경로**로 고칩니다. VS Code 탐색기에서 `logs/spring.log`를 오른쪽 클릭 → **Copy Path**로 경로를 얻을 수 있습니다. Windows 경로는 `\`를 모두 `/`로 바꿔 적습니다. 큰따옴표 안에 `\`를 쓰면 YAML이 특수 문자로 읽어 `found unknown escape character`나 `did not find expected hexdecimal number` 오류가 납니다. 1장의 `%USERPROFILE%` 같은 명령 프롬프트 표기도 Filebeat가 바꿔 주지 않으므로 `C:/Users/…`처럼 실제 경로를 적습니다. YAML은 들여쓰기로 구조를 나타내므로, 고칠 때 줄 앞의 공백 수를 바꾸지 않습니다.

`filebeat.yml`은 네 부분입니다.

| 부분 | 하는 일 |
| --- | --- |
| ① `filebeat.inputs` | `spring.log`를 `filestream`으로 읽고, 한 줄을 JSON으로 해석 |
| ② `filebeat.config.modules` | `modules.d` 폴더에서 켜 둔 모듈 설정(5절의 `nginx.yml`)을 불러옴. `reload.enabled: false`는 실행 중에 모듈 파일이 바뀌었는지 계속 살피지 않는다는 뜻이라, 고친 뒤에는 Filebeat를 다시 켭니다 |
| ③ `output.elasticsearch` | 보낼 주소·계정·인증서. 비밀번호 자리의 `${ES_PWD}`는 4절에서 키스토어에 넣습니다 |
| ④ `setup.kibana` | 7절의 `setup` 명령이 대시보드를 설치할 Kibana 주소. 평소 수집에는 쓰지 않습니다 |

## 4. 비밀번호를 키스토어에 넣기

> 📘 개념 [C7. 접속 설정과 키스토어](concept.md#c7-접속-설정과-키스토어)

`filebeat.yml`에 비밀번호를 적지 않고, Filebeat의 키스토어에 `ES_PWD`라는 이름으로 넣습니다. **Filebeat 폴더**에서 실행합니다.

```bat Windows
.\filebeat.exe keystore create
.\filebeat.exe keystore add ES_PWD
```

```bash macOS
./filebeat keystore create
./filebeat keystore add ES_PWD
```

```text
Created filebeat keystore
Enter value for ES_PWD:
Successfully updated the keystore
```

`Enter value for ES_PWD:`가 나오면 1장 10절에서 정한 `elastic` 비밀번호를 입력하고 `Enter`를 누릅니다. 입력하는 동안 화면에 아무것도 보이지 않는 것이 정상입니다. 비밀번호를 명령 뒤에 붙여 적지 않고 이렇게 따로 입력하면 터미널의 명령 기록에도 남지 않습니다. 잘 들어갔는지는 이름만 보여 주는 `keystore list`로 확인합니다(값은 보여 주지 않습니다).

```bat Windows
.\filebeat.exe keystore list
```

```bash macOS
./filebeat keystore list
```

```text
ES_PWD
```

비밀번호를 잘못 넣었다면 `keystore add ES_PWD --force`로 다시 넣습니다.

## 5. Nginx 모듈 켜기

> 📘 개념 [C6. 입력 방식 두 가지 — filestream과 모듈](concept.md#c6-입력-방식-두-가지--filestream과-모듈)

Filebeat 폴더의 `modules.d`에는 모듈마다 설정 파일이 `nginx.yml.disabled`처럼 꺼진 이름으로 들어 있습니다. `modules enable`은 이 파일의 이름에서 `.disabled`를 떼어 켭니다. **Filebeat 폴더**에서 실행합니다.

```bat Windows
.\filebeat.exe modules enable nginx
.\filebeat.exe modules list
```

```bash macOS
./filebeat modules enable nginx
./filebeat modules list
```

```text
Enabled nginx
Enabled:
nginx

Disabled:
activemq
apache
…
```

`Enabled:` 아래에 `nginx`가 보이면 켜진 것입니다. 이미 켠 모듈을 다시 켜면 첫 줄이 `Module nginx is already enabled`로 나오며, 이것도 정상입니다. 이제 켜진 `modules.d/nginx.yml`을 교재의 파일로 바꿔, 읽을 로그 위치를 알려 줍니다. 이번 샘플은 접근 로그뿐이라 `access`만 켭니다.

```yaml Windows file=labs/07_filebeat/windows/nginx.yml
# 7장 Nginx 모듈 설정 (Windows) — Filebeat 폴더의 modules.d/nginx.yml 을 이 내용으로 바꿉니다.
# 접근 로그(access)만 켜고, 읽을 파일 위치를 알려 줍니다.
- module: nginx
  access:
    enabled: true
    var.paths:
      - "C:/workspace/rag-search-textbook/logs/nginx.log"
  error:
    enabled: false
  ingress_controller:
    enabled: false
```

```yaml macOS file=labs/07_filebeat/macos/nginx.yml
# 7장 Nginx 모듈 설정 (macOS) — Filebeat 폴더의 modules.d/nginx.yml 을 이 내용으로 바꿉니다.
# 접근 로그(access)만 켜고, 읽을 파일 위치를 알려 줍니다.
- module: nginx
  access:
    enabled: true
    var.paths:
      - "${HOME}/workspace/rag-search-textbook/logs/nginx.log"
  error:
    enabled: false
  ingress_controller:
    enabled: false
```

**교재 저장소 폴더**에서 복사합니다. 저장소를 다른 곳에 두었다면 3절처럼 `var.paths`를 고칩니다.

```bat Windows
copy /Y labs\07_filebeat\windows\nginx.yml C:\elk\filebeat-8.19.21-windows-x86_64\modules.d\nginx.yml
```

```bash macOS
cp labs/07_filebeat/macos/nginx.yml ~/elk/filebeat-8.19.21-darwin-aarch64/modules.d/nginx.yml
```

## 6. 설정과 연결 검사

> 📘 개념 [C7. 접속 설정과 키스토어](concept.md#c7-접속-설정과-키스토어)

수집을 시작하기 전에 두 가지를 검사합니다. **Filebeat 폴더**에서 실행합니다. `-e`는 Filebeat의 실행 기록을 화면(터미널)에 보여 달라는 옵션입니다.

```bat Windows
.\filebeat.exe test config -e
.\filebeat.exe test output -e
```

```bash macOS
./filebeat test config -e
./filebeat test output -e
```

두 명령 모두 앞에 `{"log.level":"info",…}`로 시작하는 긴 줄이 여러 개 나옵니다. Filebeat의 실행 기록이며 무시해도 됩니다. **마지막 부분**만 봅니다.

```text
Config OK
```

```text
elasticsearch: https://localhost:9200...
  parse url... OK
  connection...
    parse host... OK
    dns lookup... OK
    addresses: ::1, 127.0.0.1
    dial up... OK
  TLS...
    security: server's certificate chain verification is enabled
    handshake... OK
    TLS version: TLSv1.3
    dial up... OK
  talk to server... OK
  version: 8.19.21
```

`test config`는 설정 파일의 문법을, `test output`은 Elasticsearch에 실제로 접속해 인증서(`handshake`)와 로그인(`talk to server`)을 확인합니다. 모두 `OK`이면 다음으로 갑니다. 문법 검사는 로그 파일이 실제로 있는지까지는 보지 않으므로 8절에서 따로 확인합니다.

| 마지막 줄의 오류 | 확인할 것 |
| --- | --- |
| `missing field accessing 'output.elasticsearch.password'` | 4절의 키스토어에 `ES_PWD`가 없습니다. `keystore list`로 확인합니다 |
| `ERROR 401 Unauthorized` | 키스토어의 비밀번호가 틀렸습니다. `keystore add ES_PWD --force`로 다시 넣습니다 |
| `initial CA load failed … no such file or directory` | `ssl.certificate_authorities`의 `http_ca.crt` 경로가 틀렸습니다 |
| `initial CA load failed … file is not a certificate` | `http.p12`·`transport.p12`처럼 CA 인증서가 아닌 파일을 지정했습니다. `http_ca.crt`로 바꿉니다 |
| `x509: certificate signed by unknown authority` | 다른 Elasticsearch(예: 예전에 설치한 것)의 `http_ca.crt`를 지정했습니다 |
| `dial up... ERROR … connection refused` | Elasticsearch가 꺼져 있거나 주소(포트)가 틀렸습니다 |
| `yaml: line N: …` | `filebeat.yml`의 N번째 줄 근처 들여쓰기·따옴표를 확인합니다. `found unknown escape character`나 `did not find expected hexdecimal number`이면 Windows 경로를 `\`로 적은 것이므로 `/`로 바꿉니다(3절) |

## 7. 템플릿·파이프라인·대시보드 설치

> 📘 개념 [C8. setup이 준비하는 것 — 템플릿·파이프라인·대시보드](concept.md#c8-setup이-준비하는-것--템플릿파이프라인대시보드)

로그를 받을 자리를 마련합니다. Kibana가 켜져 있어야 합니다. 대시보드 수십 개를 올리므로 1~3분 걸립니다. **Filebeat 폴더**에서 실행합니다.

```bat Windows
.\filebeat.exe setup -e
```

```bash macOS
./filebeat setup -e
```

실행 기록 사이에 다음 줄들이 차례로 나오고, 입력 줄이 다시 나타나면 끝난 것입니다.

```text
Overwriting lifecycle policy is disabled. Set `setup.ilm.overwrite: true` to overwrite.
Index setup finished.
Loading dashboards (Kibana must be running and reachable)
Loaded dashboards
Loaded Ingest pipelines
```

첫 줄은 「같은 이름의 ILM 정책이 이미 있으면 덮어쓰지 않는다」는 설정 안내입니다. 처음 실행할 때도 나오지만, 정책이 없으면 새로 만들므로 신경 쓰지 않아도 됩니다. `setup`은 **수집을 시작하지 않습니다.** 처음 한 번만 실행하면 됩니다.

## 8. 수집 시작과 저장 확인

> 📘 개념 [C5. Filebeat — 파일을 읽어 보내는 수집기](concept.md#c5-filebeat--파일을-읽어-보내는-수집기) · [C10. Registry — 어디까지 읽었는지 기억하기](concept.md#c10-registry--어디까지-읽었는지-기억하기)

이제 Filebeat를 실행합니다. **Filebeat 폴더**에서 실행합니다.

```bat Windows
.\filebeat.exe -e
```

```bash macOS
./filebeat -e
```

실행 기록에서 다음 메시지를 찾아봅니다(한 줄이 길어 앞뒤를 줄였습니다).

```text
{"log.level":"info",…,"message":"Enabled modules/filesets: nginx (access)",…}
{"log.level":"info",…,"message":"Input 'filestream' starting",…,"id":"spring-log",…}
{"log.level":"info",…,"message":"Harvester started for paths: [ … /rag-search-textbook/logs/nginx.log]",…}
{"log.level":"info",…,"message":"Connection to backoff(elasticsearch(https://localhost:9200)) established",…}
```

| 메시지 | 뜻 |
| --- | --- |
| `Enabled modules/filesets: nginx (access)` | Nginx 모듈의 access가 켜짐 |
| `Input 'filestream' starting` … `"id":"spring-log"` | Spring 로그를 읽는 filestream 입력이 시작됨 |
| `Harvester started for paths: […nginx.log]` | Nginx 모듈이 파일을 찾아 읽기 시작함 |
| `Connection to backoff(elasticsearch(…)) established` | Elasticsearch에 접속해 보내는 중 |

그 뒤에는 30초마다 `Non-zero metrics in the last 30s` 같은 통계가 나옵니다. 새 줄이 계속 올라오지 않아도 정상입니다. `ERROR`나 `WARN`이 계속 반복되는지만 살펴봅니다.

> [!WARNING]
> Filebeat를 실행한 터미널을 닫으면 수집도 멈춥니다. 8~10장 실습 중에도 **이 터미널은 켜 둡니다.** 끌 때는 그 터미널에서 `Ctrl`+`C`를 누릅니다.

### 두 로그가 모두 들어왔는지 확인

Kibana **Dev Tools**(메뉴 `☰` → **Management → Dev Tools**)에서 로그 종류별 문서 수를 셉니다. 요청 위에 커서를 두고 `Ctrl`+`Enter`(macOS는 `Cmd`+`Enter`)로 하나씩 실행합니다.

```http Kibana
GET filebeat-*/_count
{
  "query": { "term": { "event.dataset": "spring.application" } }
}
```

```http Kibana
GET filebeat-*/_count
{
  "query": { "term": { "event.dataset": "nginx.access" } }
}
```

```text
{
  "count": 1000,
  "_shards": { "total": 1, "successful": 1, "skipped": 0, "failed": 0 }
}
```

두 요청 모두 `count`가 `1000`이면 두 로그가 모두 저장된 것입니다. 수집 직후에는 숫자가 덜 찼을 수 있으니 몇 초 뒤 다시 실행합니다. 한쪽만 `0`이면 그쪽의 경로(Spring은 `filebeat.yml`의 `paths`, Nginx는 `modules.d/nginx.yml`의 `var.paths`)를 확인합니다. 두 요청이 모두 `0`이면 아직 아무것도 저장되지 않은 것입니다. `filebeat-*`에 맞는 데이터가 하나도 없어도 오류 없이 `0`이 나오므로, Filebeat 터미널에 `ERROR`가 있는지, 앞 표의 `Harvester started`·`Connection … established`가 나왔는지부터 봅니다.

해석이 실패한 문서가 없는지도 확인합니다. `error.message`는 JSON이나 Nginx 형식을 읽지 못한 줄에 붙는 필드입니다.

```http Kibana
GET filebeat-*/_count
{
  "query": { "exists": { "field": "error.message" } }
}
```

`count`가 `0`이면 모든 줄이 제대로 해석된 것입니다.

### 데이터 스트림 확인

> 📘 개념 [C9. 데이터 스트림과 백킹 인덱스](concept.md#c9-데이터-스트림과-백킹-인덱스)

로그가 어디에 저장됐는지 봅니다.

```http Kibana
GET _data_stream/filebeat*
```

```text
{
  "data_streams": [
    {
      "name": "filebeat-8.19.21",
      "timestamp_field": { "name": "@timestamp" },
      "indices": [
        {
          "index_name": ".ds-filebeat-8.19.21-2026.12.11-000001",
          …
          "ilm_policy": "filebeat",
          …
        }
      ],
      "generation": 1,
      "status": "YELLOW",
      "template": "filebeat-8.19.21",
      "ilm_policy": "filebeat",
      …
    }
  ]
}
```

데이터 스트림 이름은 `filebeat-8.19.21`이고, 실제 문서는 `.ds-`로 시작하는 백킹 인덱스에 있습니다. 백킹 인덱스 이름의 날짜는 자기가 실행한 날로 나옵니다. `status`가 `YELLOW`인 것은 노드가 하나라 복제본을 둘 곳이 없어서이며 정상입니다.

전체 문서 수와, 가장 최근 문서 몇 건의 주요 필드만 골라 봅니다. `_source`에 보고 싶은 필드만 적으면 응답이 짧아집니다.

```http Kibana
GET filebeat-*/_count
```

```http Kibana
GET filebeat-*/_search
{
  "size": 3,
  "sort": [ { "@timestamp": "desc" } ],
  "_source": ["@timestamp", "event.dataset", "source.ip", "url.original", "http.response.status_code"]
}
```

```text
"hits": [
  { "_source": { "@timestamp": "2026-12-11T03:36:24.668Z",
                 "event": { "dataset": "spring.application" },
                 "source": { "ip": "10.20.0.12" },
                 "url": { "original": "/api/products" },
                 "http": { "response": { "status_code": 200 } } } },
  { "_source": { "@timestamp": "2026-12-11T03:36:24.000Z",
                 "event": { "dataset": "nginx.access" },
                 "source": { "ip": "10.20.0.12" },
                 "url": { "original": "/api/products" },
                 "http": { "response": { "status_code": 200 } } } },
  …
]
```

`_count`는 `2000`(두 로그 × 1000줄)입니다. 위 두 문서는 **같은 요청**을 Spring과 Nginx가 각각 기록한 것입니다. `@timestamp`가 `Z`(UTC, 세계 표준시)로 저장되어 한국 시각보다 9시간 이른 시각으로 보입니다. Kibana 화면에서는 브라우저의 시간대로 바꿔 보여 줍니다. Nginx 쪽은 초 단위까지만 기록하는 형식이라 `.000`으로 끝납니다.

## 9. Discover에서 로그 보기

> 📘 개념 [C11. Discover와 KQL](concept.md#c11-discover와-kql)

Kibana 왼쪽 위 메뉴(`☰`) → **Analytics → Discover**를 엽니다.

1. 왼쪽 위 **Data view**에서 `filebeat-*`를 고릅니다. `setup`이 만들어 둔 데이터 뷰입니다.
2. 오른쪽 위 시간 범위 왼쪽의 달력 아이콘을 누르고 **Commonly used** 목록에서 **Last 1 hour**를 고릅니다. 로그를 만든 지 한참 지났다면 **Last 24 hours**로 넓힙니다. (`Last 15 minutes` 글자 자체를 누르면 시작·끝 시각을 직접 고치는 창이 열리므로, 그때는 바깥 빈 곳을 눌러 닫고 달력 아이콘을 누릅니다.)
3. 왼쪽 필드 목록에서 `event.dataset`, `source.ip`, `url.original`, `http.response.status_code`에 마우스를 올리고 ⊕(**Add field as column**)를 눌러 표의 열로 추가합니다.
4. 검색창에 KQL을 적고 `Enter`를 누릅니다.

```text
event.dataset : "nginx.access" and http.response.status_code : 500
```

![Discover — 데이터 뷰·KQL·시간 범위와 고른 열](images/discover-kql.png)

다음 KQL도 하나씩 넣어 결과 건수(**Documents** 옆 숫자)가 어떻게 바뀌는지 봅니다.

| KQL | 찾는 것 |
| --- | --- |
| `event.dataset: "nginx.access"` | Nginx 로그만 |
| `http.response.status_code: 500` | 500 오류만 (두 로그 모두) |
| `event.dataset: "spring.application" and event.outcome: "failure"` | 앱이 실패로 기록한 요청 |
| `event.action: "login_failed"` | 로그인 실패 (59건) |
| `source.ip: 198.51.100.0/24 and event.dataset: "spring.application"` | IP 대역으로 찾기 (계정 공격 62 + 요청 폭주 101 = 163건) |
| `url.original: *actuator* and event.dataset: "nginx.access"` | 경로 스캔 중 `actuator`가 들어간 요청 (10건) |

Spring 로그는 `log.level`, `url.path`, `user.name`, `message` 같은 앱만 아는 필드로도 볼 수 있습니다. 표의 줄 왼쪽 ↗(**Toggle dialog with details**)을 누르면 문서 하나의 모든 필드를 볼 수 있습니다.

## 10. Nginx 예제 대시보드

> 📘 개념 [C8. setup이 준비하는 것 — 템플릿·파이프라인·대시보드](concept.md#c8-setup이-준비하는-것--템플릿파이프라인대시보드) · [C12. 대시보드와 Lens — 집계를 차트로](concept.md#c12-대시보드와-lens--집계를-차트로)

`setup`이 설치한 Nginx 대시보드를 엽니다. 메뉴(`☰`) → **Analytics → Dashboards**에서 `Nginx`를 검색하고 **[Filebeat Nginx] Overview ECS**를 엽니다. 시간 범위는 **Last 1 hour**(필요하면 더 넓게)로 맞춥니다.

![[Filebeat Nginx] Overview ECS의 아래쪽 차트](images/nginx-dashboard.png)

- **Response codes over time**: 1분마다의 요청 수를 응답 코드별 색으로 쌓았습니다. 끝부분에 빨간색(400대)이 몰린 막대가 공격 구간입니다.
- **Data Volume**: 보낸 바이트 합계입니다. 끝부분에 25MB 가까이 솟은 점이 「고객 데이터 내려받기」입니다.
- **Operating systems / Browsers breakdown**: Nginx 모듈이 User-Agent를 풀어 만든 필드로 그렸습니다.
- 위쪽 **Access Map**과 **Errors over time**은 비어 있습니다. 지도는 IP의 위치 정보로 그리는데 샘플 IP는 내부·문서용 주소라 위치가 없고, 오류 차트는 이번에 켜지 않은 error 로그(fileset)를 쓰기 때문입니다.
- **Top pages** 표의 숫자가 모두 `0`으로 보일 수 있습니다. 이 표(TSVB라는 시계열 차트 패널)는 기본으로 시간 범위 전체가 아니라 **마지막 구간의 값**만 보여 줍니다. 로그를 넣은 뒤 시간이 지나 마지막 구간에 요청이 없으면 `0`이 됩니다.

이 대시보드는 Nginx 모듈이 만든 필드를 씁니다. 그래서 Spring 로그는 여기에 나타나지 않습니다. Spring 로그는 다음 절에서 직접 차트를 만들어 봅니다.

## 11. 내 대시보드 만들기

> 📘 개념 [C12. 대시보드와 Lens — 집계를 차트로](concept.md#c12-대시보드와-lens--집계를-차트로)

Spring 로그로 차트 세 개를 만들어 「샘플 로그 모니터링」 대시보드에 담습니다. 메뉴(`☰`) → **Analytics → Dashboards** → **Create dashboard**를 누르고, 시간 범위를 **Last 1 hour**(필요하면 더 넓게)로 맞춥니다.

빈 대시보드의 **Create visualization**을 누르면 **Lens** 편집기가 열립니다. 왼쪽은 필드 목록, 가운데는 차트, 오른쪽은 차트 설정입니다. Lens는 마지막에 쓴 데이터 뷰로 열리므로, 왼쪽 위 **Data view**가 6장의 `Kibana Sample Data eCommerce`처럼 다른 이름이면 눌러서 목록에서 `filebeat-*`를 고릅니다. (**Add from library**는 이미 저장해 둔 차트를 가져오는 메뉴라 이번에는 쓰지 않습니다.)

### ① 응답 코드별 요청 건수 — Pie

1. 위쪽 검색창에 `event.dataset: "spring.application"`을 적고 `Enter`를 누릅니다.
2. 오른쪽 설정 창 맨 위의 차트 종류(처음에는 **Bar**)를 눌러 **Pie**로 바꿉니다.
3. 왼쪽 필드 목록의 검색 칸에 `status_code`를 적고, `http.response.status_code`를 오른쪽 **Slice by** 칸으로 끌어다 놓습니다.
4. **Metric** 칸이 비어 있으면 **Add or drag-and-drop a field**를 누르고 **Count**를 고른 뒤 **Close**를 누릅니다. **Count of records**(문서 수)가 들어갑니다.
5. **Slice by**에 들어간 `http.response.status_code`를 눌러 설정을 엽니다. **Functions**가 **Intervals**로 골라져 있으면 **Top values**로 바꾸고, **Number of values**를 `10`으로 바꿉니다. **Close**를 누릅니다.

![Slice by 설정 — Top values와 Number of values 10](images/lens-pie-top-values.png)

> [!TIP]
> 숫자 필드를 끌어다 놓으면 Lens가 구간 묶기(**Intervals**)를 먼저 고릅니다. 응답 코드는 크기가 아니라 종류를 나타내므로 **Top values**로 바꿉니다. 개수를 늘리지 않으면 기본 개수(3~5개) 밖의 코드가 **Other**로 뭉칩니다.

6. 오른쪽 위 **Save and return**을 눌러 대시보드로 돌아옵니다.
7. 차트에 마우스를 올리면 오른쪽 위에 작은 아이콘들이 나타납니다. 톱니바퀴(**Settings**)를 누르고, **Title**에 `응답 코드별 요청 건수`를 적은 뒤 **Apply**를 누릅니다.

![차트에 마우스를 올리면 나오는 Settings(톱니바퀴)](images/panel-settings-gear.png "70%")

200이 4분의 3 이상을 차지하고, 401·404·403·500·429가 나머지를 나눠 가진 원형 차트가 나오면 됩니다.

### ② 시간별 요청량 — Line

1. 대시보드 위쪽의 **Create visualization**을 다시 누릅니다.
2. 검색창에 `event.dataset: "spring.application"`을 적고 `Enter`를 누릅니다.
3. 차트 종류를 **Line**으로 바꿉니다.
4. `@timestamp`를 **Horizontal axis**에 끌어다 놓습니다. 날짜 필드라 **Date histogram**이 골라지고, 간격(**Minimum interval**)은 **Auto**입니다.
5. **Vertical axis**의 **Add or drag-and-drop a field** → **Count** → **Close**. **Breakdown**은 비워 둡니다.
6. **Save and return**을 누르고, ①의 7번처럼 제목을 `시간별 요청량`으로 바꿉니다.

1분마다의 요청 수가 선으로 나오고, 끝부분에 공격 구간이 높이 솟습니다.

### ③ 로그인 실패 IP별 건수 — Bar

1. **Create visualization**을 누릅니다.
2. 검색창에 로그인 실패만 고르는 KQL을 적고 `Enter`를 누릅니다.

```text
event.dataset: "spring.application" and event.category: "authentication" and event.outcome: "failure"
```

3. 차트 종류는 처음 그대로 **Bar**(세로 막대)입니다.
4. `source.ip`를 **Horizontal axis**에 끌어다 놓습니다. IP 필드라 **Top values**가 골라집니다. 눌러서 **Number of values**를 `10`으로 바꾸고 **Close**를 누릅니다.
5. **Vertical axis** → **Count** → **Close**. **Breakdown**은 비워 둡니다.

![로그인 실패 IP별 건수 — Bar, Top 10 values of source.ip, Count of records](images/lens-bar-login-failures.png)

6. **Save and return**을 누르고 제목을 `로그인 실패 IP별 건수`로 바꿉니다.

막대가 `198.51.100.23` 하나뿐이고 높이가 59입니다. 로그인 실패가 한 IP에서만 몰려 나왔다는 뜻입니다.

### 대시보드 저장

오른쪽 위 **Save**를 누르고 **Title**에 `샘플 로그 모니터링`을 적어 저장합니다. 저장한 뒤에도 편집 화면이 남아 있으므로, 오른쪽 위 **Switch to view mode**를 누르면 아래 그림처럼 됩니다. 차트 제목은 각 패널의 이름이고, 대시보드 제목은 세 패널을 담은 화면의 이름입니다.

![완성한 「샘플 로그 모니터링」 대시보드](images/my-dashboard.png)

세 차트 모두 `event.dataset: "spring.application"` 조건이 있습니다. Nginx와 Spring이 같은 요청을 한 번씩 기록하므로, 조건이 없으면 요청이 두 번씩 세어집니다.

## 12. 로그 더 넣기와 처음부터 다시 수집하기

> 📘 개념 [C10. Registry — 어디까지 읽었는지 기억하기](concept.md#c10-registry--어디까지-읽었는지-기억하기)

### 지금 시각의 로그 덧붙이기

Filebeat가 켜진 상태에서 **교재 저장소 폴더**에서 실행합니다. 최근 1분에 해당하는 로그 1000줄씩을 기존 파일 **뒤에** 붙입니다. 8~10장에서 지금 시각의 로그가 필요할 때마다 이 명령을 씁니다.

```bat
uv run labs/07_filebeat/generate_sample_logs.py --minutes 1 --append
```

```text
Nginx : logs/nginx.log (덧붙임 1000줄, 500 오류 38건)
Spring: logs/spring.log (덧붙임 1000줄, 500 오류 38건)
…
```

Filebeat는 registry에 적어 둔 위치 다음, 즉 **새로 붙은 줄만** 읽어 보냅니다. 몇 초 뒤 `GET filebeat-*/_count`가 `4000`으로 늘었는지, Discover의 시간 범위 끝에 새 막대가 생겼는지 확인합니다.

> [!WARNING]
> Filebeat가 읽고 있는 파일에는 `--append` 없이 생성기를 다시 실행하지 않습니다. 파일을 통째로 새로 쓰면 Filebeat가 이미 읽은 위치와 어긋나 일부 줄만 들어가거나 깨진 줄이 들어갈 수 있습니다.

### 처음부터 다시 수집하기 (필요할 때만)

같은 로그를 처음부터 다시 넣고 싶을 때는 **Elasticsearch의 데이터**와 **Filebeat의 읽은 위치**를 함께 지웁니다. 데이터만 지우면 Filebeat는 「이미 보냈다」고 기억해 다시 보내지 않습니다.

1. Filebeat 터미널에서 `Ctrl`+`C`로 Filebeat를 끕니다.
2. Kibana Dev Tools에서 데이터 스트림을 지웁니다. 그 안의 로그 문서도 모두 지워집니다.

```http Kibana
DELETE _data_stream/filebeat-8.19.21
```

```text
{
  "acknowledged": true
}
```

3. **Filebeat 폴더**에서 registry 폴더의 이름을 바꿉니다. 지우지 않고 이름만 바꿔 두면 필요할 때 되돌릴 수 있습니다. 이미 `registry-backup`이 있으면 다른 이름을 씁니다.

```bat Windows
ren data\registry registry-backup
```

```bash macOS
mv data/registry data/registry-backup
```

4. 원하면 교재 저장소 폴더에서 생성기를 `--append` 없이 실행해 로그를 새로 만듭니다(Filebeat가 꺼져 있을 때는 괜찮습니다).
5. Filebeat를 다시 켭니다(Windows `.\filebeat.exe -e`, macOS `./filebeat -e`). 새 registry와 데이터 스트림이 저절로 만들어집니다. 템플릿·대시보드는 남아 있으므로 `setup`은 다시 하지 않아도 됩니다.

> [!CAUTION]
> `DELETE _data_stream/…`은 되돌릴 수 없습니다. 실습용 데이터에만 씁니다.

## 직접 해보기

> 📘 개념 [C11. Discover와 KQL](concept.md#c11-discover와-kql) · [C12. 대시보드와 Lens — 집계를 차트로](concept.md#c12-대시보드와-lens--집계를-차트로)

1. Discover에서 경로 스캔 IP(`203.0.113.45`)의 Nginx 로그만 찾는 KQL을 쓰고, 몇 건이며 응답 코드가 무엇인지 확인해 보세요.
2. 「고객 데이터 내려받기」 요청을 Spring 로그에서 찾아, 누가(`user.name`) 얼마나(`http.response.body.bytes`) 받아 갔는지 확인해 보세요. 경로는 `/api/customers/export`입니다.
3. 「샘플 로그 모니터링」 대시보드에 네 번째 차트를 더해 보세요. Nginx 로그 중 404 응답만 골라, **IP별로 서로 다른 URL을 몇 개 찔렀는지**를 막대로 그립니다.
4. 로그 생성기의 자동 시험을 실행해 보세요. 교재 저장소 폴더에서 `uv run python -m unittest discover -s labs/07_filebeat -v`를 실행하면 [`test_generate_sample_logs.py`](../../labs/07_filebeat/test_generate_sample_logs.py)의 검사 7개가 돌아가고, 모두 통과하면 마지막 줄에 `OK`가 나옵니다.

<details>
<summary>1~3번 풀이</summary>

1. `source.ip: 203.0.113.45 and event.dataset: "nginx.access"` → 50건(12절에서 덧붙인 로그까지 시간 범위에 들어 있으면 두 배인 100건)이고, 모두 `http.response.status_code`가 `404`입니다. `url.original` 열을 보면 `/.env`, `/.git/config` 같은 숨은 경로 10가지를 돌아가며 찔렀습니다.
2. `url.path: "/api/customers/export" and event.dataset: "spring.application"` → 1건(덧붙인 로그까지 들어 있으면 2건). `user.name`은 `admin`, `http.response.body.bytes`는 `25000000`(약 25MB)입니다. 바로 앞에 같은 IP가 `admin`으로 로그인 실패를 59번 하다 성공했으므로, 계정을 뚫고 데이터를 가져간 흐름으로 읽을 수 있습니다.
3. **Create visualization** → KQL `event.dataset: "nginx.access" and http.response.status_code: 404` → **Bar** → `source.ip`를 **Horizontal axis**에(Top values) → **Vertical axis**의 함수로 **Unique Count**를 고르고 필드는 `url.original`. `203.0.113.45` 막대 하나가 높이 10으로 나옵니다. Lens의 Unique Count는 Elasticsearch의 `cardinality` 집계입니다. Dev Tools로는 다음과 같습니다.

```http Kibana
GET filebeat-*/_search
{
  "size": 0,
  "query": { "bool": { "filter": [
    { "term": { "event.dataset": "nginx.access" } },
    { "term": { "http.response.status_code": 404 } }
  ] } },
  "aggs": {
    "by_ip": {
      "terms": { "field": "source.ip" },
      "aggs": { "paths": { "cardinality": { "field": "url.original" } } }
    }
  }
}
```

```text
"buckets": [ { "key": "203.0.113.45", "doc_count": 50, "paths": { "value": 10 } } ]
```

이 요청에는 시간 조건이 없으므로 `doc_count`는 로그를 넣은 횟수만큼 50씩 늘어납니다(12절까지 마쳤다면 100). 서로 다른 경로 수 `paths`는 몇 번 넣어도 10입니다.

</details>

## 완료 확인

- [ ] `logs/nginx.log`와 `logs/spring.log`가 1000줄씩 만들어졌다.
- [ ] `filebeat version`이 `8.19.21`을 출력한다.
- [ ] `keystore list`에 `ES_PWD`가 보이고, `filebeat.yml`에는 비밀번호가 없다.
- [ ] `modules list`의 `Enabled:` 아래에 `nginx`가 있다.
- [ ] `test config`가 `Config OK`, `test output`이 `talk to server... OK`를 출력한다.
- [ ] `setup`이 `Loaded dashboards`, `Loaded Ingest pipelines`를 출력했다.
- [ ] Dev Tools에서 `spring.application`과 `nginx.access`가 각각 1000건 이상이다.
- [ ] Discover에서 `filebeat-*`와 KQL로 500 오류만 골라 봤다.
- [ ] 「샘플 로그 모니터링」 대시보드에 차트 세 개를 저장했다.
- [ ] `--append`로 로그를 덧붙이고 문서 수가 늘어나는 것을 확인했다.

## 정리

- 샘플 로그는 같은 요청을 Nginx 접근 로그(텍스트)와 Spring JSON 로그로 함께 남기고, 최근 4분 안에 공격 네 무리를 담고 있습니다.
- Filebeat는 `filebeat.yml`(Spring: `filestream` + `ndjson`)과 `modules.d/nginx.yml`(Nginx 모듈)로 두 파일을 읽어 Elasticsearch로 보냅니다. 비밀번호는 키스토어의 `ES_PWD`에 둡니다.
- `setup`은 템플릿·파이프라인·대시보드를 한 번 설치하고, `filebeat -e`가 실제 수집을 합니다. 로그는 데이터 스트림 `filebeat-8.19.21`에 쌓입니다.
- Discover는 시간 범위와 KQL로, Lens는 Top values·Date histogram·Count로 로그를 살펴봅니다.
- Filebeat가 읽는 파일에는 `--append`로만 덧붙이고, 다시 수집하려면 데이터 스트림과 registry를 함께 초기화합니다.
- Filebeat 터미널은 8~10장 실습 동안 계속 켜 둡니다.

## 문제가 생겼을 때

> 📘 개념 [C2. 프록시 — 요청을 대신 전달하는 서버](concept.md#c2-프록시--요청을-대신-전달하는-서버) · [C3. Nginx와 Kubernetes Ingress — 여러 앱 앞의 입구](concept.md#c3-nginx와-kubernetes-ingress--여러-앱-앞의-입구) · [C10. Registry — 어디까지 읽었는지 기억하기](concept.md#c10-registry--어디까지-읽었는지-기억하기)

| 증상 | 확인할 것 |
| --- | --- |
| `uv run`에서 `Failed to spawn: labs/…` | 교재 저장소 폴더 밖(예: Filebeat 폴더)에서 실행했습니다. 터미널 줄 앞의 경로가 `rag-search-textbook`으로 끝나는지 보고, 아니면 1장 6절처럼 그 폴더로 옮긴 뒤 다시 실행합니다. |
| `curl`이 `'curl'은(는) 내부 또는 외부 명령…이 아닙니다` | 오래된 Windows입니다. 브라우저로 [내려받기 페이지](https://www.elastic.co/downloads/past-releases/filebeat-8-19-21)에서 받아 `C:\elk`에 옮긴 뒤 `tar` 명령부터 실행합니다. |
| macOS에서 「'filebeat'을(를) 열지 않음」 같은 창 | **휴지통으로 이동**이 아니라 **완료**(또는 **취소**)를 누르고, 2절의 `xattr` 명령을 실행합니다. |
| `'.\filebeat.exe'은(는) 내부 또는 외부 명령…이 아닙니다`(Windows), `no such file or directory: ./filebeat`(macOS) | Filebeat 폴더가 아닌 곳에서 실행했습니다. 2절의 `cd` 명령으로 Filebeat 폴더로 옮긴 뒤 다시 실행합니다. |
| `can only be writable by the owner`나 `must be owned by` 오류 (macOS) | Filebeat 폴더에서 `chmod go-w filebeat.yml modules.d/nginx.yml`을 실행합니다. `modules.d/nginx.yml`의 오류는 `./filebeat -e`로 켤 때만 나옵니다. `must be owned by …`이면 `sudo` 없이 실행합니다. |
| `keystore create`가 `A keystore already exists, Overwrite?`를 물음 | 키스토어가 이미 있습니다. `N`을 입력하면 그대로 두고 끝나므로 `keystore list`로 `ES_PWD`가 있는지만 확인합니다. `y`를 입력하면 키스토어를 새로 만들므로 `keystore add ES_PWD`를 다시 합니다. |
| `test config`가 `yaml: line N` 오류 | 복사한 뒤 고친 줄의 들여쓰기(공백 수)와 따옴표 짝을 확인합니다. 탭 문자는 쓸 수 없습니다. Windows 경로를 `\`로 적었다면 `/`로 바꿉니다(3절). |
| `test output` 오류 | 6절 끝의 오류 표를 봅니다. |
| `setup`이 `Kibana must be running`에서 실패 | Kibana가 켜져 있고 `http://localhost:5601`이 열리는지 확인합니다. |
| `_count`가 두 요청 모두 `0` | 아직 아무것도 저장되지 않았습니다(데이터가 없어도 오류 없이 `0`이 나옵니다). Filebeat 터미널이 켜져 있는지, `ERROR`가 반복되는지, 8절 표의 실행 기록 메시지가 나왔는지 확인합니다. |
| `_count`에서 Spring 쪽만 `0` | `filebeat.yml`의 `paths`가 `logs/spring.log`의 실제 위치인지 확인하고, 고쳤다면 Filebeat를 껐다 켭니다. |
| `_count`에서 Nginx 쪽만 `0` | `modules list`에 `nginx`가 켜져 있는지, `modules.d/nginx.yml`의 `var.paths`가 맞는지 확인합니다. 실행 기록에 `Enabled modules/filesets: nginx (access)`가 있어야 합니다. |
| `_count`가 늘지 않음 | Filebeat 터미널이 켜져 있는지 봅니다. 데이터를 지운 뒤라면 12절처럼 registry도 함께 초기화해야 다시 보냅니다. |
| Discover에 아무것도 없음 | 데이터 뷰가 `filebeat-*`인지, 시간 범위가 로그를 만든 시각을 포함하는지(Last 24 hours로 넓혀 보기) 확인합니다. |
| 대시보드 차트가 비어 있음 | 시간 범위를 넓히고, 차트의 KQL 조건이 맞는지 확인합니다. Nginx 대시보드의 지도와 오류 차트는 원래 비어 있습니다(10절). |
| 파이 차트에 `Other` 조각이 생김 | **Slice by**를 **Top values**로 바꾸고 **Number of values**를 늘립니다. |
| 자동 시험이 `NO TESTS RAN`이나 `Start directory is not importable`로 끝남 | 앞의 것은 `-s labs/07_filebeat`를 빠뜨린 것이고, 뒤의 것은 교재 저장소 폴더 밖에서 실행한 것입니다. 교재 저장소 폴더에서 직접 해보기 4번 명령을 그대로 실행합니다. |
| 프록시·Ingress 개념이 헷갈림 | 개념 정리 C2·C3을 봅니다. 이번 실습은 그 앞단(Nginx)과 뒤쪽(Spring 앱)이 남겼을 로그를 흉내 낸 것입니다. |
