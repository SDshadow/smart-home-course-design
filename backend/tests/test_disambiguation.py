from fastapi.testclient import TestClient

from app.main import app


def _login(client: TestClient) -> dict[str, str]:
    response = client.post(
        "/api/auth/login", json={"username": "admin", "password": "admin123"}
    )
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def test_aliases_endpoint_derives_room_prefixed_short_names():
    with TestClient(app) as client:
        headers = _login(client)
        response = client.get("/api/assist/aliases", headers=headers)
        assert response.status_code == 200, response.text
        items = response.json()["items"]
        assert len(items) >= 10

        living_light = next(item for item in items if item["deviceName"] == "客厅主灯")
        assert living_light["roomName"] == "客厅"
        assert living_light["typeKey"] == "light"
        assert "客厅主灯" in living_light["aliases"]
        assert "主灯" in living_light["aliases"]


def test_nl_execute_asks_for_disambiguation_but_accepts_full_alias():
    with TestClient(app) as client:
        headers = _login(client)

        ambiguous = client.post(
            "/api/nl/execute", headers=headers, json={"text": "打开灯"}
        )
        assert ambiguous.status_code == 200, ambiguous.text
        body = ambiguous.json()
        assert body["ok"] is False
        assert body["requiresDisambiguation"] is True
        assert body["results"] == []
        assert len(body["candidates"]) >= 3
        assert {"客厅", "主卧", "次卧1", "次卧2"}.issubset(set(body["rooms"]))
        assert body["resolution"]["reason"] == "ambiguous"

        exact_alias = client.post(
            "/api/nl/execute", headers=headers, json={"text": "打开客厅主灯"}
        )
        assert exact_alias.status_code == 200, exact_alias.text
        exact = exact_alias.json()
        assert exact["ok"] is True
        assert len(exact["devices"]) == 1
        assert exact["devices"][0]["name"] == "客厅主灯"
        assert exact["resolution"]["source"] == "alias"
        assert exact["resolution"]["requiresDisambiguation"] is False

        room_hint = client.post(
            "/api/nl/execute",
            headers=headers,
            json={"text": "打开主灯", "room": "主卧"},
        )
        assert room_hint.status_code == 200, room_hint.text
        hinted = room_hint.json()
        assert hinted["ok"] is True
        assert [item["name"] for item in hinted["devices"]] == ["主卧主灯"]


def test_room_only_command_is_disambiguated_and_conversation_reports_choices():
    with TestClient(app) as client:
        headers = _login(client)

        room_only = client.post(
            "/api/nl/execute", headers=headers, json={"text": "打开客厅"}
        )
        assert room_only.status_code == 200, room_only.text
        assert room_only.json()["requiresDisambiguation"] is True
        assert len(room_only.json()["candidates"]) >= 3

        conversation_id = client.post(
            "/api/assist/conversations", headers=headers, json={"title": "消歧"}
        ).json()["id"]
        message = client.post(
            f"/api/assist/conversations/{conversation_id}/messages",
            headers=headers,
            json={"text": "打开灯"},
        )
        assert message.status_code == 200, message.text
        payload = message.json()
        assert payload["resolution"]["requiresDisambiguation"] is True
        assert "找到多个匹配设备" in payload["reply"]
        assert len(payload["resolution"]["candidates"]) >= 3

        resolved = client.post(
            f"/api/assist/conversations/{conversation_id}/messages",
            headers=headers,
            json={"text": "打开次卧1主灯"},
        )
        assert resolved.status_code == 200, resolved.text
        result = resolved.json()
        assert result["resolution"]["requiresDisambiguation"] is False
        assert result["resolution"]["source"] == "alias"
        assert [item["deviceName"] for item in result["resolution"]["candidates"]] == [
            "次卧1主灯"
        ]
