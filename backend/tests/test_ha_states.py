import json

import pytest
from fastapi.testclient import TestClient

from app.core.ws import ConnectionManager
from app.main import app

STATE_KEYS = {
    "entity_id",
    "state",
    "attributes",
    "last_changed",
    "last_reported",
    "context",
}


def _login(client: TestClient) -> dict[str, str]:
    login = client.post(
        "/api/auth/login", json={"username": "admin", "password": "admin123"}
    )
    assert login.status_code == 200
    return {"Authorization": f"Bearer {login.json()['access_token']}"}


class FakeSocket:
    def __init__(self) -> None:
        self.messages: list[str] = []

    async def accept(self) -> None:
        pass

    async def send_text(self, text: str) -> None:
        self.messages.append(text)


@pytest.mark.asyncio
async def test_broadcast_event_only_reaches_subscribers():
    manager = ConnectionManager()
    subscriber, other = FakeSocket(), FakeSocket()
    await manager.connect(subscriber)
    await manager.connect(other)
    await manager.subscribe(subscriber, "state_changed", 7)

    await manager.broadcast_event("state_changed", {"entity_id": "light.demo"})

    assert len(subscriber.messages) == 1
    assert other.messages == []
    message = json.loads(subscriber.messages[0])
    assert message["id"] == 7
    assert message["type"] == "event"
    assert message["event"]["event_type"] == "state_changed"
    assert message["event"]["data"] == {"entity_id": "light.demo"}
    assert message["event"]["time_fired"]


def test_states_endpoint_returns_ha_state_contract():
    with TestClient(app) as client:
        assert client.get("/api/states").status_code == 401
        headers = _login(client)

        response = client.get("/api/states", headers=headers)
        assert response.status_code == 200
        states = response.json()
        assert len(states) >= 10

        light = next(item for item in states if item["entity_id"].startswith("light."))
        assert set(light) == STATE_KEYS
        assert light["entity_id"] == "light.light_1"
        assert light["state"] in {"on", "off"}
        assert isinstance(light["attributes"], dict)
        assert light["last_changed"]
        assert light["last_reported"]
        assert light["context"]["id"]
        assert light["context"]["parent_id"] is None
        assert light["context"]["user_id"] is None

        filtered = client.get(
            "/api/states", headers=headers, params={"entity_id": light["entity_id"]}
        )
        assert filtered.status_code == 200
        assert [item["entity_id"] for item in filtered.json()] == [light["entity_id"]]

        service = "turn_off" if light["state"] == "on" else "turn_on"
        command = client.post(
            f"/api/entities/{light['entity_id']}/commands",
            headers=headers,
            json={"service": service},
        )
        assert command.status_code == 200

        updated = client.get(
            "/api/states", headers=headers, params={"entity_id": light["entity_id"]}
        ).json()[0]
        assert updated["state"] == command.json()["entity"]["state"]
        assert updated["state"] != light["state"]


def test_websocket_get_states_and_subscribe_state_changed():
    with TestClient(app) as client:
        headers = _login(client)
        states = client.get("/api/states", headers=headers).json()
        light = next(item for item in states if item["entity_id"].startswith("light."))
        token = headers["Authorization"].split(" ", 1)[1]

        with client.websocket_connect(f"/ws/state?token={token}") as websocket:
            snapshot = websocket.receive_json()
            assert snapshot["type"] == "snapshot"

            websocket.send_json({"id": 1, "type": "get_states"})
            result = websocket.receive_json()
            assert result["id"] == 1
            assert result["type"] == "result"
            assert result["success"] is True
            assert any(
                item["entity_id"] == light["entity_id"] for item in result["result"]
            )
            assert set(result["result"][0]) == STATE_KEYS

            websocket.send_json(
                {"id": 2, "type": "subscribe_events", "event_type": "state_changed"}
            )
            ack = websocket.receive_json()
            assert ack == {"id": 2, "type": "result", "success": True, "result": None}

            service = "turn_off" if light["state"] == "on" else "turn_on"
            changed = client.post(
                f"/api/entities/{light['entity_id']}/commands",
                headers=headers,
                json={"service": service},
            )
            assert changed.status_code == 200

            event = None
            for _ in range(6):
                message = websocket.receive_json()
                if message.get("type") == "event":
                    event = message
                    break

            assert event is not None
            assert event["id"] == 2
            assert event["event"]["event_type"] == "state_changed"
            payload = event["event"]["data"]
            assert payload["entity_id"] == light["entity_id"]
            assert payload["old_state"]["state"] == light["state"]
            assert payload["new_state"]["state"] == changed.json()["entity"]["state"]
            assert set(payload["new_state"]) == STATE_KEYS

            websocket.send_json(
                {"id": 3, "type": "unsubscribe_events", "event_type": "state_changed"}
            )
            unsubscribed = None
            for _ in range(6):
                message = websocket.receive_json()
                if message.get("id") == 3:
                    unsubscribed = message
                    break
            assert unsubscribed is not None
            assert unsubscribed["success"] is True
