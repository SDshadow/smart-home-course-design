import json

from fastapi.testclient import TestClient

from app.core.config import settings
from app.main import app


def _login(client: TestClient, username: str = "admin") -> dict[str, str]:
    password = {"admin": "admin123", "member": "member123", "guest": "guest123"}[username]
    response = client.post(
        "/api/auth/login", json={"username": username, "password": password}
    )
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def test_backup_export_contains_config_but_no_secrets():
    with TestClient(app) as client:
        assert client.get("/api/backup/export").status_code == 401

        guest = _login(client, "guest")
        assert client.get("/api/backup/export", headers=guest).status_code == 403

        admin = _login(client, "admin")
        response = client.get("/api/backup/export", headers=admin)
        assert response.status_code == 200, response.text
        payload = response.json()

        assert payload["version"] == 1
        assert payload["home"]["id"] >= 1
        assert payload["summary"]["rooms"] >= 4
        assert set(payload["tables"]) >= {
            "rooms",
            "furniture_types",
            "floorplans",
            "furniture",
            "devices",
            "scenes",
            "automations",
            "app_settings",
            "dashboard_layouts",
        }
        assert "users" not in payload["tables"]
        assert "api_tokens" not in payload["tables"]
        assert "audit_logs" not in payload["tables"]

        serialized = json.dumps(payload, ensure_ascii=False)
        assert "password_hash" not in serialized
        assert "admin123" not in serialized


def test_snapshot_create_list_restore_and_delete():
    with TestClient(app) as client:
        admin = _login(client)
        guest = _login(client, "guest")

        created = client.post(
            "/api/backup/snapshots", headers=admin, json={"label": "恢复前基线"}
        )
        assert created.status_code == 200, created.text
        snapshot = created.json()
        assert snapshot["label"] == "恢复前基线"
        assert snapshot["kind"] == "manual"
        assert snapshot["summary"]["devices"] >= 1

        listing = client.get("/api/backup/snapshots", headers=admin)
        assert listing.status_code == 200
        assert any(item["id"] == snapshot["id"] for item in listing.json()["items"])
        assert client.get("/api/backup/snapshots", headers=guest).status_code == 403

        probe = client.post(
            "/api/automation",
            headers=admin,
            json={
                "key": "backup_restore_probe",
                "name": "备份恢复探针",
                "trigger": {"platform": "time", "at": "23:58:00"},
                "conditions": [],
                "actions": [{"notification": "这条自动化应被恢复操作删除"}],
            },
        )
        assert probe.status_code == 200, probe.text

        restored = client.post(
            f"/api/backup/snapshots/{snapshot['id']}/restore", headers=admin
        )
        assert restored.status_code == 200, restored.text
        body = restored.json()
        assert body["ok"] is True
        assert body["snapshotId"] == snapshot["id"]
        assert body["restored"]["devices"] >= 1
        assert body["entities"] >= 1

        automations = client.get("/api/automation", headers=admin)
        assert automations.status_code == 200
        assert all(item["key"] != "backup_restore_probe" for item in automations.json())

        entities = client.get("/api/entities", headers=admin)
        assert entities.status_code == 200
        assert entities.json()["total"] >= 10

        removed = client.delete(
            f"/api/backup/snapshots/{snapshot['id']}", headers=admin
        )
        assert removed.status_code == 200
        assert removed.json()["id"] == snapshot["id"]
        remaining = client.get("/api/backup/snapshots", headers=admin).json()["items"]
        assert all(item["id"] != snapshot["id"] for item in remaining)


def test_restore_rejects_invalid_payload_and_snapshot_retention(monkeypatch):
    with TestClient(app) as client:
        admin = _login(client)

        invalid = client.post("/api/backup/restore", headers=admin, json={"data": {}})
        assert invalid.status_code == 422
        assert "version" in invalid.json()["detail"]

        # Start from a clean snapshot list, then keep only the two newest.
        for item in client.get("/api/backup/snapshots", headers=admin).json()["items"]:
            client.delete(f"/api/backup/snapshots/{item['id']}", headers=admin)

        monkeypatch.setattr(settings, "backup_snapshot_retention", 2)
        for label in ("快照-A", "快照-B", "快照-C"):
            response = client.post(
                "/api/backup/snapshots", headers=admin, json={"label": label}
            )
            assert response.status_code == 200, response.text

        items = client.get("/api/backup/snapshots", headers=admin).json()["items"]
        assert len(items) == 2
        assert {item["label"] for item in items} == {"快照-B", "快照-C"}

        payload = client.get("/api/backup/export", headers=admin).json()
        restored = client.post(
            "/api/backup/restore", headers=admin, json={"data": payload}
        )
        assert restored.status_code == 200, restored.text
        assert restored.json()["restored"]["scenes"] >= 3
