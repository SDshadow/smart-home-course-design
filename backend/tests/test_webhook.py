import time

from fastapi.testclient import TestClient

from app.main import app

HOOK_ID = "course-design-hook"


def _login(client: TestClient) -> dict[str, str]:
    response = client.post(
        "/api/auth/login", json={"username": "admin", "password": "admin123"}
    )
    assert response.status_code == 200
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def test_webhook_fires_matching_automation_and_renders_payload():
    with TestClient(app) as client:
        headers = _login(client)
        created = client.post(
            "/api/automation",
            headers=headers,
            json={
                "key": "test_webhook_notify",
                "name": "Webhook 通知",
                "enabled": True,
                "trigger": {"platform": "webhook", "webhook_id": HOOK_ID},
                "conditions": [],
                "actions": [
                    {
                        "variables": {
                            "who": "{{ trigger.payload.message }}",
                            "room_temp": "{{ states('sensor.sensor_1_temperature') }}",
                        }
                    },
                    {
                        "notification": "{{ who }}: {{ room_temp }}℃",
                        "title": "门铃 {{ trigger.payload.place }}",
                    },
                ],
            },
        )
        assert created.status_code == 200
        automation_id = created.json()["id"]

        try:
            response = client.post(
                f"/api/webhook/{HOOK_ID}",
                json={"message": "门口有人", "place": "前门"},
            )
            assert response.status_code == 200
            body = response.json()
            assert body["matched"] == 1
            run_id = body["runIds"][0]

            detail = None
            for _ in range(40):
                detail = client.get(f"/api/automation/runs/{run_id}").json()
                if detail["status"] != "running":
                    break
                time.sleep(0.05)

            assert detail is not None
            assert detail["status"] in {"ok", "partial"}
            assert detail["trigger"]["platform"] == "webhook"
            assert detail["trigger"]["payload"]["message"] == "门口有人"
            sensor = client.get("/api/entities/sensor.sensor_1_temperature").json()
            assert detail["trace"][0]["action"] == "variables"
            assert detail["trace"][1]["action"] == "notification"
            assert detail["trace"][1]["message"] == f"门口有人: {sensor['state']}℃"
        finally:
            client.delete(f"/api/automation/{automation_id}", headers=headers)

        missing = client.post("/api/webhook/unknown-hook", json={})
        assert missing.status_code == 200
        assert missing.json()["matched"] == 0


def test_webhook_accepts_plain_text_body():
    with TestClient(app) as client:
        response = client.post(
            f"/api/webhook/{HOOK_ID}",
            content="plain text",
            headers={"Content-Type": "text/plain"},
        )
        assert response.status_code == 200
        assert response.json()["matched"] == 0


def test_automation_status_includes_sun_times():
    with TestClient(app) as client:
        status = client.get("/api/automation/status")
        assert status.status_code == 200
        sun = status.json()["sun"]
        assert sun["sunrise"] is not None
        assert sun["sunset"] is not None
        assert sun["date"]
