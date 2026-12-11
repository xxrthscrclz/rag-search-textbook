"""10장 대응 앱 시험: 경보 JSON 약속과 차단 요청을 확인한다.

교재 저장소 폴더에서 실행:
    uv run python -m unittest discover -s labs/10_response_app -v
"""

import json
import unittest
from unittest.mock import patch

import httpx
from fastapi.testclient import TestClient

import auth_app
from soar_app import app


class SoarAppTest(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)
        self.addCleanup(self.client.close)
        app.state.login_url = None
        self.addCleanup(setattr, app.state, "login_url", None)
        self.payload = {
            "alert_id": "connector-test-001",
            "rule_id": "manual-test",
            "rule_name": "Webhook 연결 테스트",
            "severity": "low",
            "action_time": "manual-test",
        }

    def test_health_and_required_fields(self):
        self.assertEqual(self.client.get("/health").json(), {"status": "ok"})
        self.assertEqual(self.client.get("/docs").status_code, 200)
        schema = self.client.get("/openapi.json").json()
        required = schema["components"]["schemas"]["SiemAlert"]["required"]
        self.assertEqual(set(required), set(self.payload))

    def test_connector_test_body_is_logged(self):
        with self.assertLogs("uvicorn.error", level="INFO") as logs:
            response = self.client.post("/webhook/siem", json=self.payload)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"received": True, "alert_id": "connector-test-001"})
        logged = json.loads(logs.records[0].getMessage().split("\n", 1)[1])
        self.assertEqual(logged["rule_name"], "Webhook 연결 테스트")

    def test_invalid_body_is_rejected_before_handler(self):
        for body in [{}, {**self.payload, "alert_id": "   "}, {**self.payload, "severity": "unknown"},
                     {**self.payload, "rule_id": 123}, [self.payload]]:
            with self.subTest(body=body), self.assertNoLogs("uvicorn.error"):
                self.assertEqual(self.client.post("/webhook/siem", json=body).status_code, 422)

    def test_high_alert_blocks_the_user_in_auth_app(self):
        app.state.login_url = "http://127.0.0.1:8082"
        auth = TestClient(auth_app.app)
        self.addCleanup(auth.close)
        self.addCleanup(auth_app.USERS["admin"].update, blocked=False)
        alert = {**self.payload, "severity": "high", "user_name": "admin", "source_ip": "198.51.100.23"}

        # 진짜 네트워크 대신 인증 앱의 TestClient로 /block 요청을 넘긴다
        def fake_post(url, json, timeout, trust_env):
            self.assertEqual(url, "http://127.0.0.1:8082/block")
            return auth.post("/block", json=json)

        with patch("soar_app.httpx.post", side_effect=fake_post), self.assertLogs("uvicorn.error", level="INFO"):
            response = self.client.post("/webhook/siem", json=alert)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["action"], {"username": "admin", "blocked": True})
        login = auth.post("/login", json={"username": "admin", "password": "1234"})
        self.assertEqual(login.status_code, 403)

    def test_low_alert_does_not_call_auth_app(self):
        app.state.login_url = "http://127.0.0.1:8082"
        with patch("soar_app.httpx.post") as post, self.assertLogs("uvicorn.error", level="INFO"):
            response = self.client.post("/webhook/siem", json={**self.payload, "user_name": "admin"})
        self.assertEqual(response.status_code, 200)
        self.assertNotIn("action", response.json())
        post.assert_not_called()

    def test_auth_app_down_returns_503(self):
        app.state.login_url = "http://127.0.0.1:8082"
        alert = {**self.payload, "severity": "high", "user_name": "admin"}
        with patch("soar_app.httpx.post", side_effect=httpx.ConnectError("refused")), \
                self.assertLogs("uvicorn.error", level="INFO"):
            response = self.client.post("/webhook/siem", json=alert)
        self.assertEqual(response.status_code, 503)


class AuthAppTest(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(auth_app.app)
        self.addCleanup(self.client.close)
        self.addCleanup(auth_app.USERS["admin"].update, blocked=False)

    def test_login_block_unblock_cycle(self):
        ok = {"username": "admin", "password": "1234"}
        self.assertEqual(self.client.post("/login", json=ok).status_code, 200)
        self.assertEqual(self.client.post("/login", json={**ok, "password": "x"}).status_code, 401)
        self.assertEqual(self.client.post("/block", json={"username": "admin"}).json()["blocked"], True)
        self.assertEqual(self.client.post("/login", json=ok).status_code, 403)
        self.client.post("/unblock", json={"username": "admin"})
        self.assertEqual(self.client.post("/login", json=ok).status_code, 200)
        self.assertEqual(self.client.post("/block", json={"username": "nobody"}).status_code, 404)


if __name__ == "__main__":
    unittest.main()
