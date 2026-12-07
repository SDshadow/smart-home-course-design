from fastapi.testclient import TestClient

from app.main import app


def _login(client: TestClient) -> dict[str, str]:
    response = client.post(
        "/api/auth/login", json={"username": "admin", "password": "admin123"}
    )
    assert response.status_code == 200
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def test_mqtt_status_and_topics():
    with TestClient(app) as client:
        status = client.get("/api/integrations/mqtt/status")
        assert status.status_code == 200
        body = status.json()
        assert body["baseTopic"] == "smarthome"
        assert body["bridgeAvailabilityTopic"].endswith("/bridge/availability")
        assert body["heartbeatTopic"].endswith("/bridge/heartbeat")
        assert body["deviceOfflineTimeout"] >= 1
        assert "reconnects" in body

        topics = client.get("/api/integrations/mqtt/topics")
        assert topics.status_code == 200
        data = topics.json()
        assert data["baseTopic"] == "smarthome"
        assert data["discoveryPrefix"] == "homeassistant"
        assert any(item.endswith("/set") for item in data["subscriptions"])
        assert any(item.endswith("/trigger/#") for item in data["subscriptions"])
        assert "homeassistant/+/+/config" in data["discoveryPatterns"]

        entities = data["entities"]
        assert len(entities) >= 10
        light = next(item for item in entities if item["entityId"].startswith("light."))
        assert light["stateTopic"].endswith("/state")
        assert light["commandTopic"].endswith("/set")
        sensor = next(item for item in entities if item["domain"] == "sensor")
        assert sensor["commandTopic"] is None


def test_mqtt_manual_actions_require_login_and_report_offline_state():
    with TestClient(app) as client:
        assert client.post("/api/integrations/mqtt/reconnect").status_code == 401
        assert client.post("/api/integrations/mqtt/republish").status_code == 401

        headers = _login(client)
        reconnect = client.post("/api/integrations/mqtt/reconnect", headers=headers)
        assert reconnect.status_code == 200
        assert reconnect.json()["requested"] is False
        assert reconnect.json()["enabled"] is False

        republish = client.post("/api/integrations/mqtt/republish", headers=headers)
        assert republish.status_code == 200
        assert republish.json()["republished"] == 0
