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
