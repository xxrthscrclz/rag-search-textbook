# 10장 실습 · 대응 앱으로 경보를 받아 계정 차단하기

9장의 수신 앱 자리에 **대응 앱**을 두고, 그 뒤에 계정을 관리하는 **인증 앱**을 붙입니다. 먼저 손으로 경보를 보내 차단·복구를 시험하고, 마지막에 9장의 규칙이 만든 진짜 경보로 `admin` 계정이 막히는 것을 확인합니다.

> [!IMPORTANT]
> 9장의 규칙 `반복 로그인 실패 탐지`, 커넥터 `siem-local-webhook`, Trial 라이선스가 그대로 있어야 합니다. Elasticsearch·Kibana(1장 8·9절)와 7장에서 켠 **Filebeat**도 실행 중이어야 합니다. Filebeat를 꺼 두었다면 Filebeat 폴더(7장 2절)에서 `.\filebeat.exe -e`(macOS는 `./filebeat -e`)로 다시 켭니다. 9장의 수신 앱이 켜져 있다면 `Ctrl`+`C`로 끕니다. 대응 앱이 같은 8081 포트를 씁니다. 운영체제 표시가 없는 명령 상자(`uv run …`)는 Windows와 macOS에서 같습니다.

> [!NOTE]
> **Trial(30일, 한 번뿐)이 끝난 뒤 복습한다면** Webhook 액션이 실행되지 않으므로 6절(실제 SIEM 경보로 차단하기)만 할 수 없습니다. 1~5절, 7절, 8절은 Kibana 없이 두 앱만으로 되므로 그대로 따라 합니다. 6절은 9장 5절의 Dev Tools 요청으로 경보의 `source.ip`·`user.name`을 확인한 뒤, 4절처럼 대응 앱 `/docs`의 **POST /webhook/siem**에 그 값을 넣은 Body를 직접 보내 같은 흐름(경보 → 대응 → 조치)을 확인합니다.

## 1. 인증 앱 실행하기

> 📘 개념 [C1. 대응과 조치 — 판단하는 곳과 실행하는 곳](concept.md#c1-대응과-조치--판단하는-곳과-실행하는-곳)

인증 앱은 실습용 가짜 계정 `admin`(비밀번호 `1234`) 하나를 가지고, 로그인·차단·복구 API를 엽니다.

```python file=labs/10_response_app/auth_app.py
"""10장 실습: 로그인과 계정 차단·복구 API를 가진 작은 인증 앱 (조치 담당).

교재 저장소 폴더에서 실행:
    uv run labs/10_response_app/auth_app.py
주소:
    http://127.0.0.1:8082/docs   API 문서와 시험 화면
"""

from __future__ import annotations

import sys

import uvicorn
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

app = FastAPI(title="10장 인증 앱 — 로그인·차단·복구")

# 실습용 가짜 계정 하나. 실제 서비스라면 비밀번호를 그대로 두지 않고 해시로 저장한다.
# 상태는 메모리에만 있으므로 앱을 다시 켜면 차단이 풀린다.
USERS: dict[str, dict] = {"admin": {"password": "1234", "blocked": False}}


class LoginRequest(BaseModel):
    username: str
    password: str


class AccountRequest(BaseModel):
    username: str


@app.post("/login")
def login(payload: LoginRequest) -> dict:
    user = USERS.get(payload.username)
    if user is None or payload.password != user["password"]:
        raise HTTPException(401, "계정 또는 비밀번호가 틀렸습니다.")
    if user["blocked"]:
        raise HTTPException(403, "계정이 차단되었습니다.")
    return {"message": "로그인 성공", "username": payload.username}


def set_blocked(username: str, blocked: bool) -> dict:
    if username not in USERS:
        raise HTTPException(404, "없는 계정입니다.")
    USERS[username]["blocked"] = blocked
    return {"username": username, "blocked": blocked}


@app.post("/block")
def block(payload: AccountRequest) -> dict:
    return set_blocked(payload.username, True)


@app.post("/unblock")
def unblock(payload: AccountRequest) -> dict:
    return set_blocked(payload.username, False)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    uvicorn.run(app, host="127.0.0.1", port=8082)
```

**새 터미널**을 열어 교재 저장소 폴더에서 실행하고, 실습이 끝날 때까지 켜 둡니다.

```bat
uv run labs/10_response_app/auth_app.py
```

```text
INFO:     Uvicorn running on http://127.0.0.1:8082 (Press CTRL+C to quit)
```

## 2. 로그인 시험하기

> 📘 개념 [C1. 대응과 조치 — 판단하는 곳과 실행하는 곳](concept.md#c1-대응과-조치--판단하는-곳과-실행하는-곳)

브라우저에서 `http://127.0.0.1:8082/docs`를 엽니다. FastAPI가 코드에서 자동으로 만든 API 시험 화면(Swagger UI)입니다. **POST /login** 줄을 눌러 펼치면 오른쪽에 **Try it out** 버튼이 있습니다. 이 버튼을 눌러야 아래 **Request body**를 고칠 수 있습니다.

![인증 앱 /docs — POST /login을 펼친 화면과 Try it out 버튼](images/docs-try-it-out.png "80%")

**Request body** 칸의 예시(`"string"`)를 모두 지우고 다음 JSON을 넣은 뒤, 아래 파란 **Execute**를 누릅니다.

```json
{"username": "admin", "password": "1234"}
```

![Try it out을 누른 뒤 — Request body를 고치고 Execute](images/docs-execute.png "80%")

결과는 Execute 아래 **Server response**에 나옵니다. **Code**가 응답 코드, **Response body**가 응답 내용입니다. 그 아래의 **Responses**(200 Successful Response, 422 Validation Error)는 이 API가 돌려줄 수 있는 응답의 **설명서**일 뿐, 방금 보낸 요청의 결과가 아닙니다. 응답 코드는 언제나 **Server response**에서 읽습니다.

![Execute 결과 — Server response의 응답 코드와 Response body](images/docs-server-response.png "80%")

비밀번호를 `0000`으로 바꿔 한 번 더 **Execute**를 누릅니다.

| 보낸 비밀번호 | 응답 코드 | Response body |
| --- | --- | --- |
| `1234` | 200 | `{"message": "로그인 성공", "username": "admin"}` |
| `0000` | 401 | `{"detail": "계정 또는 비밀번호가 틀렸습니다."}` |

## 3. 대응 앱을 인증 앱에 연결해 실행하기

> 📘 개념 [C2. 자동 조치의 조건](concept.md#c2-자동-조치의-조건) · [C4. 앱 사이의 요청과 실패 알리기](concept.md#c4-앱-사이의-요청과-실패-알리기)

대응 앱은 9장 수신 앱과 같은 계약으로 경보를 받고, `high`·`critical` 경보이면서 `user_name`이 있으면 인증 앱의 `/block`을 부릅니다.

```python file=labs/10_response_app/soar_app.py
"""10장 실습: SIEM 경보를 받아 검사하고, 심각하면 인증 앱에 계정 차단을 요청하는 대응 앱.

9장 수신 앱(webhook_receiver.py)에 「대응」을 더한 것이다. 교재 저장소 폴더에서 실행:
    uv run labs/10_response_app/soar_app.py --login-url http://127.0.0.1:8082
"""

from __future__ import annotations

import argparse
import json
import logging
import sys
from typing import Literal

import httpx
import uvicorn
from fastapi import FastAPI, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field

app = FastAPI(title="10장 대응 앱 — SIEM 경보 → 계정 차단")
app.state.login_url = None  # --login-url 로 정한다. 없으면 받기만 하고 조치하지 않는다
logger = logging.getLogger("uvicorn.error")

BLOCK_SEVERITIES = {"high", "critical"}  # 이 심각도의 경보만 계정을 막는다


class SiemAlert(BaseModel):
    """9장과 같은 경보 JSON 약속(계약)."""

    model_config = ConfigDict(extra="allow", str_strip_whitespace=True)

    alert_id: str = Field(min_length=1, description="경보 ID — {{alert.id}}")
    rule_id: str = Field(min_length=1, description="규칙 ID — {{context.rule.id}}")
    rule_name: str = Field(min_length=1, description="규칙 이름 — {{context.rule.name}}")
    severity: Literal["low", "medium", "high", "critical"] = Field(description="심각도 — {{context.rule.severity}}")
    action_time: str = Field(min_length=1, description="규칙이 액션을 보내기로 정한 시각 — {{date}}")
    source_ip: str | None = Field(default=None, description="출발지 IP")
    user_name: str | None = Field(default=None, description="막을 계정 이름")


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/webhook/siem")
def receive_siem_alert(payload: SiemAlert, request: Request) -> dict:
    logger.info("SIEM 경보 수신:\n%s", json.dumps(payload.model_dump(), ensure_ascii=False, indent=2))
    result: dict = {"received": True, "alert_id": payload.alert_id}

    login_url = request.app.state.login_url
    if not login_url or payload.severity not in BLOCK_SEVERITIES:
        return result  # 조치할 곳이 없거나 심각하지 않으면 받기만 한다
    if not payload.user_name:
        result["action"] = "user_name이 없어 차단하지 않았습니다."
        return result

    try:
        # trust_env=False: 시스템 프록시 설정을 무시하고 같은 컴퓨터의 인증 앱으로 바로 보낸다
        response = httpx.post(
            f"{login_url.rstrip('/')}/block",
            json={"username": payload.user_name},
            timeout=3,
            trust_env=False,
        )
        response.raise_for_status()
        result["action"] = response.json()
    except (httpx.HTTPError, ValueError) as exc:
        logger.error("계정 차단 실패: %s", exc)
        raise HTTPException(503, "인증 앱의 차단 API 호출에 실패했습니다.") from exc

    logger.info("계정 차단 완료: %s", result["action"])
    return result


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="SIEM 경보를 받아 인증 앱에 계정 차단을 요청합니다.")
    parser.add_argument("--port", type=int, default=8081, help="받을 포트 (기본 8081)")
    parser.add_argument("--login-url", help="차단 API를 가진 인증 앱 주소 (예: http://127.0.0.1:8082)")
    args = parser.parse_args()
    app.state.login_url = args.login_url
    uvicorn.run(app, host="127.0.0.1", port=args.port)
```

**또 하나의 새 터미널**을 열어 교재 저장소 폴더에서 실행합니다. `--login-url`로 인증 앱 주소를 알려 줍니다.

```bat
uv run labs/10_response_app/soar_app.py --login-url http://127.0.0.1:8082
```

```text
INFO:     Uvicorn running on http://127.0.0.1:8081 (Press CTRL+C to quit)
```

Elasticsearch·Kibana 터미널을 빼면 이제 터미널이 셋(인증 앱, 대응 앱, 명령용)이고, Filebeat 터미널까지 넷입니다.

> [!NOTE]
> 두 앱은 `127.0.0.1`(내 컴퓨터)에서만 요청을 받아 다른 컴퓨터에서는 접속할 수 없습니다. 실습을 단순하게 하려고 경보·차단·복구 API에 인증을 두지 않았으므로, 코드의 `host="127.0.0.1"`을 바꿔 밖으로 열지 않습니다. 실제 서비스에서 더 필요한 것은 개념 정리 C4에 정리했습니다.

## 4. 손으로 경보를 보내 차단 확인하기

> 📘 개념 [C1. 대응과 조치 — 판단하는 곳과 실행하는 곳](concept.md#c1-대응과-조치--판단하는-곳과-실행하는-곳) · [C2. 자동 조치의 조건](concept.md#c2-자동-조치의-조건)

브라우저에서 대응 앱의 `http://127.0.0.1:8081/docs`를 엽니다. 2절처럼 **POST /webhook/siem**을 펼치고 **Try it out**을 누른 뒤, **Request body**를 다음 JSON으로 바꾸고 **Execute**를 누릅니다.

```json
{
  "alert_id": "login-test-001",
  "rule_id": "manual-test",
  "rule_name": "반복 로그인 실패 탐지",
  "severity": "high",
  "action_time": "manual-test",
  "user_name": "admin"
}
```

```text
{"received": true, "alert_id": "login-test-001", "action": {"username": "admin", "blocked": true}}
```

대응 앱 터미널에는 받은 경보와 `계정 차단 완료: {'username': 'admin', 'blocked': True}`가, 인증 앱 터미널에는 `"POST /block HTTP/1.1" 200 OK`가 찍힙니다. 2절의 로그인을 다시 하면 이번에는 **403** `{"detail": "계정이 차단되었습니다."}`입니다. 비밀번호가 맞아도 막힌 것입니다.

`"severity"`를 `"low"`로 바꿔 보내면 응답에 `action`이 없고 인증 앱은 불리지 않습니다. `user_name`을 빼고 `high`로 보내면 `"action": "user_name이 없어 차단하지 않았습니다."`가 옵니다.

## 5. 계정 복구하기

> 📘 개념 [C3. 복구 — 사람이 되돌리는 길](concept.md#c3-복구--사람이-되돌리는-길)

인증 앱 `/docs`의 **POST /unblock**에 `{"username": "admin"}`을 보냅니다. 응답은 `{"username": "admin", "blocked": false}`이고, 다시 로그인하면 200입니다. 인증 앱은 상태를 메모리에만 두므로 앱을 껐다 켜도 차단이 풀립니다.

## 6. 실제 SIEM 경보로 차단하기

> 📘 개념 [C1. 대응과 조치 — 판단하는 곳과 실행하는 곳](concept.md#c1-대응과-조치--판단하는-곳과-실행하는-곳) · [C4. 앱 사이의 요청과 실패 알리기](concept.md#c4-앱-사이의-요청과-실패-알리기)

Filebeat가 켜져 있는지 확인하고, 9장에서 규칙을 껐다면 규칙 화면의 **Enable** 스위치를 켭니다. 5절에서 복구해 로그인이 되는 상태에서 시작합니다.

```bat
uv run labs/07_filebeat/generate_sample_logs.py --minutes 1 --append
```

1~2분 뒤 대응 앱 터미널에 진짜 경보와 차단 결과가 찍힙니다.

```text
INFO:     SIEM 경보 수신:
{
  "alert_id": "bf3abdb29d63e0be76a47df4b588b247d14b2f42cedda4620484daaa505e5724",
  "rule_id": "8e61f17e-bfcd-44d9-a58f-21f8130b34f5",
  "rule_name": "반복 로그인 실패 탐지",
  "severity": "high",
  "action_time": "2026-12-11T15:31:49.064Z",
  "source_ip": "198.51.100.23",
  "user_name": "admin"
}
INFO:     계정 차단 완료: {'username': 'admin', 'blocked': True}
INFO:     127.0.0.1:55257 - "POST /webhook/siem HTTP/1.1" 200 OK
```

인증 앱 `/docs`에서 2절의 로그인을 다시 하면 403입니다. 5절처럼 `/unblock`으로 풀면 다시 200이 됩니다. 로그 한 줄에서 시작한 사건이 **기록 → 수집 → 정규화 → 저장 → 탐지 → 경보 → 대응 → 조치**의 여덟 단계를 모두 지났습니다.

| 확인 순서 | 결과 |
| --- | --- |
| 로그를 넣기 전 `/login` | 200 로그인 성공 |
| SIEM 경보 → 대응 앱 | 인증 앱 `/block` 호출 |
| 다시 `/login` | 403 계정 차단 |
| `/unblock` 뒤 `/login` | 200 로그인 성공 |

Alerts 화면에서 이 경보의 `kibana.alert.uuid`가 받은 `alert_id`와 같은지 확인하고, 조사를 마쳤다고 보고 경보를 닫아 봅니다. 경보 상세 창 위쪽 **Status**의 **Open**을 누르고 **Mark as closed**를 고르면 `Successfully closed 1 alert.` 알림이 나옵니다. Alerts 표는 기본으로 Status가 `open`인 경보만 보여 주므로, 닫은 경보는 표에서 사라집니다. 다시 보려면 표 위 **Status** 필터를 눌러 목록에서 `closed`를 누릅니다. 여러 값을 함께 고르는 필터라 `open`과 `closed`가 함께 보입니다.

## 7. 인증 앱이 꺼졌을 때

> 📘 개념 [C4. 앱 사이의 요청과 실패 알리기](concept.md#c4-앱-사이의-요청과-실패-알리기)

인증 앱 터미널에서 `Ctrl`+`C`로 앱을 끄고, 4절의 경보를 다시 보냅니다. 응답이 **503**입니다.

```text
{"detail": "인증 앱의 차단 API 호출에 실패했습니다."}
```

대응 앱 터미널에는 원인이 찍힙니다. Windows는 `[WinError 10061]`처럼 문구가 조금 다릅니다.

```text
ERROR:    계정 차단 실패: [Errno 61] Connection refused
INFO:     127.0.0.1:61539 - "POST /webhook/siem HTTP/1.1" 503 Service Unavailable
```

Kibana가 보낸 경보였다면 Connectors → Logs에 Failed가 남고(Kibana 터미널에는 `error calling webhook, retry later: [503] Service Unavailable`), Kibana가 약 30초 뒤와 그 뒤 5분 안에 한 번씩 더 보냅니다(9장 개념 정리 C9, 9장 11절). 그사이 인증 앱을 켜 두면 Kibana가 다시 보낸 경보로 계정이 막힙니다. 확인했으면 1절 명령으로 인증 앱을 다시 켭니다.

## 8. 자동 시험 실행하기

> 📘 개념 [C5. 자동 시험 — 서버 없이 계약과 동작 확인하기](concept.md#c5-자동-시험--서버-없이-계약과-동작-확인하기)

서버 없이 두 앱을 검사합니다. 교재 저장소 폴더에서 실행합니다.

```bat
uv run python -m unittest discover -s labs/10_response_app -v
```

```text
test_login_block_unblock_cycle (test_soar_app.AuthAppTest.test_login_block_unblock_cycle) ... ok
test_auth_app_down_returns_503 (test_soar_app.SoarAppTest.test_auth_app_down_returns_503) ... ok
test_connector_test_body_is_logged (test_soar_app.SoarAppTest.test_connector_test_body_is_logged) ... ok
test_health_and_required_fields (test_soar_app.SoarAppTest.test_health_and_required_fields) ... ok
test_high_alert_blocks_the_user_in_auth_app (test_soar_app.SoarAppTest.test_high_alert_blocks_the_user_in_auth_app) ... ok
test_invalid_body_is_rejected_before_handler (test_soar_app.SoarAppTest.test_invalid_body_is_rejected_before_handler) ... ok
test_low_alert_does_not_call_auth_app (test_soar_app.SoarAppTest.test_low_alert_does_not_call_auth_app) ... ok

----------------------------------------------------------------------
Ran 7 tests in 0.041s

OK
```

시험 코드는 `labs/10_response_app/test_soar_app.py`에 있습니다. VS Code에서 `labs/10_response_app/soar_app.py`의 `BLOCK_SEVERITIES = {"high", "critical"}` 줄에서 `"high", `를 지우고 저장한 뒤 다시 실행하면 차단 시험이 실패하는 것을 볼 수 있습니다. 확인했으면 원래대로 되돌리고 저장합니다.

## 직접 해보기

> 📘 개념 [C2. 자동 조치의 조건](concept.md#c2-자동-조치의-조건) · [C3. 복구 — 사람이 되돌리는 길](concept.md#c3-복구--사람이-되돌리는-길)

1. **critical만 막기.** 대응 앱이 `critical` 경보에서만 계정을 막도록 바꾸면 9장 규칙의 경보는 어떻게 처리되나요? 바꾼 뒤 자동 시험 결과는 어떻게 되나요?
2. **차단 IP 기록하기.** `/block` 응답에 경보의 `source_ip`도 남기려면 두 앱의 어디를 고쳐야 할까요?

<details>
<summary>직접 해보기 풀이</summary>

1. `BLOCK_SEVERITIES = {"critical"}`로 바꾸면 9장 규칙의 경보(`high`)는 받기만 하고 막지 않습니다. 규칙의 Default severity를 Critical로 바꾸면 다시 막습니다. 자동 시험에서는 `test_high_alert_blocks_the_user_in_auth_app`과 `test_auth_app_down_returns_503` 두 개가 통과하지 못하고, 마지막 줄에 `FAILED (failures=1, errors=1)`이 나옵니다. 둘 다 `high` 경보로 차단을 시도하는 시험이기 때문입니다. 앞의 시험은 응답에 `action`이 없어 `ERROR`, 뒤의 시험은 503 대신 200이 와서 `FAIL`로 표시됩니다. 정책이 바뀌었으니 시험도 정책에 맞게 고쳐야 합니다.
2. 인증 앱의 `AccountRequest`에 `source_ip: str | None = None`을 더하고 `/block` 응답에 넣습니다. 대응 앱은 `httpx.post`의 `json`에 `"source_ip": payload.source_ip`를 더합니다. 9장 Body가 이미 `source_ip`를 보내므로 Kibana는 고칠 것이 없습니다.

</details>

## 완료 확인

- [ ] 인증 앱에서 로그인 200·401을 확인했다.
- [ ] 손으로 보낸 `high` 경보로 `admin`이 막히고 로그인이 403이 됐다.
- [ ] `/unblock`으로 복구한 뒤 로그인이 200이 됐다.
- [ ] 실제 SIEM 경보로 `admin`이 막힌 것을 확인했다.
- [ ] 인증 앱을 끈 상태에서 대응 앱이 503으로 답하는 것을 확인했다.
- [ ] 자동 시험 7개가 모두 `ok`다.

## 정리

- 대응 앱은 경보를 계약대로 검사한 뒤, 심각도와 대상 계정 조건에 맞을 때만 인증 앱의 `/block`을 부릅니다.
- 계정을 실제로 막고 푸는 것은 인증 앱이며, 사람이 조사한 뒤 `/unblock`으로 되돌립니다.
- 조치가 실패하면 503으로 답해 Kibana까지 실패가 전해지게 합니다.
- 자동 시험으로 서버 없이 계약·차단·실패 처리를 몇 초 만에 확인합니다.
- 다 끝나면 대응 앱·인증 앱·Filebeat를 `Ctrl`+`C`로 끄고, 규칙 화면의 **Enable** 스위치를 꺼 둡니다.

## 문제가 생겼을 때

| 증상 | 확인할 것 |
| --- | --- |
| `uv run`에서 `Failed to spawn: labs/…` | 교재 저장소 폴더 밖에서 실행했습니다. 터미널 줄 앞의 경로가 `rag-search-textbook`으로 끝나는지 보고, 아니면 1장 6절처럼 그 폴더로 옮긴 뒤 다시 실행합니다. |
| 대응 앱이 `error while attempting to bind on address`로 안 켜짐 (macOS는 끝에 `address already in use`, Windows는 `10048`) | 9장 수신 앱이 8081을 쓰고 있습니다. 그 터미널에서 `Ctrl`+`C`로 끕니다. 꺼지지 않으면 그 터미널을 닫습니다. |
| 브라우저에서 `127.0.0.1:8082/docs`나 `127.0.0.1:8081/docs`가 열리지 않음 | 그 앱의 터미널이 켜져 있고 `Uvicorn running on …` 줄이 나왔는지 확인합니다. 주소의 포트(인증 앱 8082, 대응 앱 8081)도 확인합니다. |
| `/docs`에서 Request body를 고칠 수 없음 | 먼저 **Try it out**을 누릅니다(2절). |
| 경보를 보냈는데 응답에 `action`이 없음 | `severity`가 `high`·`critical`인지, 대응 앱을 `--login-url`과 함께 켰는지 확인합니다. |
| `"action": "user_name이 없어 차단하지 않았습니다."` | Body에 `user_name`이 없습니다. 9장 9절의 Body에 `user_name` 줄이 있는지 확인합니다. |
| 503 `인증 앱의 차단 API 호출에 실패했습니다.` | 인증 앱이 꺼져 있거나 `--login-url` 주소·포트가 틀렸습니다. |
| 실제 경보가 대응 앱에 오지 않음 | 9장 실습 「문제가 생겼을 때」와 9장 11절 표의 순서로 끊긴 곳을 찾습니다. 규칙이 켜져 있는지도 봅니다. |
| 막혔던 계정이 저절로 풀림 | 인증 앱을 다시 켰습니다. 상태를 메모리에만 두므로 정상입니다. |
| 자동 시험이 `NO TESTS RAN`이나 `Start directory is not importable`로 끝남 | 앞의 것은 `-s labs/10_response_app`를 빠뜨린 것이고, 뒤의 것은 교재 저장소 폴더 밖에서 실행한 것입니다. 교재 저장소 폴더에서 8절 명령을 그대로 실행합니다. |
