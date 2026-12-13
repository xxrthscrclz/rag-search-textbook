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
