from fastapi.testclient import TestClient

from app.main import app


def test_health_login_and_core_reads():
    with TestClient(app) as client:
        assert client.get("/api/health").status_code == 200

        login = client.post(
            "/api/auth/login", json={"username": "admin", "password": "admin123"}
        )
        assert login.status_code == 200
        token = login.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}

        floorplan = client.get("/api/floorplan", headers=headers)
        assert floorplan.status_code == 200
        assert floorplan.json()["revision"] >= 1
        assert len(floorplan.json()["data"]["objects"]) >= 10

        devices = client.get("/api/devices", headers=headers)
        assert devices.status_code == 200
        assert devices.json()["total"] >= 6

        scenes = client.get("/api/scenes", headers=headers)
        assert scenes.status_code == 200
        keys = {scene["key"] for scene in scenes.json()}
        assert {"home", "away", "sleep"}.issubset(keys)

        types = client.get("/api/furniture-types")
        assert types.status_code == 200
        ac = next(item for item in types.json() if item["key"] == "ac")
        assert "target_temp" in ac["capabilities"]
        assert ac["isDevice"] is True

        entities = client.get("/api/entities", headers=headers)
        assert entities.status_code == 200
        assert entities.json()["total"] >= 10
        light = next(item for item in entities.json()["items"] if item["domain"] == "light")
        assert light["entityId"].startswith("light.")

        command = client.post(
            f"/api/entities/{light['entityId']}/commands",
            headers=headers,
            json={"service": "turn_on"},
        )
        assert command.status_code == 200
        assert command.json()["entity"]["state"] == "on"

        history = client.get(f"/api/entities/{light['entityId']}/history", headers=headers)
        assert history.status_code == 200
        assert len(history.json()) >= 1

        sensor = next(
            item for item in entities.json()["items"] if item["entityId"] == "sensor.ac_1_current_temp"
        )
        stats = client.get(f"/api/entities/{sensor['entityId']}/statistics", headers=headers)
        assert stats.status_code == 200
        assert stats.json()["numeric"] is True
        assert stats.json()["stats"]["count"] >= 1

        logbook = client.get("/api/logbook", headers=headers)
        assert logbook.status_code == 200
        assert len(logbook.json()) >= 1

        automations = client.get("/api/automation", headers=headers)
        assert automations.status_code == 200
        assert len(automations.json()) >= 2
        assert any(item["key"] == "high_temp_ac" for item in automations.json())
