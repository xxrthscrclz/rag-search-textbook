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
