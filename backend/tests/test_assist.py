from fastapi.testclient import TestClient

from app.main import app


def _login(client: TestClient, username: str = "admin") -> dict[str, str]:
    password = {"admin": "admin123", "member": "member123", "guest": "guest123"}[username]
    response = client.post(
        "/api/auth/login", json={"username": username, "password": password}
    )
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def test_conversation_follow_up_reuses_room_and_device_context():
    with TestClient(app) as client:
        headers = _login(client)
        created = client.post(
            "/api/assist/conversations", headers=headers, json={"title": "客厅空调"}
        )
        assert created.status_code == 200, created.text
        conversation = created.json()
        conversation_id = conversation["id"]
        assert conversation["context"] == {}

        first = client.post(
            f"/api/assist/conversations/{conversation_id}/messages",
            headers=headers,
            json={"text": "把客厅空调调到26度"},
        )
        assert first.status_code == 200, first.text
        first_body = first.json()
        assert first_body["followUp"] is False
        assert first_body["usedContext"] == []
        assert first_body["parsed"]["hassIntent"]["name"] == "HassSetTemperature"
        assert first_body["context"]["room"] == "客厅"
        assert first_body["context"]["type"] == "ac"
        assert "26" in first_body["reply"]

        follow_up = client.post(
            f"/api/assist/conversations/{conversation_id}/messages",
            headers=headers,
            json={"text": "调到24度"},
        )
        assert follow_up.status_code == 200, follow_up.text
        body = follow_up.json()
        assert body["followUp"] is True
        assert set(body["usedContext"]) == {"room", "type"}
        assert body["parsed"]["intent"] == {
            "room": "客厅",
            "type": "ac",
            "capability": "target_temp",
            "value": 24,
        }
        assert body["parsed"]["hassIntent"]["serviceData"] == {"temperature": 24}
        assert body["parsed"]["hassIntent"]["domain"] == "climate"
        assert body["conversation"]["context"]["value"] == 24

        detail = client.get(
            f"/api/assist/conversations/{conversation_id}", headers=headers
        )
        assert detail.status_code == 200
        messages = detail.json()["messages"]
        assert [item["role"] for item in messages] == [
            "user",
            "assistant",
            "user",
            "assistant",
        ]
        assert messages[0]["text"] == "把客厅空调调到26度"
        assert "24" in messages[-1]["text"]

        listing = client.get("/api/assist/conversations", headers=headers)
        assert listing.status_code == 200
        assert any(item["id"] == conversation_id for item in listing.json()["items"])


def test_global_command_skips_room_context_inheritance():
    with TestClient(app) as client:
        headers = _login(client)
        conversation_id = client.post(
            "/api/assist/conversations", headers=headers, json={"title": "全局指令"}
        ).json()["id"]

        client.post(
            f"/api/assist/conversations/{conversation_id}/messages",
            headers=headers,
            json={"text": "把客厅空调调到26度"},
        )
        global_command = client.post(
            f"/api/assist/conversations/{conversation_id}/messages",
            headers=headers,
            json={"text": "关闭所有灯"},
        )
        assert global_command.status_code == 200, global_command.text
        body = global_command.json()
        assert body["followUp"] is False
        assert body["parsed"]["intent"]["room"] is None
        assert body["parsed"]["intent"]["type"] == "light"
        assert body["parsed"]["needsConfirmation"] is True
        assert body["parsed"]["hassIntent"]["dangerous"] is True
        assert body["context"]["room"] is None
        assert "需要确认" in body["reply"]


def test_conversation_requires_auth_and_isolates_other_users():
    with TestClient(app) as client:
        assert client.get("/api/assist/conversations").status_code == 401

        admin = _login(client, "admin")
        member = _login(client, "member")
        conversation_id = client.post(
            "/api/assist/conversations", headers=admin, json={"title": "管理员对话"}
        ).json()["id"]

        assert (
            client.get(
                f"/api/assist/conversations/{conversation_id}", headers=member
            ).status_code
            == 404
        )
        assert (
            client.post(
                f"/api/assist/conversations/{conversation_id}/messages",
                headers=member,
                json={"text": "打开灯"},
            ).status_code
            == 404
        )

        blank = client.post(
            f"/api/assist/conversations/{conversation_id}/messages",
            headers=admin,
            json={"text": "   "},
        )
        assert blank.status_code == 422

        missing = client.post(
            "/api/assist/conversations/999999/messages",
            headers=admin,
            json={"text": "打开灯"},
        )
        assert missing.status_code == 404
