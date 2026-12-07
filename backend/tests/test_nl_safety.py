from fastapi.testclient import TestClient

from app.core.config import settings
from app.main import app
from app.strategy import safety


def _login(client: TestClient, username: str = "admin") -> dict[str, str]:
    password = {"admin": "admin123", "member": "member123", "guest": "guest123"}[username]
    response = client.post(
        "/api/auth/login", json={"username": username, "password": password}
    )
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def test_global_command_requires_bound_confirmation_token(monkeypatch):
    monkeypatch.setattr(settings, "simulator_failure_rate", 0.0)
    with TestClient(app) as client:
        headers = _login(client)

        first = client.post(
            "/api/nl/execute", headers=headers, json={"text": "关闭所有灯"}
        )
        assert first.status_code == 200, first.text
        body = first.json()
        assert body["requiresConfirmation"] is True
        assert body["dangerous"] is True
        assert "global" in body["dangerousReasons"]
        assert body["confirmationToken"]
        assert len(body["targets"]) >= 3
        token = body["confirmationToken"]

        # ``confirm: true`` without a token no longer executes anything.
        missing = client.post(
            "/api/nl/execute",
            headers=headers,
            json={"text": "关闭所有灯", "confirm": True},
        )
        assert missing.status_code == 422

        tampered = token[:-1] + ("0" if token[-1] != "0" else "1")
        assert (
            client.post(
                "/api/nl/execute",
                headers=headers,
                json={
                    "text": "关闭所有灯",
                    "confirm": True,
                    "confirmToken": tampered,
                },
            ).status_code
            == 422
        )

        # The token is bound to the exact utterance.
        mismatched = client.post(
            "/api/nl/execute",
            headers=headers,
            json={
                "text": "关闭全部灯",
                "confirm": True,
                "confirmToken": token,
            },
        )
        assert mismatched.status_code == 422

        confirmed = client.post(
            "/api/nl/execute",
            headers=headers,
            json={
                "text": "关闭所有灯",
                "confirm": True,
                "confirmToken": token,
            },
        )
        assert confirmed.status_code == 200, confirmed.text
        result = confirmed.json()
        assert result["ok"] is True
        assert result["confirmed"] is True
        assert len(result["results"]) == len(body["targets"])
        assert all(item["status"] == "ok" for item in result["results"])

        audit = client.get(
            "/api/audit?action=assist.confirmed", headers=headers
        )
        assert audit.status_code == 200
        assert audit.json()["items"]


def test_assist_whitelist_blocks_unlisted_device_types(monkeypatch):
    monkeypatch.setattr(settings, "simulator_failure_rate", 0.0)
    monkeypatch.setattr(settings, "assist_allowed_types", ["light"])
    with TestClient(app) as client:
        headers = _login(client)

        blocked = client.post(
            "/api/nl/execute",
            headers=headers,
            json={"text": "把客厅空调调到26度"},
        )
        assert blocked.status_code == 200, blocked.text
        body = blocked.json()
        assert body["ok"] is False
        assert body["blockedByWhitelist"] is True
        assert body["results"] == []
        assert [item["typeKey"] for item in body["blocked"]] == ["ac"]
        assert "ASSIST_ALLOWED_TYPES" in body["message"]

        allowed = client.post(
            "/api/nl/execute", headers=headers, json={"text": "打开客厅主灯"}
        )
        assert allowed.status_code == 200, allowed.text
        assert allowed.json()["ok"] is True
        assert allowed.json()["confirmed"] is False

        audit = client.get("/api/audit?action=assist.blocked", headers=headers)
        assert audit.status_code == 200
        items = audit.json()["items"]
        assert items
        assert items[0]["detail"]["blockedTypes"] == ["ac"]


def test_configured_sensitive_type_requires_confirmation(monkeypatch):
    monkeypatch.setattr(settings, "simulator_failure_rate", 0.0)
    monkeypatch.setattr(settings, "assist_confirm_types", ["light"])
    with TestClient(app) as client:
        headers = _login(client)

        first = client.post(
            "/api/nl/execute", headers=headers, json={"text": "打开客厅主灯"}
        )
        assert first.status_code == 200, first.text
        body = first.json()
        assert body["requiresConfirmation"] is True
        assert body["dangerousReasons"] == ["type:light"]

        confirmed = client.post(
            "/api/nl/execute",
            headers=headers,
            json={
                "text": "打开客厅主灯",
                "confirm": True,
                "confirmToken": body["confirmationToken"],
            },
        )
        assert confirmed.status_code == 200, confirmed.text
        assert confirmed.json()["ok"] is True
        assert confirmed.json()["confirmed"] is True


def test_confirmation_tokens_bind_actor_and_expire(monkeypatch):
    monkeypatch.setattr(safety.time, "time", lambda: 1000)
    issued = safety.issue_confirmation("admin", "关闭  所有灯", [1, 2], ttl_s=10)
    token = issued["confirmationToken"]

    assert safety.verify_confirmation(token, "admin", "关闭 所有灯", [2, 1]) is True
    assert safety.verify_confirmation(token, "member", "关闭 所有灯", [1, 2]) is False
    assert safety.verify_confirmation(token, "admin", "关闭所有灯", [1, 2]) is False
    assert safety.verify_confirmation(token, "admin", "关闭 所有灯", [1]) is False

    monkeypatch.setattr(safety.time, "time", lambda: 1011)
    assert safety.verify_confirmation(token, "admin", "关闭 所有灯", [1, 2]) is False
