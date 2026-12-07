import time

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


def test_automation_run_history_and_retry_status():
    with TestClient(app) as client:
        login = client.post(
            "/api/auth/login", json={"username": "admin", "password": "admin123"}
        )
        token = login.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}

        status = client.get("/api/automation/status")
        assert status.status_code == 200
        assert set(status.json()["retry"]) == {"enabled", "maxRetries", "delaySeconds"}

        automations = client.get("/api/automation", headers=headers).json()
        automation = next(item for item in automations if item["key"] == "evening_curtains")

        started = client.post(f"/api/automation/{automation['id']}/run", headers=headers)
        assert started.status_code == 200
        run_id = started.json()["runId"]

        detail = None
        for _ in range(60):
            detail = client.get(f"/api/automation/runs/{run_id}", headers=headers)
            assert detail.status_code == 200
            if detail.json()["status"] != "running":
                break
            time.sleep(0.05)
        assert detail is not None
        assert detail.json()["status"] in {"ok", "partial", "failed"}

        history = client.get(f"/api/automation/{automation['id']}/runs", headers=headers)
        assert history.status_code == 200
        assert any(item["id"] == run_id for item in history.json())


def test_notification_center_persists_and_marks_read():
    with TestClient(app) as client:
        login = client.post(
            "/api/auth/login", json={"username": "admin", "password": "admin123"}
        )
        token = login.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}

        created = client.post(
            "/api/automation",
            headers=headers,
            json={
                "key": "notify_center_test",
                "name": "通知中心测试",
                "description": "运行后写入持久化通知",
                "trigger": {"platform": "time", "at": "23:59:00"},
                "conditions": [],
                "actions": [{"notification": "通知中心已收到自动化消息", "title": "通知测试"}],
            },
        )
        assert created.status_code == 200
        automation_id = created.json()["id"]

        started = client.post(f"/api/automation/{automation_id}/run", headers=headers)
        assert started.status_code == 200
        run_id = started.json()["runId"]
        for _ in range(60):
            detail = client.get(f"/api/automation/runs/{run_id}", headers=headers).json()
            if detail["status"] != "running":
                break
            time.sleep(0.05)

        listing = client.get("/api/notifications", headers=headers)
        assert listing.status_code == 200
        payload = listing.json()
        assert payload["unread"] >= 1
        notification = next(
            item for item in payload["items"] if item["title"] == "通知测试"
        )
        assert notification["read"] is False
        assert notification["source"] == "automation"

        marked = client.post(
            f"/api/notifications/{notification['id']}/read", headers=headers
        )
        assert marked.status_code == 200
        assert marked.json()["read"] is True

        unread = client.get("/api/notifications?unread_only=true", headers=headers)
        assert all(item["id"] != notification["id"] for item in unread.json()["items"])

        read_all = client.post("/api/notifications/read-all", headers=headers)
        assert read_all.status_code == 200
        assert read_all.json()["unread"] == 0
        assert client.get("/api/notifications", headers=headers).json()["unread"] == 0


def test_audit_log_query_and_filters():
    with TestClient(app) as client:
        assert client.get("/api/audit").status_code == 401

        login = client.post(
            "/api/auth/login", json={"username": "admin", "password": "admin123"}
        )
        token = login.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}

        actions = client.get("/api/audit/actions", headers=headers)
        assert actions.status_code == 200
        assert "auth.login" in actions.json()["items"]

        listing = client.get("/api/audit?action=auth.login&hours=24", headers=headers)
        assert listing.status_code == 200
        payload = listing.json()
        assert payload["total"] >= 1
        entry = payload["items"][0]
        assert entry["actor"] == "admin"
        assert entry["action"] == "auth.login"
        assert entry["target"].startswith("user:")
        assert isinstance(entry["detail"], dict)
        assert entry["ts"]

        by_actor = client.get("/api/audit?actor=adm&hours=24", headers=headers)
        assert by_actor.status_code == 200
        assert by_actor.json()["total"] >= 1

        missing = client.get("/api/audit?actor=no-such-actor", headers=headers)
        assert missing.status_code == 200
        assert missing.json()["total"] == 0

        assert client.get("/api/audit?limit=500", headers=headers).status_code == 422


def test_dashboard_layout_persists_order_and_visibility():
    with TestClient(app) as client:
        login = client.post(
            "/api/auth/login", json={"username": "admin", "password": "admin123"}
        )
        token = login.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}

        initial = client.get("/api/dashboard/layout")
        assert initial.status_code == 200
        default = initial.json()["data"]
        assert [item["id"] for item in default["sections"]] == [
            "stats",
            "scenes",
            "areas",
            "automations",
        ]
        assert all(item["visible"] for item in default["sections"])

        saved = client.put(
            "/api/dashboard/layout",
            headers=headers,
            json={
                "data": {
                    "sections": [
                        {"id": "automations", "visible": False},
                        {"id": "scenes", "visible": True},
                        {"id": "unknown", "visible": True},
                        {"id": "stats", "visible": True},
                        {"id": "scenes", "visible": False},
                    ]
                }
            },
        )
        assert saved.status_code == 200
        sections = saved.json()["data"]["sections"]
        assert [item["id"] for item in sections] == [
            "automations",
            "scenes",
            "stats",
            "areas",
        ]
        assert sections[0]["visible"] is False
        assert sections[1]["visible"] is True
        assert saved.json()["updatedAt"]

        reloaded = client.get("/api/dashboard/layout").json()["data"]
        assert reloaded == saved.json()["data"]

        assert (
            client.put("/api/dashboard/layout", json={"data": {}}).status_code == 401
        )
