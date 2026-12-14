# 9장 실습 · 탐지 규칙으로 경보 만들고 Webhook으로 보내기

8장 8절에서 집계로 미리 계산한 「같은 IP·계정의 로그인 실패 10건 이상」을 **탐지 규칙**으로 저장해 Kibana가 1분마다 검사하게 합니다. 경보가 생기면 Kibana가 경보 정보를 JSON으로 만들어 우리가 실행한 **수신 앱**에 보내도록 연결합니다. 마지막에는 일부러 연결을 끊어 보고 어디에 흔적이 남는지 확인합니다.

```mermaid
block-beta
    columns 7
    L["logs/spring.log"] space F["Filebeat"] space E[("filebeat-*")] space R["탐지 규칙<br/>1분마다"]
    space:7
    space:2 W["수신 앱<br/>webhook_receiver.py"] space C["Webhook 커넥터<br/>+ 액션"] space A["경보<br/>Alerts 화면"]
    L --> F
    F --> E
    E --> R
    R --> A
    A --> C
    C --> W
```

> [!IMPORTANT]
> 7장에서 켠 **Filebeat가 실행 중**이어야 합니다. 꺼 두었다면 Filebeat 폴더(7장 2절)에서 `.\filebeat.exe -e`(macOS는 `./filebeat -e`)로 다시 켭니다. Elasticsearch·Kibana도 1장 8·9절처럼 켜져 있어야 합니다. 운영체제 표시가 없는 명령 상자(`uv run …`)는 Windows와 macOS에서 같습니다.

## 1. Kibana 암호화 키 설정하기

> 📘 개념 [C7. Kibana 암호화 키 — 저장된 비밀을 지키는 열쇠](concept.md#c7-kibana-암호화-키--저장된-비밀을-지키는-열쇠)

탐지 규칙과 커넥터를 쓰려면 Kibana 설정 파일 `kibana.yml`에 **고정된 암호화 키**가 있어야 합니다. 1장에서는 이 설정을 하지 않았으므로 지금 넣습니다.

### 키가 이미 있는지 확인

Elasticsearch·Kibana·Filebeat가 돌고 있지 않은 터미널(예: 교재 저장소 폴더의 터미널)에서 실행합니다.

```bat Windows
findstr encryptedSavedObjects C:\elk\kibana-8.19.21\config\kibana.yml
```

```bash macOS
grep encryptedSavedObjects ~/elk/kibana-8.19.21/config/kibana.yml
```

아무것도 나오지 않으면 키가 없는 것이므로 다음 소절로 갑니다. `xpack.encryptedSavedObjects.encryptionKey: …` 한 줄이 나오면 이미 설정된 것이니 그 값을 그대로 두고 「적용 확인」으로 건너뜁니다.

### 키 만들기

**새 터미널**을 열고 Kibana 폴더에서 키 생성 명령을 실행합니다. Kibana가 켜져 있어도 괜찮습니다.

```bat Windows
cd /d C:\elk\kibana-8.19.21\bin
.\kibana-encryption-keys.bat generate
```

```bash macOS
cd ~/elk/kibana-8.19.21
./bin/kibana-encryption-keys generate
```

맨 위의 `Kibana is currently running with legacy OpenSSL providers enabled!` 줄은 Kibana 도구를 실행할 때마다 나오는 안내라 무시합니다. 설명 몇 줄 뒤에 **Settings:** 아래로 세 줄이 나옵니다. 키는 숫자와 a부터 f까지의 영문자로 된 64자리 무작위 글자이며 실행할 때마다 다릅니다(아래는 가린 예입니다).

```text
Kibana is currently running with legacy OpenSSL providers enabled! For details …
## Kibana Encryption Key Generation Utility
…
Settings:
xpack.encryptedSavedObjects.encryptionKey: 0a1b2c…(64자)
xpack.reporting.encryptionKey: 3d4e5f…(64자)
xpack.security.encryptionKey: 6a7b8c…(64자)
```

이 명령은 키를 **보여 주기만** 합니다. VS Code로 `kibana.yml`을 열어 **맨 아래에 세 줄을 그대로 붙여 넣고** 저장합니다.

```bat Windows
code C:\elk\kibana-8.19.21\config\kibana.yml
```

```bash macOS
code ~/elk/kibana-8.19.21/config/kibana.yml
```

> [!WARNING]
> 키는 비밀번호와 같습니다. 교재 저장소·Git·채팅에 붙여 넣지 않고, 키가 보이는 터미널이나 `kibana.yml` 화면을 캡처해 올리지도 않습니다. 한번 정한 키는 바꾸지 않습니다. 바꾸면 그 키로 저장한 커넥터 비밀번호를 읽지 못합니다.

### Kibana 다시 켜기

설정 파일은 Kibana가 켜질 때 한 번 읽으므로, **Kibana를 실행 중인 터미널**에서 `Ctrl`+`C`로 끄고 1장처럼 다시 켭니다. Windows에서 `일괄 작업을 끝내시겠습니까 (Y/N)?`가 나오면 `Y`를 입력하고 `Enter`를 누릅니다.

```bat Windows
cd /d C:\elk\kibana-8.19.21\bin
.\kibana.bat
```

```bash macOS
cd ~/elk/kibana-8.19.21
./bin/kibana
```

1~3분 뒤 `http://localhost:5601`에 다시 로그인합니다. 세션 키가 바뀌었으므로 로그인 화면이 나오는 것이 정상입니다.

### 적용 확인

**Dev Tools**에서 다음 요청을 실행합니다. 주소 앞의 `kbn:`은 이 요청을 Elasticsearch가 아닌 **Kibana**에 보내라는 뜻입니다.

```http Kibana
GET kbn:/api/alerting/_health
```

```text
{
  "is_sufficiently_secure": true,
  "has_permanent_encryption_key": true,
  …
```

`has_permanent_encryption_key`가 `true`이면 고정 키가 적용된 것입니다.

## 2. Trial 라이선스 켜기

> 📘 개념 [C6. 라이선스 — Basic과 Trial](concept.md#c6-라이선스--basic과-trial)

Webhook 커넥터는 Basic 라이선스에서 쓸 수 없으므로 **30일 Trial**을 켭니다. 먼저 지금 라이선스와 Trial을 켤 수 있는지 봅니다.

```http Kibana
GET _license

GET _license/trial_status
```

첫 응답의 `"type"`이 `"basic"`, 둘째 응답이 `{"eligible_to_start_trial": true}`이면 켤 수 있습니다. 첫 응답의 `"type"`이 이미 `"trial"`이고 `"status"`가 `"active"`이면 Trial이 켜져 있는 것이므로 이 절을 건너뜁니다.

> [!IMPORTANT]
> Trial은 **같은 메이저 버전(8.x)에서 한 번만** 켤 수 있고, 켠 순간부터 30일이 흐릅니다. 10장까지 이어서 할 수 있는 날에 켭니다. `eligible_to_start_trial`이 `false`이고 `type`이 `basic`이거나 `status`가 `expired`이면 이미 Trial을 쓴 것이므로, 5절(경보 확인)까지 진행하고 12절의 「Trial이 끝난 뒤 복습할 때」를 따릅니다.

다음 두 방법 중 **하나만** 합니다.

- **화면에서**: **Stack Management → License Management**의 **Start a 30-day trial** 카드에서 **Start trial**을 누르고, 안내를 읽은 뒤 **Start my trial**을 누릅니다.
- **Dev Tools에서**: 다음 요청을 실행합니다. `acknowledge=true`는 안내를 읽고 동의한다는 뜻입니다.

```http Kibana
POST _license/start_trial?acknowledge=true
```

```text
{
  "acknowledged": true,
  "trial_was_started": true,
  "type": "trial"
}
```

다시 `GET _license`로 확인합니다. `type`이 `trial`, `status`가 `active`이고, `expiry_date`가 켠 날부터 30일 뒤입니다. Elasticsearch·Kibana를 다시 켤 필요는 없습니다.

```text
{
  "license": {
    "status": "active",
    "type": "trial",
    "issue_date": "2026-12-11T04:09:11.302Z",
    …
    "expiry_date": "2027-01-10T04:09:11.302Z",
    …
```

**License Management** 화면에도 만료 날짜가 한국 시간으로 나옵니다.

![Trial 라이선스가 켜진 License Management 화면](images/license-trial.png "75%")

> [!NOTE]
> Kibana가 바뀐 라이선스를 알아채는 데 30초에서 1분쯤 걸립니다. 7절에서 Webhook 커넥터가 라이선스 때문에 막혀 있으면 1분쯤 기다렸다가 화면을 새로 고칩니다.
>
> 이 장은 모든 권한을 가진 `elastic` 계정으로 진행합니다. 다른 계정으로 한다면 라이선스를 바꾸는 데 Elasticsearch의 클러스터 권한 `manage`가, 커넥터를 만들고 규칙에 액션을 붙이는 데 Kibana **Actions and Connectors** 기능의 `All` 권한이 필요합니다.

## 3. 탐지 조건 정하기

> 📘 개념 [C1. 탐지 규칙 — 정해진 주기로 도는 저장된 검색](concept.md#c1-탐지-규칙--정해진-주기로-도는-저장된-검색) · [C2. 규칙 유형 — 무엇을 기준으로 경보를 만드나](concept.md#c2-규칙-유형--무엇을-기준으로-경보를-만드나) · [C3. Threshold 규칙 — 묶어서 세고 기준을 넘으면 경보](concept.md#c3-threshold-규칙--묶어서-세고-기준을-넘으면-경보)

Kibana 왼쪽 메뉴에서 **Security → Rules**를 열고 **Detection rules (SIEM)** → **Create new rule**을 누릅니다. Security를 처음 열면 안내 화면이 나올 수 있습니다. 그때는 왼쪽 메뉴의 **Rules**를 누릅니다.

규칙 만들기는 네 단계(Define → About → Schedule → Actions)입니다. 첫 단계 **Define rule**을 위에서부터 채웁니다.

1. **Rule type**: 여러 카드 가운데 **Threshold** 카드의 **Select**를 누릅니다.
2. **Source**: **Index Patterns**가 골라져 있는지 확인합니다. 입력란에 기본 패턴이 여러 개 들어 있으므로 오른쪽 끝의 **Clear input**(×)으로 모두 지우고, `filebeat-*`를 입력한 뒤 `Enter`를 눌러 항목 하나로 만듭니다.
3. **Custom query**: 다음 KQL을 붙여 넣습니다. Spring 로그 가운데 로그인 실패만 고릅니다.

```text
event.dataset: "spring.application" and event.category: "authentication" and event.outcome: "failure"
```

4. **Group by**: `source.ip`를 입력하고 목록에서 **정확히 `source.ip`**를 누릅니다. `user.name`도 같은 방법으로 추가합니다.
5. **Threshold**: 기본값 `200`을 지우고 `10`을 넣습니다.

![Define rule 단계 — 인덱스 패턴, Group by 두 필드, Threshold 10](images/rule-define.png "77%")

> [!WARNING]
> Group by에 `user.name`을 입력하면 `client.user.name`, `destination.user.name`처럼 이름이 비슷한 필드가 여럿 나옵니다. `Enter`를 누르면 아무것도 들어가지 않아 칸을 벗어날 때 빨간 경고가 뜨거나, 마우스가 올라가 있던 다른 줄의 필드가 들어갑니다. 목록에서 **`user.name`만 있는 줄을 마우스로** 누릅니다.

| 화면 항목 | 확인할 값 |
| --- | --- |
| Index Patterns | `filebeat-*` 하나 |
| Custom query | 위 KQL 전체 |
| Group by | `source.ip`, `user.name` 두 항목 |
| Threshold | `10` |

> [!TIP]
> 화면 오른쪽의 **Rule preview** 창(닫혀 있으면 **Create new rule** 제목 옆이나 아래의 **Rule preview** 버튼으로 엽니다)에서 기간을 **Last 1 hour**로 둔 채 **Refresh**를 누르면, 저장하기 전에 이 조건으로 지난 1시간에 경보가 몇 개 생겼을지 미리 볼 수 있습니다. 8장에서 넣은 로그가 있으면 창 아래 표에 미리보기 경보가 한 줄씩 나옵니다. 위쪽 그래프 칸에 `No results found`가 보여도 아래 표를 봅니다. About 단계 전이라 심각도는 기본값 `low`로 보입니다.

**Continue**를 누릅니다.

## 4. 규칙 정보와 실행 주기 정하기

> 📘 개념 [C4. 실행 주기와 추가 조회 시간](concept.md#c4-실행-주기와-추가-조회-시간) · [C5. 경보 — 규칙이 만드는 문서](concept.md#c5-경보--규칙이-만드는-문서)

### About rule

| 화면 항목 | 넣을 값 |
| --- | --- |
| Name | `반복 로그인 실패 탐지` |
| Description | `같은 IP와 계정이 6분 안에 로그인을 10번 이상 실패하면 경보를 만든다` |
| Default severity | **High** |

![About rule 단계 — 이름, 설명, 심각도 High](images/rule-about.png "80%")

심각도를 **High**로 고르면 아래 **Default risk score**가 73으로 바뀝니다. 10장의 대응 앱은 심각도가 `high` 이상인 경보에만 계정을 막으므로 꼭 High로 둡니다. 나머지는 그대로 두고 **Continue**를 누릅니다.

### Schedule rule

| 화면 항목 | 숫자 | 단위 |
| --- | --- | --- |
| Runs every | `1` | Minutes |
| Additional look-back time | `5` | Minutes |

![Schedule rule 단계 — 1분마다 실행, 추가로 5분 더 조회](images/rule-schedule.png "70%")

기본값은 5분마다 실행, 추가 1분입니다. 1분마다 실행하고 6분을 되돌아보도록 바꿉니다. **Continue**를 누릅니다.

### Rule actions

액션은 커넥터를 만든 뒤 9절에서 붙이므로 **비워 둡니다.** 맨 아래의 **Create & enable rule**을 누릅니다. 규칙 화면으로 넘어가면 이름 오른쪽의 **Enable** 스위치가 켜져 있습니다.

## 5. 경보 확인하기

> 📘 개념 [C3. Threshold 규칙 — 묶어서 세고 기준을 넘으면 경보](concept.md#c3-threshold-규칙--묶어서-세고-기준을-넘으면-경보) · [C5. 경보 — 규칙이 만드는 문서](concept.md#c5-경보--규칙이-만드는-문서)

규칙은 최근 6분만 보므로, 규칙을 만드는 동안 시간이 지났다면 경보 조건에 맞는 로그가 없습니다. **교재 저장소 폴더**의 터미널에서 지금 시각의 로그를 덧붙입니다.

```bat
uv run labs/07_filebeat/generate_sample_logs.py --minutes 1 --append
```

```text
  …
  └ 그중 로그인 실패 (198.51.100.23 / admin): 59건
```

1~2분 기다린 뒤 **Security → Alerts**를 엽니다. 오른쪽 위 기간(처음에는 `Today`) 왼쪽의 달력 아이콘을 누르고 **Commonly used**에서 **Last 15 minutes**를 고르면, 아래 표에 `반복 로그인 실패 탐지` 경보가 한 줄 생깁니다. 줄 왼쪽 **Actions** 칸의 첫 아이콘(↗, View details)을 누르면 오른쪽에 상세 창이 열립니다. **Table** 탭의 검색란에 `kibana.alert.threshold_result`를 넣어 봅니다.

![Alerts 화면의 경보 상세 — 묶음 값과 센 수](images/alert-details.png)

| 필드 | 값 | 뜻 |
| --- | --- | --- |
| `kibana.alert.threshold_result.count` | `59` | 묶음 안 로그인 실패 수 |
| `kibana.alert.threshold_result.terms.field` | `source.ip`, `user.name` | Group by 필드 |
| `kibana.alert.threshold_result.terms.value` | `198.51.100.23`, `admin` | 이 경보를 만든 묶음 |

8장 8절에서 집계로 미리 계산한 숫자와 같습니다. 경보도 문서이므로 Dev Tools에서 직접 볼 수 있습니다.

```http Kibana
GET .alerts-security.alerts-default/_search
{
  "size": 1,
  "sort": [ { "@timestamp": "desc" } ],
  "_source": [ "kibana.alert.rule.name", "kibana.alert.severity", "kibana.alert.uuid",
               "source.ip", "user.name", "kibana.alert.threshold_result.count" ]
}
```

```text
"_source": {
  "kibana.alert.rule.name": "반복 로그인 실패 탐지",
  "source.ip": "198.51.100.23",
  "user.name": "admin",
  "kibana.alert.severity": "high",
  "kibana.alert.uuid": "154d5e220c181af907f7c5d56427365f70d2f575370ab0cd36515c1084485f82",
  "kibana.alert.threshold_result": { "count": 59 }
}
```

`kibana.alert.uuid`가 경보 ID입니다. 10절에서는 그때 새로 생긴 경보의 이 값을 수신 앱이 받은 ID와 비교합니다.

> [!TIP]
> 규칙은 1분마다 실행되지만 경보는 하나뿐입니다. 이미 경보를 만든 59건은 다시 세지 않기 때문입니다. 로그를 한 번 더 덧붙이면 새로 들어온 59건으로 경보가 하나 더 생깁니다.

경보가 보이지 않으면 **Security → Rules**에서 규칙 이름을 눌러 규칙 화면을 엽니다. 이름 아래 **Last response**가 `succeeded`인지, **Execution results** 탭에 오류가 없는지 봅니다.

## 6. Webhook 수신 앱 실행하기

> 📘 개념 [C9. Webhook — HTTP 요청으로 알려 주기](concept.md#c9-webhook--http-요청으로-알려-주기) · [C11. 경보의 약속(계약)과 검증](concept.md#c11-경보의-약속계약과-검증)

경보를 받을 작은 웹 앱입니다. **FastAPI**(Python으로 웹 API를 만드는 라이브러리)로 `POST /webhook/siem` 주소를 열어 두고, 들어온 JSON을 **Pydantic** 모델 `SiemAlert`로 검사한 뒤 터미널에 보여 줍니다(개념 정리 C11). 앱은 웹 서버 프로그램 **uvicorn**이 띄웁니다. FastAPI와 uvicorn은 1장의 `uv sync`로 이미 설치되어 있습니다.

```python file=labs/09_detection_rules/webhook_receiver.py
"""9장 실습: Kibana Webhook 커넥터가 보내는 SIEM 경보를 받아 터미널에 보여 주는 수신 앱.

교재 저장소 폴더에서 실행:
    uv run labs/09_detection_rules/webhook_receiver.py
주소:
    http://127.0.0.1:8081/webhook/siem   경보를 받는 곳 (POST)
    http://127.0.0.1:8081/health         살아 있는지 확인 (GET)
    http://127.0.0.1:8081/docs           API 문서와 시험 화면
"""

from __future__ import annotations

import argparse
import json
import logging
import sys
from typing import Literal

import uvicorn
from fastapi import FastAPI
from pydantic import BaseModel, ConfigDict, Field

app = FastAPI(title="9장 SIEM 경보 수신 앱")
logger = logging.getLogger("uvicorn.error")  # uvicorn이 터미널에 찍는 로그와 같은 곳에 남긴다


class SiemAlert(BaseModel):
    """커넥터 Test와 규칙 Actions가 보내는 JSON Body의 약속(계약)."""

    # 약속에 없는 필드도 버리지 않고 받는다. 문자열 앞뒤 공백은 지운다.
    model_config = ConfigDict(extra="allow", str_strip_whitespace=True)

    # 반드시 있어야 하는 다섯 필드
    alert_id: str = Field(min_length=1, description="경보 ID — Actions에서는 {{alert.id}}")
    rule_id: str = Field(min_length=1, description="규칙 ID — {{context.rule.id}}")
    rule_name: str = Field(min_length=1, description="규칙 이름 — {{context.rule.name}}")
    severity: Literal["low", "medium", "high", "critical"] = Field(description="심각도 — {{context.rule.severity}}")
    action_time: str = Field(min_length=1, description="규칙이 액션을 보내기로 정한 시각 — {{date}}")
    # 없어도 되는 필드: 경보를 만든 묶음(IP·계정). 커넥터 Test처럼 보내지 않으면 None
    source_ip: str | None = Field(default=None, description="출발지 IP — {{#context.alerts}}{{source.ip}}{{/context.alerts}}")
    user_name: str | None = Field(default=None, description="계정 이름 — {{#context.alerts}}{{user.name}}{{/context.alerts}}")


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/webhook/siem")
def receive_siem_alert(payload: SiemAlert) -> dict:
    # 약속에 맞지 않는 Body는 여기까지 오지 못하고 FastAPI가 422로 돌려보낸다
    logger.info("SIEM 경보 수신:\n%s", json.dumps(payload.model_dump(), ensure_ascii=False, indent=2))
    return {"received": True, "alert_id": payload.alert_id}


if __name__ == "__main__":
    # Windows 터미널에서도 한글 경보가 깨지지 않게 한다
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="SIEM 경보를 받아 터미널에 보여 줍니다.")
    parser.add_argument("--port", type=int, default=8081, help="받을 포트 (기본 8081)")
    args = parser.parse_args()
    uvicorn.run(app, host="127.0.0.1", port=args.port)
```

**새 터미널**을 열어 교재 저장소 폴더에서 실행합니다. 이 터미널은 실습이 끝날 때까지 켜 둡니다.

```bat
uv run labs/09_detection_rules/webhook_receiver.py
```

```text
INFO:     Started server process [12345]
INFO:     Waiting for application startup.
INFO:     Application startup complete.
INFO:     Uvicorn running on http://127.0.0.1:8081 (Press CTRL+C to quit)
```

브라우저에서 `http://127.0.0.1:8081/health`를 열면 `{"status":"ok"}`가 보입니다.

### 직접 보내 보기

Kibana를 연결하기 전에 앱 혼자 잘 받는지 시험합니다. `http://127.0.0.1:8081/docs`를 열면 FastAPI가 만든 API 문서 화면이 나옵니다. **POST /webhook/siem**을 펼치고 **Try it out**을 누른 뒤, **Request body**를 다음 JSON으로 바꿉니다.

```json
{
  "alert_id": "connector-test-001",
  "rule_id": "manual-test",
  "rule_name": "Webhook 연결 테스트",
  "severity": "low",
  "action_time": "manual-test"
}
```

**Execute**를 누르면 **Response body**에 `{"received": true, "alert_id": "connector-test-001"}`가, 수신 앱 터미널에 받은 내용이 나옵니다. 보내지 않은 `source_ip`·`user_name`은 `null`(없음)입니다.

```text
INFO:     SIEM 경보 수신:
{
  "alert_id": "connector-test-001",
  "rule_id": "manual-test",
  "rule_name": "Webhook 연결 테스트",
  "severity": "low",
  "action_time": "manual-test",
  "source_ip": null,
  "user_name": null
}
INFO:     127.0.0.1:60626 - "POST /webhook/siem HTTP/1.1" 200 OK
```

이번에는 `"severity"`를 `"low"`에서 `"unknown"`으로 바꿔 **Execute**를 누릅니다. 응답 코드가 **422**이고, 어느 필드가 왜 틀렸는지 알려 줍니다. 터미널에는 「SIEM 경보 수신」이 찍히지 않습니다. 검사에서 걸려 함수가 실행되지 않았기 때문입니다.

```text
{
  "detail": [
    {
      "type": "literal_error",
      "loc": [ "body", "severity" ],
      "msg": "Input should be 'low', 'medium', 'high' or 'critical'",
      …
```

## 7. Webhook 커넥터 만들기

> 📘 개념 [C8. 커넥터와 액션 — 어디로, 무엇을, 언제](concept.md#c8-커넥터와-액션--어디로-무엇을-언제) · [C9. Webhook — HTTP 요청으로 알려 주기](concept.md#c9-webhook--http-요청으로-알려-주기)

Kibana에 「경보를 어디로 보낼지」를 저장합니다. **Stack Management → Connectors**에서 **Create connector**를 누르고, 검색란에 `webhook`을 넣어 **Webhook** 카드를 고릅니다. 옆의 **Webhook - Case Management**는 다른 커넥터이므로 고르지 않습니다.

| 화면 항목 | 넣을 값 |
| --- | --- |
| Connector name | `siem-local-webhook` |
| Method | `POST` (기본값) |
| URL | `http://127.0.0.1:8081/webhook/siem` |
| Authentication | **None** (기본값은 Basic authentication이므로 바꿉니다) |
| Add HTTP header | 켜기 → Key `Content-Type`, Value `application/json` |

![Webhook 커넥터 설정 — 이름, 주소, 인증 없음, 헤더](images/webhook-connector.png "65%")

입력을 마치면 아래의 **Save & test**를 누릅니다. 커넥터가 저장되고 곧바로 **Test** 탭이 열립니다.

> [!NOTE]
> 인증을 None으로 둔 것은 Kibana와 수신 앱이 같은 컴퓨터 안(`127.0.0.1`)에서만 주고받기 때문입니다. 다른 컴퓨터로 보내는 실제 운영에서는 인증과 HTTPS를 씁니다.

## 8. 커넥터 Test로 연결 확인하기

> 📘 개념 [C8. 커넥터와 액션 — 어디로, 무엇을, 언제](concept.md#c8-커넥터와-액션--어디로-무엇을-언제) · [C12. 실패 지점 나누기 — 어느 연결에서 끊겼나](concept.md#c12-실패-지점-나누기--어느-연결에서-끊겼나)

Test 탭의 **Body**에 6절에서 보낸 JSON을 그대로 넣고 **Run**을 누릅니다. 아래 **Results**에 **Test was successful**이 나오면 「Kibana → 수신 앱」 연결이 된 것입니다.

![커넥터 Test 탭 — Body를 넣고 Run, 성공 결과](images/connector-test.png "65%")

수신 앱 터미널에도 6절과 같은 내용이 한 번 더 찍힙니다. 이번에는 브라우저가 아니라 **Kibana가 보낸** 것입니다.

> [!WARNING]
> Body 입력란은 `{`를 치면 `}`를 자동으로 붙여 줍니다. 그래서 `{`를 먼저 친 뒤 붙여 넣거나 JSON을 손으로 치면 마지막 줄에 `}`가 **두 개** 생깁니다. 빈 입력란에 그대로 붙여 넣고, 끝의 `}`가 하나인지 확인합니다. 하나 더 붙으면 수신 앱이 422로 거절하고, Results에 **Test failed to run**과 `error calling webhook, invalid response`, `[422] Unprocessable Entity`가 나옵니다.

나중에 커넥터를 다시 열려면 **Stack Management → Connectors** 목록에서 `siem-local-webhook` 이름을 누르고 **Test** 탭을 고릅니다.

## 9. 규칙에 Webhook 액션 붙이기

> 📘 개념 [C10. Mustache 변수와 알림 빈도](concept.md#c10-mustache-변수와-알림-빈도)

이제 「경보가 생기면 무엇을 보낼지」를 규칙에 붙입니다. **Security → Rules** → **Detection rules (SIEM)** 목록에서 `반복 로그인 실패 탐지`를 눌러 열고, 오른쪽 위 **Edit rule settings** → **Actions** 탭으로 갑니다.

1. **Select a connector type**에서 **Webhook**을 누릅니다. 커넥터가 `siem-local-webhook` 하나뿐이면 자동으로 골라집니다.
2. **Action frequency**의 왼쪽 버튼 **Summary of alerts**를 눌러 **For each alert**로 바꿉니다. 오른쪽 **Per rule run**은 그대로 둡니다.
3. 두 스위치(If alert matches a query, If alert is generated during timeframe)는 끈 채로 둡니다.
4. **Body**에 다음 JSON을 넣습니다. 8절의 WARNING처럼 끝의 `}`가 하나인지 확인합니다.

```json
{
  "alert_id": "{{alert.id}}",
  "rule_id": "{{context.rule.id}}",
  "rule_name": "{{context.rule.name}}",
  "severity": "{{context.rule.severity}}",
  "action_time": "{{date}}",
  "source_ip": "{{#context.alerts}}{{source.ip}}{{/context.alerts}}",
  "user_name": "{{#context.alerts}}{{user.name}}{{/context.alerts}}"
}
```

![규칙 Actions 탭 — 커넥터, For each alert, Mustache 변수를 넣은 Body](images/rule-actions-webhook.png "80%")

`{{ }}` 부분은 Kibana가 보낼 때 실제 값으로 바꿉니다. 마지막 두 줄은 경보 문서의 `source.ip`·`user.name`을 꺼내 오는 반복 구간입니다. 10장의 대응 앱은 이 `user_name`으로 어느 계정을 막을지 정합니다.

맨 아래 **Save changes**를 누릅니다.

## 10. 실제 경보 받기

> 📘 개념 [C5. 경보 — 규칙이 만드는 문서](concept.md#c5-경보--규칙이-만드는-문서) · [C10. Mustache 변수와 알림 빈도](concept.md#c10-mustache-변수와-알림-빈도)

5절처럼 지금 시각의 로그를 덧붙입니다.

```bat
uv run labs/07_filebeat/generate_sample_logs.py --minutes 1 --append
```

1~2분 뒤 수신 앱 터미널에 **진짜 경보**가 찍힙니다. 변수 자리가 모두 실제 값으로 바뀌었습니다.

```text
INFO:     SIEM 경보 수신:
{
  "alert_id": "8ce0c93249f24c825d5e6c02ae4105cdd6b4820d78aafc513ee56f77674cdbf1",
  "rule_id": "8e61f17e-bfcd-44d9-a58f-21f8130b34f5",
  "rule_name": "반복 로그인 실패 탐지",
  "severity": "high",
  "action_time": "2026-12-11T05:15:46.659Z",
  "source_ip": "198.51.100.23",
  "user_name": "admin"
}
INFO:     127.0.0.1:50854 - "POST /webhook/siem HTTP/1.1" 200 OK
```

**Security → Alerts**에서 가장 위 경보를 펼치고 Table 탭에서 `kibana.alert.uuid`를 찾아, 수신 앱이 받은 `alert_id`와 같은지 비교합니다. 5절의 Dev Tools 요청으로 봐도 됩니다. ID·시각 값은 사람마다 다릅니다. `action_time`은 규칙이 액션을 보내기로 정한 시각이며 끝의 `Z`는 UTC(한국 시간보다 9시간 이른 세계 표준시)라는 뜻입니다.

이로써 로그 한 줄이 **수집 → 저장 → 탐지 → 경보 → 전송**을 거쳐 우리 앱까지 도착했습니다.

## 11. 일부러 끊어 보고 실패 지점 찾기

> 📘 개념 [C12. 실패 지점 나누기 — 어느 연결에서 끊겼나](concept.md#c12-실패-지점-나누기--어느-연결에서-끊겼나)

수신 앱이 꺼져 있을 때 경보가 나면 어떻게 되는지 봅니다.

1. 수신 앱 터미널에서 `Ctrl`+`C`로 앱을 끕니다.
2. 로그를 덧붙입니다(10절 명령).
3. 1~2분 뒤 **Security → Alerts**를 봅니다. 새 경보는 **생깁니다.** 수집·탐지는 정상입니다.
4. **Stack Management → Connectors**의 **Logs** 탭을 엽니다. `siem-local-webhook` 줄의 Response가 **Failed**입니다.

Kibana를 실행한 터미널에는 실패 원인이 찍힙니다. `ECONNREFUSED`는 수신 앱에 접속하지 못했다(connection refused)는 뜻입니다.

```text
[ERROR][plugins.actions] Action '…' failed: error calling webhook, request failed: [ECONNREFUSED] connect ECONNREFUSED 127.0.0.1:8081
```

이제 6절 명령으로 수신 앱을 다시 켭니다. Kibana는 실패한 전송을 처음 보낸 것까지 모두 세 번 시도합니다(두 번째는 약 30초 뒤, 세 번째는 그 뒤 5분 안, 개념 정리 C9). 시도할 때마다 Logs 탭에 줄이 하나씩 생기므로 Failed 줄이 더 보일 수 있습니다. 세 번째 시도 전에 수신 앱을 켰다면 몇 분 안에 놓쳤던 경보가 늦게 도착하고 Logs 탭에 **Succeeded** 줄이 생깁니다. 늦게 온 경보의 `action_time`은 처음 보내려던 시각 그대로입니다. 세 번 모두 실패한 뒤라면 그 경보는 앱에 오지 않습니다. 그래도 경보 문서는 Alerts에 남아 있으므로 사람이 확인할 수 있습니다.

| 본 것 | 정상인가 | 뜻 |
| --- | --- | --- |
| `filebeat-*` 문서 수가 늘었다 | ✅ | 로그 → Elasticsearch 연결 정상 |
| 규칙 Last response `succeeded` | ✅ | 규칙 실행 정상 |
| Alerts에 새 경보 | ✅ | 탐지 정상 |
| Connectors Logs에 Failed | ❌ | **경보 → 수신 앱** 연결이 끊김 |

## 12. 실습을 마칠 때

> 📘 개념 [C6. 라이선스 — Basic과 Trial](concept.md#c6-라이선스--basic과-trial)

10장에서 이 규칙·커넥터·Trial을 그대로 씁니다. 지우지 않습니다.

- **수신 앱**: `Ctrl`+`C`로 끕니다. 10장의 대응 앱이 같은 8081 포트를 씁니다.
- **Filebeat**: 10장을 바로 이어서 하면 켜 둡니다. 쉬었다 하면 `Ctrl`+`C`로 끄고, 10장을 시작할 때 다시 켭니다.
- **규칙**: 1분마다 실행되지만 새 로그가 없으면 경보를 만들지 않으므로 켜 둬도 됩니다. 오래 쓰지 않을 때는 규칙 화면의 **Enable** 스위치를 끕니다.

**Trial 만료일**은 **Stack Management → License Management**나 `GET _license`의 `expiry_date`에서 확인합니다.

### Trial이 끝난 뒤 복습할 때

Trial이 끝나도 라이선스는 저절로 Basic이 되지 않습니다. `GET _license`의 `type`이 `trial`, `status`가 `expired`이면 Kibana가 규칙과 커넥터를 모두 멈추므로, **License Management**에서 **Revert to Basic** → **Confirm**을 눌러 Basic으로 바꿉니다(Dev Tools에서는 `POST _license/start_basic?acknowledge=true`). Trial은 같은 8.x 버전에서 다시 켤 수 없습니다. Basic으로 바꾼 뒤 이 장에서 되는 것과 안 되는 것은 다음과 같습니다.

| 실습 | Trial이 끝난 뒤 |
| --- | --- |
| 1절 암호화 키, 3·4·5절 규칙과 Alerts | 그대로 됩니다 |
| 6절 수신 앱과 `/docs` 시험 | 그대로 됩니다 (Kibana와 상관없음) |
| 7·8·9절 Webhook 커넥터와 액션 | 안 됩니다. 커넥터를 만들 수 없고, 만들어 둔 Webhook 액션도 실행되지 않습니다 |
| 10·11절 실제 경보 받기 | 안 됩니다. 5절의 Dev Tools 요청으로 경보 ID·IP·계정을 꺼내, `/docs`에서 9절의 Body 모양대로 직접 보내 같은 흐름을 확인합니다 |

Kibana 안에서 「경보가 생기면 어딘가로 보내기」를 연습하고 싶다면, Basic에서도 되는 **Index** 커넥터(경보 내용을 인덱스에 문서로 쓰기)나 **Server log** 커넥터(Kibana 로그에 쓰기)를 9절과 같은 방법으로 붙여 볼 수 있습니다. Webhook을 계속 써야 하면 Elastic에 [Trial 연장](https://www.elastic.co/trialextension)을 신청합니다.

## 직접 해보기

> 📘 개념 [C2. 규칙 유형 — 무엇을 기준으로 경보를 만드나](concept.md#c2-규칙-유형--무엇을-기준으로-경보를-만드나) · [C3. Threshold 규칙 — 묶어서 세고 기준을 넘으면 경보](concept.md#c3-threshold-규칙--묶어서-세고-기준을-넘으면-경보) · [C11. 경보의 약속(계약)과 검증](concept.md#c11-경보의-약속계약과-검증)

1. **경로 스캔 탐지 규칙 만들기.** 8장 「직접 해보기」 1번에서 계산한 「최근 6분 동안 Nginx에서 404를 10번 이상 받은 IP」를 Threshold 규칙 `경로 스캔 탐지`로 만들어 보세요. 심각도는 **Medium**, 실행 주기는 4절과 같게 합니다. 로그를 덧붙인 뒤 어떤 IP로 몇 건짜리 경보가 생기나요?
2. **실패 횟수도 보내기.** 9절의 Body에 `"failed_count"` 필드를 더해, 경보의 `kibana.alert.threshold_result.count` 값을 함께 보내 보세요. 수신 앱 코드를 고치지 않아도 받아지는 이유는 무엇인가요?
3. **빈 경보 ID 보내 보기.** `/docs`에서 `alert_id`를 빈 문자열 `""`로 바꿔 보내 보세요. 어떤 응답이 오나요? 또 액션 빈도를 Summary of alerts로 두면 `alert_id`에는 무엇이 들어갈까요?

<details>
<summary>직접 해보기 풀이</summary>

1. Define rule에서 Custom query를 `event.dataset: "nginx.access" and http.response.status_code: 404`, Group by를 `source.ip` 하나, Threshold를 `10`으로 둡니다. About에서 Default severity를 Medium으로 고르면 Default risk score가 47이 됩니다. 로그를 덧붙이고 1~2분 뒤 Alerts에 `source.ip` = `203.0.113.45`, `kibana.alert.threshold_result.count` = 50인 경보가 생깁니다. 이 규칙에는 Webhook 액션을 붙이지 않았으므로 수신 앱에는 오지 않습니다. 붙이더라도 10장의 대응 앱은 `medium` 경보로는 계정을 막지 않습니다.
2. Body 마지막 줄 끝에 `,`를 붙이고 다음 줄을 더합니다.

```json
  "failed_count": "{{#context.alerts}}{{kibana.alert.threshold_result.count}}{{/context.alerts}}"
```

수신 앱 터미널에 `"failed_count": "59"`가 함께 찍힙니다. `SiemAlert` 모델이 `extra="allow"`로 약속에 없는 필드도 받아 두기 때문입니다. 값이 따옴표 안에 있으므로 숫자가 아닌 문자열 `"59"`로 옵니다.

3. 422 응답과 함께 `"type": "string_too_short"`, `"msg": "String should have at least 1 character"`가 옵니다. `alert_id`에 `min_length=1`을 걸어 두었기 때문입니다. Summary of alerts 빈도에서는 `{{alert.id}}`가 경보 ID가 아니라 **규칙 ID**로 바뀌어, `alert_id`가 `rule_id`와 같은 값(`8e61f17e-…`)으로 옵니다. 빈 문자열이 아니므로 검사는 통과하지만 어느 경보인지 가릴 수 없고, 경보가 여러 개면 IP·계정이 한 줄로 이어 붙습니다. 그래서 이 실습은 For each alert를 씁니다(개념 정리 C10).

</details>

## 완료 확인

- [ ] `GET kbn:/api/alerting/_health`에서 `has_permanent_encryption_key`가 `true`다.
- [ ] `GET _license`의 `type`이 `trial`이고 만료일을 확인했다.
- [ ] Alerts에서 `198.51.100.23` / `admin`, 59건짜리 경보를 확인했다.
- [ ] `/docs`에서 정상 JSON은 200, 틀린 `severity`는 422인 것을 확인했다.
- [ ] 커넥터 Test가 `Test was successful`이었다.
- [ ] 실제 경보 JSON을 받았고, `alert_id`가 Alerts의 `kibana.alert.uuid`와 같았다.
- [ ] 수신 앱을 끈 상태에서 Connectors Logs의 Failed와 Kibana 터미널의 ECONNREFUSED를 확인했다.

## 정리

- 탐지 규칙은 Define(무엇을) → About(이름·심각도) → Schedule(얼마나 자주·얼마만큼) → Actions(어디로 알릴지) 네 단계로 만듭니다.
- Threshold 규칙은 Group by 조합별로 세어 기준을 넘으면 경보 문서를 만들고, 경보에는 묶음 값과 센 수(`threshold_result`)가 들어갑니다.
- 규칙·커넥터의 비밀은 `kibana.yml`의 고정 암호화 키로 지키고, Webhook 커넥터는 Trial(30일, 메이저 버전마다 한 번)에서 씁니다.
- 커넥터는 어디로, 액션은 무엇을 언제 보낼지 정합니다. Body의 Mustache 변수는 보내는 순간 실제 값으로 바뀌고, 경보마다 보내려면 For each alert를 씁니다.
- 수신 앱은 Pydantic 모델로 JSON 계약을 검사하고 어긋나면 422로 거절합니다. 경보가 오지 않으면 Alerts → 커넥터 Test → Connectors Logs 순서로 끊긴 곳을 찾습니다.

## 문제가 생겼을 때

| 증상 | 확인할 것 |
| --- | --- |
| 1절 키 생성 명령이 `No keys to write` | `kibana.yml`에 이미 키가 있습니다. 새로 만들지 말고 그대로 씁니다. |
| Kibana를 다시 켰더니 `kibana.yml` 오류로 꺼짐 | 붙여 넣은 줄 앞에 공백이 생겼거나 같은 설정이 두 번 들어갔는지 확인합니다. 각 줄은 맨 앞에서 시작해야 합니다. |
| `start_trial`이 `"trial_was_started": false` | 이 8.x 버전에서 이미 Trial을 쓴 적이 있습니다. 12절의 「Trial이 끝난 뒤 복습할 때」를 따릅니다. |
| **Webhook** 카드가 흐리고 눌리지 않음 | 라이선스가 `trial`인지 확인하고, 켠 지 얼마 안 됐으면 1분쯤 뒤 새로 고칩니다. |
| `uv run`에서 `Failed to spawn: labs/…` | 교재 저장소 폴더 밖에서 실행했습니다. 터미널 줄 앞의 경로가 `rag-search-textbook`으로 끝나는지 보고, 아니면 1장 6절처럼 그 폴더로 옮긴 뒤 다시 실행합니다. |
| Group by에 빨간 경고나 다른 필드 | `Enter`로 넣으려 했습니다. 남은 글자나 잘못 들어간 항목(×)을 지우고, 목록에서 정확한 이름을 마우스로 누릅니다. |
| 5절에서 경보가 안 생김 | 로그를 덧붙인 지 6분이 지났으면 다시 덧붙입니다. 규칙 화면의 Last response, Index Patterns(`filebeat-*`), KQL 오타를 봅니다. |
| 경보 숫자가 59가 아님 | 6분 안에 로그를 여러 번 넣었으면 59의 배수가 나올 수 있습니다. |
| 수신 앱이 `error while attempting to bind on address`로 안 켜짐 (macOS는 끝에 `address already in use`, Windows는 `10048`) | 8081 포트를 다른 프로그램이 쓰고 있습니다. 이미 켜 둔 수신 앱 터미널이 있는지 찾아 끕니다. |
| `Ctrl`+`C`를 눌러도 앱이 꺼지지 않음 (Windows) | `Ctrl`+`C`를 한 번 더 누릅니다. 그래도 꺼지지 않으면 그 터미널을 닫습니다(VS Code는 터미널의 휴지통 아이콘 **Kill Terminal**). 터미널을 닫으면 그 안에서 돌던 앱도 함께 꺼집니다. |
| 커넥터 Test가 `request failed: [ECONNREFUSED]` | 수신 앱이 꺼져 있거나 URL의 포트·경로가 틀렸습니다. |
| 커넥터 Test가 `invalid response` | 수신 앱 터미널의 `422` 줄을 봅니다. Body의 `}` 중복, 필드 이름 오타, `severity` 값을 확인합니다. |
| Test는 되는데 실제 경보가 안 옴 | Alerts에 새 경보가 있는지, 규칙 Actions에 Webhook이 저장됐는지, Connectors Logs에 Failed가 있는지 봅니다. |
| 받은 JSON의 `alert_id`가 `rule_id`와 같음 | 액션 빈도가 Summary of alerts입니다. **For each alert**로 바꿉니다. |
| 실제 경보가 Connectors Logs에 `invalid response: [422]`로 실패 | 9절 Body 끝의 `}` 중복, 필드 이름 오타를 확인합니다. 같은 Body로 다시 보내므로 고치기 전까지는 계속 거절됩니다. |
| 받은 `source_ip`·`user_name`이 빈 문자열 | Body의 `{{#context.alerts}}`·`{{/context.alerts}}` 짝과 필드 이름 오타를 확인합니다. |
