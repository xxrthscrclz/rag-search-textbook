# 8장 실습 · SIEM으로 보안 모니터링 구조 잡기

9장에서 탐지 규칙을, 10장에서 대응 앱을 만들기 전에 **지금 갖춘 구성이 SIEM의 어느 역할을 맡는지** 나눠 보고, 각 연결에서 데이터가 제대로 넘어가는지 Kibana에서 직접 확인합니다. 새로 설치할 프로그램은 없습니다. 대부분 **Dev Tools**에서 요청을 실행하고 결과를 읽습니다.

> [!IMPORTANT]
> 7장에서 켠 **Filebeat가 계속 실행 중**이어야 합니다. 꺼 두었다면 Filebeat 폴더(7장 2절)에서 `.\filebeat.exe -e`(macOS는 `./filebeat -e`)로 다시 켭니다. Elasticsearch·Kibana도 1장 8·9절처럼 켜져 있어야 합니다. 운영체제 표시가 없는 명령 상자(`uv run …`)는 Windows와 macOS에서 같습니다.

## 1. 이번 구성 한눈에 보기

> 📘 개념 [C4. 기록에서 조치까지 — 여덟 단계](concept.md#c4-기록에서-조치까지--여덟-단계) · [C5. SOAR와 플레이북 — 대응을 절차로 만들기](concept.md#c5-soar와-플레이북--대응을-절차로-만들기) · [C9. ELK와 LGTM — 같은 역할, 다른 구성요소](concept.md#c9-elk와-lgtm--같은-역할-다른-구성요소)

7~10장에서 쓰는 구성요소를 SIEM의 역할에 맞춰 놓으면 다음과 같습니다. 7장에서 1번부터 4번까지 이미 만들었습니다.

| 역할 | 이 교재의 구성 | 장 | 확인할 것 |
| --- | --- | --- | --- |
| 1 기록 | 로그 생성기가 만든 Nginx·Spring 샘플 | 7장 | 실제 앱이 아닌 만든 로그라는 점, 원본에 실제로 들어 있는 값 |
| 2 수집 | Filebeat | 7장 | 파일 위치, 읽은 위치, 보내기 결과 |
| 3 정규화 | Nginx 모듈의 ingest pipeline, ECS 이름으로 쓴 Spring JSON | 7장 | 원본 → 필드 대응, 변환 실패 |
| 공통 규격 | ECS | 8장 | IP·계정·분류·결과 필드의 뜻과 형식 |
| 4 저장 | Elasticsearch `filebeat-8.19.21` | 7장 | 매핑, 시간 범위, 집계 |
| 5 탐지 | Elastic Security의 Threshold 규칙 | 9장 | 같은 IP·계정의 실패 횟수와 조회 구간 |
| 조사 | Security의 Alerts 화면, Discover | 9장 | 경보 조건과 근거가 된 원본 이벤트 |
| 6 경보 | Webhook 커넥터 | 9장 | 경보 JSON이 실제로 도착하는지 |
| 7 대응 | 대응 앱 `soar_app.py` | 10장 | 경보를 받아 검사하고 인증 앱에 차단 요청 |
| 8 조치 | 인증 앱 `auth_app.py` | 10장 | `admin` 계정의 로그인·차단·복구 |

```mermaid
block-beta
    columns 7
    L["nginx.log<br/>spring.log"] space B["Filebeat"] space P["ingest pipeline<br/>(Nginx만)"] space I[("filebeat-8.19.21")]
    space:7
    G["인증 앱<br/>auth_app.py"] space F["대응 앱<br/>soar_app.py"] space W["Webhook 커넥터<br/>Alerts 화면"] space R["탐지 규칙<br/>(Elastic Security)"]
    L --> B
    B --> P
    P --> I
    I --> R
    R --> W
    W --> F
    F --> G
```

9장과 10장은 다음 순서로 이어집니다.

| 순서 | 장 | 할 일 |
| --- | --- | --- |
| 1 | 9장 | Kibana 암호화 키·Trial 라이선스 준비, 탐지 규칙 만들기, Alerts 확인 |
| 2 | 9장 | 경보를 받을 Webhook 수신 앱 실행, 커넥터 연결, 실제 경보 받기 |
| 3 | 10장 | 인증 앱·대응 앱 실행, 로그인·차단·복구 API 시험 |
| 4 | 10장 | 실제 경보로 계정이 막히고, 복구하면 다시 로그인되는지 확인 |

## 2. 최신 로그 넣기

> 📘 개념 [C11. 연결마다 주고받는 데이터와 실패 지점](concept.md#c11-연결마다-주고받는-데이터와-실패-지점)

이번 실습의 몇 단계는 「최근 몇 분」의 로그를 봅니다. 7장에서 만든 로그는 시간이 지났으므로 지금 시각의 로그를 덧붙입니다. 덧붙이기 전에 Dev Tools에서 지금 문서 수를 봐 둡니다. 7장을 그대로 마쳤다면 `4000`입니다.

```http Kibana
GET filebeat-*/_count
```

이제 **교재 저장소 폴더**에서 로그를 덧붙입니다.

```bat
uv run labs/07_filebeat/generate_sample_logs.py --minutes 1 --append
```

```text
Nginx : logs/nginx.log (덧붙임 1000줄, 500 오류 38건)
Spring: logs/spring.log (덧붙임 1000줄, 500 오류 38건)
시간 범위: 2026-12-11 12:56:43 ~ 12:57:42 (+0900)
  …
  └ 그중 로그인 실패 (198.51.100.23 / admin): 59건
```

10초쯤 뒤 같은 `_count` 요청을 다시 실행해 문서 수가 2000 늘었는지(7장을 그대로 마쳤다면 `6000`) 봅니다. 늘지 않으면 **기록 → 수집** 연결이 끊긴 것이므로 Filebeat 터미널부터 확인합니다.

## 3. 원본 한 줄과 저장된 문서 비교하기

> 📘 개념 [C2. 보안 로그에 담을 정보 — 누가·언제·어디서·무엇을](concept.md#c2-보안-로그에-담을-정보--누가언제어디서무엇을) · [C6. ECS — 공통 필드 규격](concept.md#c6-ecs--공통-필드-규격)

정규화가 원본을 어떻게 바꿨는지 Discover에서 문서 하나를 열어 봅니다.

1. 메뉴(`☰`) → **Analytics → Discover**, 데이터 뷰 `filebeat-*`, 시간 범위 **Last 1 hour**(7장 9절처럼 달력 아이콘 → **Commonly used**에서 고릅니다).
2. 다음 KQL로 계정 공격 IP의 Nginx 로그인 실패만 고릅니다.

```text
event.dataset: "nginx.access" and source.ip: 198.51.100.23 and http.response.status_code: 401
```

3. 첫 줄 왼쪽의 ↗(**Toggle dialog with details**)을 눌러 오른쪽에 **Document** 창을 엽니다.
4. 창의 **Search field names or values** 칸에 `event.`을 적어 `event`로 시작하는 필드만 봅니다.

![Discover의 Document 창 — 원본(event.original)과 정규화된 필드, 세 가지 시각 (그림의 시간 범위는 Last 2 hours)](images/discover-event-fields.png)

`event.original`에 Nginx가 남긴 한 줄이 그대로 남아 있고, 나머지 필드는 ingest pipeline이 그 줄에서 꺼내거나 덧붙인 것입니다. 원본과 필드를 나란히 놓으면 다음과 같습니다.

| 원본 한 줄의 부분 | ECS 필드 | 육하원칙 |
| --- | --- | --- |
| `198.51.100.23` | `source.ip` | 어디서 |
| `[11/Dec/2026:12:56:52 +0900]` | `@timestamp` | 언제 |
| `POST` | `http.request.method` | 어떻게 |
| `/api/auth/login` | `url.original` | 어디서(대상) |
| `401` | `http.response.status_code` | 무엇을(결과) |
| `curl/8.10.1` | `user_agent.original`, `user_agent.name` | 어떻게 |
| (원본에 없음 — 401에서 판단) | `event.outcome: failure` | 무엇을(결과) |
| (원본에 없음) | `user.name` | 누가 → **없음** |

Nginx 문서에는 **누가**(`user.name`)가 없습니다. 같은 요청을 기록한 Spring 문서에서 확인합니다. 검색창을 다음으로 바꾸고 첫 문서를 엽니다.

```text
event.dataset: "spring.application" and source.ip: 198.51.100.23 and event.action: "login_failed"
```

Spring 문서에는 `user.name: admin`, `event.category: authentication`, `message: Invalid credentials`(왜)가 있습니다. 앱이 처음부터 ECS 이름으로 기록해 그대로 필드가 되었습니다. 9장의 탐지 규칙이 Spring 로그를 쓰는 이유입니다.

## 4. 변환 규칙 들여다보고 시험하기

> 📘 개념 [C6. ECS — 공통 필드 규격](concept.md#c6-ecs--공통-필드-규격) · [C11. 연결마다 주고받는 데이터와 실패 지점](concept.md#c11-연결마다-주고받는-데이터와-실패-지점)

Nginx 줄을 필드로 바꾼 변환 규칙(ingest pipeline)을 열어 봅니다. 메뉴(`☰`) → **Management → Stack Management** → 왼쪽 **Ingest → Ingest Pipelines**에서 `nginx`를 검색하고 **filebeat-8.19.21-nginx-access-pipeline**을 누릅니다.

![Ingest Pipelines — Nginx 접근 로그 파이프라인의 처리 단계와 실패 처리](images/nginx-ingest-pipeline.png)

**Processors**는 위에서부터 차례로 실행되는 처리 단계입니다. 앞부분만 읽어도 흐름이 보입니다.

| 처리 단계 | 하는 일 |
| --- | --- |
| `set` → `event.ingested` | Elasticsearch에 도착한 시각을 적음 |
| `rename` `message` → `event.original` | 원본 한 줄을 `event.original`로 옮겨 보존 |
| `grok` | 정해진 패턴으로 원본을 칸별로 나눔 |
| (아래로 이어짐) | 시각 해석, IP 정리, User-Agent 풀기, `event.outcome` 판단 등 |
| **Failure processors** `set` → `error.message` | 중간에 실패하면 실패 이유를 `error.message`에 적고 문서는 저장 |

규칙을 고치지 않고도 **입력을 넣어 결과만 미리 볼 수 있습니다**(`_simulate`). 정상 줄 하나와 형식이 틀린 줄 하나를 함께 넣어 봅니다. 아무것도 저장하지 않으므로 안심하고 실행해도 됩니다.

```http Kibana
POST _ingest/pipeline/filebeat-8.19.21-nginx-access-pipeline/_simulate
{ "docs": [
  { "_source": { "@timestamp": "2026-12-11T03:40:00.000Z", "message":
    "198.51.100.23 - - [11/Dec/2026:12:32:25 +0900] \"POST /api/auth/login HTTP/1.1\" 401 180 \"-\" \"curl/8.10.1\""
  } },
  { "_source": { "@timestamp": "2026-12-11T03:40:00.000Z", "message":
    "198.51.100.23 POST /api/auth/login 401"
  } }
] }
```

`message` 값은 길어서 다음 줄에 적었습니다. JSON은 값 앞에서 줄을 바꿔도 되지만, 따옴표 안의 값은 한 줄로 이어져 있어야 합니다. 요청에 넣은 `@timestamp`는 Filebeat가 줄을 읽은 시각을 흉내 낸 값입니다. 결과(줄임)는 다음과 같습니다.

```text
"docs": [
  { "doc": { "_source": {
      "@timestamp": "2026-12-11T03:32:25.000Z",
      "source": { "address": "198.51.100.23", "ip": "198.51.100.23" },
      "http": { "request": { "method": "POST" }, "response": { "status_code": 401, "body": { "bytes": 180 } }, … },
      "url": { "path": "/api/auth/login", "original": "/api/auth/login" },
      "event": { "ingested": "…", "original": "198.51.100.23 - - [11/Dec/2026:12:32:25 +0900] …",
                 "created": "2026-12-11T03:40:00.000Z", "kind": "event",
                 "category": ["web"], "type": ["access"], "outcome": "failure" },
      "user_agent": { "name": "curl", "original": "curl/8.10.1", "version": "8.10.1", … }, …
  } } },
  { "doc": { "_source": {
      "@timestamp": "2026-12-11T03:40:00.000Z",
      "event": { "ingested": "…", "original": "198.51.100.23 POST /api/auth/login 401" },
      "error": { "message": "Provided Grok expressions do not match field value: [198.51.100.23 POST /api/auth/login 401]" }
  } } }
]
```

- **정상 줄**: 필드가 모두 생겼습니다. 넣어 준 `@timestamp`(읽은 시각)는 `event.created`로 옮겨지고, `@timestamp`는 줄에 적힌 **사건 시각**(12:32:25 KST = 03:32:25 UTC)으로 바뀌었습니다.
- **틀린 줄**: 필드는 하나도 없고 원본(`event.original`)과 실패 이유(`error.message`)만 남았습니다. 버려지지 않고 저장되므로 나중에 찾아 고칠 수 있습니다.

직접 변환 규칙을 만들 때도 이렇게 **정상 입력, 값이 빠진 입력, 형식이 틀린 입력**의 예상 결과를 먼저 정해 두고 시험합니다.

## 5. 저장 형식(매핑) 확인하기

> 📘 개념 [C6. ECS — 공통 필드 규격](concept.md#c6-ecs--공통-필드-규격) · [C7. 값의 의미를 맞추는 명세서](concept.md#c7-값의-의미를-맞추는-명세서)

탐지 규칙이 쓸 필드가 **어떤 형식으로 저장되었는지** 확인합니다. 형식이 틀리면 이름이 맞아도 검색·집계가 기대대로 되지 않습니다.

```http Kibana
GET filebeat-*/_mapping/field/@timestamp,source.ip,user.name,event.outcome,http.response.status_code
```

```text
{
  ".ds-filebeat-8.19.21-2026.12.11-000001": {
    "mappings": {
      "@timestamp": { "full_name": "@timestamp", "mapping": { "@timestamp": { "type": "date" } } },
      "source.ip": { "full_name": "source.ip", "mapping": { "ip": { "type": "ip" } } },
      "user.name": { "full_name": "user.name",
                     "mapping": { "name": { "type": "keyword", "ignore_above": 1024, "fields": { "text": { "type": "match_only_text" } } } } },
      "http.response.status_code": { …, "mapping": { "status_code": { "type": "long" } } },
      "event.outcome": { …, "mapping": { "outcome": { "type": "keyword", "ignore_above": 1024 } } }
    }
  }
}
```

| 필드 | 형식 | 그래서 할 수 있는 것 |
| --- | --- | --- |
| `@timestamp` | `date` | 「최근 6분」 같은 시간 범위 검색 |
| `source.ip` | `ip` | `198.51.100.0/24` 같은 IP 대역 검색, IP별 묶기 |
| `user.name` | `keyword` | 값 그대로 일치 검색, 계정별 묶기. `.text`로 단어 검색도 가능 |
| `event.outcome` | `keyword` | `failure`와 정확히 일치하는 문서만 고르기 |
| `http.response.status_code` | `long` | `>= 400` 같은 숫자 범위 검색 |

IP 대역 검색이 실제로 되는지 확인합니다. `term` 검색에 대역을 넣을 수 있는 것은 `ip` 형식이기 때문입니다.

```http Kibana
GET filebeat-*/_count
{
  "query": { "bool": { "filter": [
    { "term": { "source.ip": "198.51.100.0/24" } },
    { "term": { "event.dataset": "spring.application" } }
  ] } }
}
```

결과는 163(계정 공격 62 + 요청 폭주 101)에 지금까지 로그를 넣은 횟수를 곱한 값입니다. 7장(처음 생성과 12절 덧붙이기)과 이 장 2절을 그대로 따라 했다면 세 번이므로 `489`입니다. 위 표의 형식은 7장의 `setup`이 설치한 인덱스 템플릿이 정한 것입니다. 형식은 「이름과 형식」의 명세일 뿐이고, `event.outcome: failure`가 **로그인 실패를 뜻하는지 HTTP 실패를 뜻하는지**는 앱과 합의한 도메인 명세로 정합니다. 7장의 Spring 로그는 400 이상의 응답을 모두 `failure`로 적었으므로, 로그인 실패만 고르려면 `event.category: authentication`을 함께 걸어야 합니다.

## 6. 일부러 실패 만들어 보기

> 📘 개념 [C11. 연결마다 주고받는 데이터와 실패 지점](concept.md#c11-연결마다-주고받는-데이터와-실패-지점)

운영 중에 생길 실패 두 가지를 일부러 만들고, **어디에 흔적이 남는지** 확인합니다. [`labs/08_siem_overview/append_bad_lines.py`](../../labs/08_siem_overview/append_bad_lines.py)는 `logs/spring.log` 끝에 잘못된 줄 두 개를 덧붙입니다.

```python file=labs/08_siem_overview/append_bad_lines.py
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
```

**교재 저장소 폴더**에서 실행합니다.

```bat
uv run labs/08_siem_overview/append_bad_lines.py
```

```text
logs/spring.log 끝에 잘못된 줄 2개를 덧붙였습니다.
  ① JSON이 끊긴 줄       : pplication", "message": "JSON이 중간에 끊긴 줄"
  ② IP가 아닌 source.ip  :  "source.ip": "999.1.2.3", "message": "IP 형식이 아닌 source.ip"}
```

10초쯤 지나면 **Filebeat 터미널**에 두 메시지가 나옵니다(한 줄이 길어 줄였습니다).

```text
{"log.level":"error",…,"message":"Error decoding JSON: unexpected EOF",…,"id":"spring-log",…}
{"log.level":"warn",…,"message":"Failed to index 1 events in last 10s: events were dropped! Look at the event log to view the event and cause.",…}
```

두 실패는 결과가 다릅니다.

**① 해석 실패 — 저장은 됨.** Dev Tools에서 `error.message`가 있는 문서를 찾습니다.

```http Kibana
GET filebeat-*/_search
{
  "query": { "exists": { "field": "error.message" } },
  "_source": ["@timestamp", "message", "error"]
}
```

```text
"hits": [ { …, "_source": {
    "@timestamp": "…",
    "message": "{\"@timestamp\": \"…\", \"event.dataset\": \"spring.application\", \"message\": \"JSON이 중간에 끊긴 줄\"",
    "error": { "message": "Error decoding JSON: unexpected EOF", "type": "json" }
} } ]
```

깨진 줄이 `message`에 통째로 남았고, `add_error_key: true`(7장 C6) 덕분에 실패 이유가 `error.message`에 붙었습니다. 다만 `event.dataset` 같은 필드가 없으므로 `event.dataset: "spring.application"` 조건을 건 탐지 규칙에는 **보이지 않습니다.** `@timestamp`도 사건 시각이 아니라 읽은 시각입니다.

**② 저장(색인) 실패 — 버려짐.** 이 줄은 Elasticsearch에 없습니다. `source.ip`가 `ip` 형식인데 `999.1.2.3`은 IP가 아니라서 저장을 거부했기 때문입니다. 이유는 Filebeat 폴더의 `logs` 폴더(교재 저장소의 `logs`와는 다른 폴더)에 있는 **이벤트 로그** 파일에 남습니다. Filebeat가 돌고 있는 터미널은 쓸 수 없으므로, **새 터미널**을 열어 Filebeat 폴더로 이동한 뒤 아래 명령으로 봅니다(파일 이름 끝은 날짜입니다). Intel 맥은 폴더 이름의 `aarch64`를 `x86_64`로 바꿉니다(7장 2절).

```bat Windows
cd /d C:\elk\filebeat-8.19.21-windows-x86_64
type logs\filebeat-events-data-*.ndjson
```

```bash macOS
cd ~/elk/filebeat-8.19.21-darwin-aarch64
cat logs/filebeat-events-data-*.ndjson
```

```text
{…,"message":"Cannot index event '{…\"source\":{\"ip\":\"999.1.2.3\"},\"message\":\"IP 형식이 아닌 source.ip\",…}' (status=400): {\"type\":\"document_parsing_exception\",\"reason\":\"[1:…] failed to parse field [source.ip] of type [ip] in document with id '…'. Preview of field's value: '999.1.2.3'\",\"caused_by\":{\"type\":\"illegal_argument_exception\",\"reason\":\"'999.1.2.3' is not an IP string literal.\"}}, dropping event!",…}
```

`failed to parse field [source.ip] of type [ip]`가 원인입니다. Windows 명령 프롬프트에서는 이 출력의 한글이 깨져 보일 수 있습니다. 파일은 UTF-8로 저장되어 있는데 명령 프롬프트는 한국어용 문자 규칙(코드 페이지 949)으로 읽기 때문입니다. 원인 문구는 영어라 그대로 읽으면 됩니다. 버려진 줄은 **어떤 검색에도 나오지 않으므로**, Filebeat 경고를 놓치면 로그가 사라진 줄도 모릅니다. 실제 운영에서는 이런 경고를 따로 모아 감시합니다.

| 실패 | 저장되나 | 흔적이 남는 곳 |
| --- | --- | --- |
| ① JSON 해석 실패 | 저장됨 (필드 없이) | 문서의 `error.message`, Filebeat 터미널 `Error decoding JSON` |
| ② 형식이 맞지 않아 저장 거부 | **버려짐** | Filebeat 터미널 `Failed to index … events were dropped!`, 이벤트 로그 `Cannot index event … (status=400)` |

## 7. 사건 시각과 수집 시각 비교하기

> 📘 개념 [C12. 사건 시각과 수집 시각](concept.md#c12-사건-시각과-수집-시각)

3절 그림의 Document 창에는 시각이 세 개 있었습니다. 사건 시각(`@timestamp`) 12:56:52, Filebeat가 읽은 시각(`event.created`) 12:57:48, Elasticsearch 도착 시각(`event.ingested`) 12:57:49입니다. 최근 10분 동안 들어온 Nginx 문서 전체의 지연(도착 시각 − 사건 시각)을 계산해 봅니다.

```http Kibana
GET filebeat-*/_search
{
  "size": 0,
  "query": { "bool": { "filter": [
    { "term": { "event.dataset": "nginx.access" } },
    { "range": { "@timestamp": { "gte": "now-10m" } } }
  ] } },
  "runtime_mappings": {
    "delay_sec": {
      "type": "long",
      "script": """
        emit((doc['event.ingested'].value.toInstant().toEpochMilli()
            - doc['@timestamp'].value.toInstant().toEpochMilli()) / 1000)
      """
    }
  },
  "aggs": { "delay": { "stats": { "field": "delay_sec" } } }
}
```

`runtime_mappings`는 저장된 값으로 **검색할 때만** 새 필드를 계산합니다. 여기서는 두 시각의 차이를 초 단위로 계산해 `delay_sec`이라는 필드를 만들고, `stats` 집계로 최솟값·최댓값·평균을 구합니다. 긴 스크립트는 5장처럼 큰따옴표 세 개(`"""`)로 감싸 두 줄로 나눴습니다(Dev Tools에서만 통하는 표기). 2절에서 로그를 넣은 지 10분이 지났다면 2절의 명령을 다시 실행한 뒤 계산합니다. 숫자는 실행할 때마다 조금씩 다르고, 10분 안에 로그를 두 번 넣었다면 `count`가 2000입니다.

```text
"aggregations": {
  "delay": { "count": 1000, "min": 7, "max": 66, "avg": 37.605, "sum": 37605 }
}
```

- 로그 생성기는 지난 1분 동안의 로그를 **한꺼번에** 파일에 씁니다. 그래서 가장 오래된 줄은 쓰이는 순간 이미 약 60초 늦어 있고, 최댓값이 1분을 조금 넘습니다.
- 최솟값 7초는 파일에 쓰인 뒤 Filebeat가 알아채고 보내기까지 걸린 시간입니다. Filebeat는 몇 초~10초 간격으로 파일의 변화를 살핍니다.

9장 규칙은 1분마다 실행하면서 **사건 시각 기준 최근 6분**을 봅니다. 지연이 1분 남짓이므로 넉넉히 잡힙니다. 만약 「1분마다, 최근 1분」으로 설정했다면 이번 로그는 대부분 늦게 도착해 놓쳤을 것입니다.

같은 계산을 `spring.application`으로 바꿔 실행하면 `A document doesn't have a value for a field!`라는 오류(400)가 납니다. Spring 문서는 ingest pipeline을 거치지 않아 `event.ingested`가 없기 때문입니다. 다음 요청으로 확인하면 `count`가 `0`입니다.

```http Kibana
GET filebeat-*/_count
{
  "query": { "bool": { "filter": [
    { "term": { "event.dataset": "spring.application" } },
    { "exists": { "field": "event.ingested" } }
  ] } }
}
```

탐지 규칙이 실제로 쓰는 쪽의 지연을 잴 수 없다는 뜻이므로, 운영 환경이라면 모든 로그에 도착 시각을 남기도록 정규화 단계를 맞춥니다.

## 8. 탐지 조건 미리 계산하기

> 📘 개념 [C1. SIEM — 보안 로그를 모아 탐지하고 조사하는 체계](concept.md#c1-siem--보안-로그를-모아-탐지하고-조사하는-체계) · [C3. 감시 목적에서 필요한 기록 정하기](concept.md#c3-감시-목적에서-필요한-기록-정하기)

9장에서 만들 탐지 규칙의 설정입니다.

| 설정할 것 | 9장 규칙의 값 | 미리 확인할 것 |
| --- | --- | --- |
| 볼 데이터 | 인덱스 `filebeat-*` 중 `event.dataset: spring.application` | Spring 로그가 들어 있는가 (2절) |
| 조건 | `event.category: authentication`, `event.outcome: failure` | 인증 실패가 같은 값으로 저장되는가 (3·5절) |
| 묶어서 셀 필드 | `source.ip`, `user.name` | 두 필드가 빠짐없이 있고 묶을 수 있는 형식인가 (5절) |
| 조회 구간·실행 주기 | 1분마다, 최근 6분 | 사건 시각이 맞고 지연보다 넉넉한가 (7절) |
| 경보 기준 | 같은 IP·계정의 실패 10번 이상 | 아래 집계로 확인 |
| 외부 연결 | Webhook 커넥터 → 수신 앱 | 9장에서 확인 |

규칙이 할 계산을 Dev Tools에서 그대로 해 봅니다. **최근 6분** 동안 인증 실패를 (IP, 계정) 쌍으로 묶어 10건 이상인 쌍만 남깁니다. `multi_terms`는 여러 필드의 값 조합으로 묶는 집계입니다.

```http Kibana
GET filebeat-*/_search
{
  "size": 0,
  "query": { "bool": { "filter": [
    { "term": { "event.dataset": "spring.application" } },
    { "term": { "event.category": "authentication" } },
    { "term": { "event.outcome": "failure" } },
    { "range": { "@timestamp": { "gte": "now-6m" } } }
  ] } },
  "aggs": {
    "by_ip_user": {
      "multi_terms": {
        "terms": [ { "field": "source.ip" }, { "field": "user.name" } ],
        "min_doc_count": 10
      }
    }
  }
}
```

```text
"aggregations": {
  "by_ip_user": {
    "doc_count_error_upper_bound": 0,
    "sum_other_doc_count": 0,
    "buckets": [
      { "key": ["198.51.100.23", "admin"], "key_as_string": "198.51.100.23|admin", "doc_count": 59 }
    ]
  }
}
```

**(198.51.100.23, admin) 쌍이 59번** 실패했습니다. 9장 규칙이 지금 실행되면 이 쌍에 대해 경보 하나를 만들 것이라고 예상할 수 있습니다. `buckets`가 비어 있으면 로그를 넣은 지 6분이 지난 것이니 2절의 명령을 다시 실행합니다. 6분 안에 두 번 넣었다면 118처럼 두 배로 나옵니다.

탐지 규칙을 만들기 전에 이렇게 **예상 결과를 먼저 계산해 두면**, 규칙이 경보를 만들지 않을 때 「데이터 문제인지 규칙 설정 문제인지」를 바로 가를 수 있습니다. 경보가 나더라도 59번의 실패가 정말 공격인지는 같은 IP의 이후 행동(로그인 성공 뒤의 고객 데이터 내려받기, 7장 직접 해보기 2번)까지 보고 판단합니다.

## 9. 구성 점검표 만들기

> 📘 개념 [C11. 연결마다 주고받는 데이터와 실패 지점](concept.md#c11-연결마다-주고받는-데이터와-실패-지점)

지금까지 확인한 것을 연결별로 정리합니다. 9·10장에서 문제가 생기면 이 표의 위에서부터 차례로 확인합니다.

| 연결 | 확인한 방법 | 이 실습의 결과 |
| --- | --- | --- |
| 기록 → 수집 | 로그를 덧붙이고 `_count`가 느는지 (2절) | 2000 증가 |
| 수집 → 정규화 | Document 창에서 `event.original`과 필드 비교 (3절) | Nginx 원본 → ECS 필드 |
| 정규화 → 저장 | `_simulate`(4절), `error.message`(6절), 이벤트 로그(6절) | 해석 실패는 저장, 형식 오류는 버려짐 |
| 저장 → 탐지 | 매핑(5절), 지연(7절), 탐지 조건 집계(8절) | (198.51.100.23, admin) 59건 |
| 탐지 → 경보 | 규칙 실행 기록, Alerts 화면 | 9장 |
| 경보 → 대응 | 커넥터 실행 기록, 수신 앱 터미널 | 9·10장 |
| 대응 → 조치 | 대응 앱 응답, 인증 앱 로그인 결과 | 10장 |

저장 상태를 한눈에 보는 화면도 있습니다. 메뉴(`☰`) → **Management → Stack Management** → 왼쪽 **Data → Index Management** → **Data Streams** 탭에서 `filebeat-8.19.21`을 누릅니다.

![Index Management — 데이터 스트림의 상태(Health)와 마지막 문서 시각(Last updated)](images/data-stream-detail.png "85%")

**Health**의 `yellow`는 7장에서 본 `YELLOW`와 같은 뜻(노드 하나라 정상)이고, **Last updated**는 가장 최근 문서의 시각입니다. 로그를 넣었는데 이 시각이 멈춰 있으면 수집이나 저장이 끊긴 것입니다.

## 직접 해보기

> 📘 개념 [C3. 감시 목적에서 필요한 기록 정하기](concept.md#c3-감시-목적에서-필요한-기록-정하기) · [C8. ECS와 OpenTelemetry](concept.md#c8-ecs와-opentelemetry) · [C9. ELK와 LGTM — 같은 역할, 다른 구성요소](concept.md#c9-elk와-lgtm--같은-역할-다른-구성요소) · [C10. SIEM 플랫폼 비교](concept.md#c10-siem-플랫폼-비교)

1. **경로 스캔 탐지 조건 미리 계산하기.** 「최근 6분 동안 Nginx에서 404를 10번 이상 받은 IP」를 찾는 집계를 8절처럼 만들어 보세요. 몇 개의 IP가 나오고 각각 몇 건인가요?
2. **고객 데이터 감시에 필요한 기록 점검하기.** 개념 정리 C3 표의 「고객 데이터」 줄(내려받기 이벤트, 대상, 결과, 건수·크기)을 기준으로, Spring 로그의 `/api/customers/export` 문서에 무엇이 있고 무엇이 없는지 확인해 보세요.
3. **LGTM으로 바꾼다면.** 1절 표의 수집·저장·조사·탐지·경보 역할을 LGTM 스택에서는 무엇이 맡는지, 그리고 필드 이름의 기준으로 무엇을 쓸 수 있는지 적어 보세요. Microsoft Sentinel이라면 공통 필드 규격은 무엇인가요?

<details>
<summary>직접 해보기 풀이</summary>

1. 조건을 `event.dataset: nginx.access`, `http.response.status_code: 404`, 최근 6분으로 바꾸고 `terms`로 `source.ip`를 묶습니다. `terms`에도 `min_doc_count`를 쓸 수 있습니다.

```http Kibana
GET filebeat-*/_search
{
  "size": 0,
  "query": { "bool": { "filter": [
    { "term": { "event.dataset": "nginx.access" } },
    { "term": { "http.response.status_code": 404 } },
    { "range": { "@timestamp": { "gte": "now-6m" } } }
  ] } },
  "aggs": { "by_ip": { "terms": { "field": "source.ip", "min_doc_count": 10 } } }
}
```

```text
"buckets": [ { "key": "203.0.113.45", "doc_count": 50 } ]
```

경로 스캔 IP `203.0.113.45` 하나가 50건입니다(6분 안에 로그를 두 번 넣었다면 두 배인 100건). 일반 요청에는 404가 없으므로 다른 IP는 나오지 않습니다. 9장 「직접 해보기」에서 이 조건으로 규칙을 만들어 봅니다.

2. `url.path: "/api/customers/export" and event.dataset: "spring.application"`으로 찾으면 `event.action: customer_export`(내려받기 이벤트), `event.outcome: success`(결과), `http.response.body.bytes: 25000000`(크기), `user.name: admin`(누가)이 있습니다. **어떤 고객 데이터를 몇 건** 가져갔는지(대상·건수)는 없습니다. 앱만 아는 값이므로 앱이 기록하도록 개발팀과 정해야 합니다.
3. 수집은 Grafana Alloy, 로그 저장은 Loki, 조사(조회)는 Grafana(Explore·LogQL), 탐지·경보는 Grafana Alerting과 Webhook 연락처가 맡습니다. 필드 이름은 OpenTelemetry Semantic Conventions를 따를 수 있고, 계정·IP처럼 값이 많은 항목은 Loki 라벨 대신 본문이나 structured metadata에 둡니다. Sentinel의 공통 규격은 ASIM입니다.

</details>

## 완료 확인

- [ ] 1절 표에서 기록·수집·정규화·저장·탐지·경보·대응·조치를 맡는 구성요소를 말할 수 있다.
- [ ] Document 창에서 `event.original`과 정규화된 필드를 비교했다.
- [ ] `_simulate`로 정상 줄과 틀린 줄의 결과 차이를 확인했다.
- [ ] `source.ip`가 `ip`, `@timestamp`가 `date` 형식인 것을 확인했다.
- [ ] 일부러 만든 두 실패가 각각 어디에 흔적을 남기는지 확인했다.
- [ ] 사건 시각과 도착 시각의 차이(지연)를 계산했다.
- [ ] 최근 6분 집계에서 (198.51.100.23, admin) 59건을 확인했다.

## 정리

- 이 교재의 구성은 생성기(기록) → Filebeat(수집) → ingest pipeline·ECS JSON(정규화) → Elasticsearch(저장) → 탐지 규칙·Webhook(탐지·경보, 9장) → 대응 앱·인증 앱(대응·조치, 10장)입니다.
- Nginx 문서는 `event.original`에 원본을 보존하고 ECS 필드로 바뀌지만, 계정 같은 앱만 아는 값은 없습니다.
- 변환 규칙은 `_simulate`로 저장 없이 시험할 수 있고, 해석 실패는 `error.message`를 달고 저장됩니다. 형식이 맞지 않는 값은 저장이 거부되어 Filebeat 경고와 이벤트 로그에만 남습니다.
- 탐지 규칙의 조회 구간은 수집 지연보다 넉넉해야 하고, 규칙을 만들기 전에 같은 조건의 집계로 예상 경보를 계산해 둡니다.
- 문제가 생기면 9절 점검표의 위에서부터 차례로 확인합니다.

## 문제가 생겼을 때

| 증상 | 확인할 것 |
| --- | --- |
| `uv run`에서 `Failed to spawn: labs/…` | 교재 저장소 폴더 밖(예: 6절에서 옮겨 간 Filebeat 폴더)에서 실행했습니다. 터미널 줄 앞의 경로가 `rag-search-textbook`으로 끝나는지 보고, 아니면 1장 6절처럼 그 폴더로 옮긴 뒤 다시 실행합니다. |
| 2절에서 `_count`가 늘지 않음 | Filebeat 터미널이 켜져 있는지 보고, 7장 실습 「문제가 생겼을 때」를 확인합니다. |
| Discover에 결과가 없음 | 시간 범위가 로그를 넣은 시각을 포함하는지(Last 1 hour) 확인합니다. |
| `_simulate`가 `pipeline with id [...] does not exist` | 7장의 `setup`을 하지 않았거나 Filebeat 버전이 다릅니다. **Ingest Pipelines** 화면에서 실제 이름을 확인합니다. |
| `_simulate` 결과의 정상 줄에도 `error.message`가 있음 | 요청 본문에서 `\"`(따옴표 앞의 `\`)가 빠지지 않았는지 확인합니다. |
| 6절에서 Filebeat 터미널에 메시지가 없음 | 10초쯤 기다립니다. 그래도 없으면 `logs/spring.log` 끝에 두 줄이 붙었는지 VS Code로 확인합니다. |
| 이벤트 로그 파일이 없음 (macOS `no matches found`, Windows `…찾을 수 없습니다`) | `cd`로 Filebeat 폴더에 들어가 실행했는지 확인합니다. 교재 저장소의 `logs`가 아닙니다. 저장 실패가 한 번도 없었다면 파일이 아직 만들어지지 않았을 수 있습니다. |
| 7절 Nginx 계산에서 `count`가 0 | 최근 10분 안에 넣은 로그가 없습니다. 2절 명령을 다시 실행합니다. |
| 7절에서 `A document doesn't have a value for a field!` | `event.ingested`가 없는 문서(Spring 로그)가 섞였습니다. 조건이 `nginx.access`인지 확인합니다. |
| 8절 `buckets`가 비어 있음 | 로그를 넣은 지 6분이 지났습니다. 2절 명령을 다시 실행하고 바로 집계합니다. |
| 8절 숫자가 59가 아님 | 6분 안에 로그를 여러 번 넣었습니다. 59의 배수이면 정상입니다. |
