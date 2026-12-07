from fastapi.testclient import TestClient

from app.core.permissions import ROLE_PERMISSIONS, permissions_for, role_has_permission
from app.main import app


PASSWORDS = {
    "admin": "admin123",
    "member": "member123",
    "guest": "guest123",
}


def _login(client: TestClient, username: str) -> dict[str, str]:
    response = client.post(
        "/api/auth/login",
        json={"username": username, "password": PASSWORDS[username]},
    )
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def test_permission_matrix_is_explicit_and_returned_by_me():
    assert permissions_for("admin") == ["admin", "control", "edit", "view"]
    assert permissions_for("member") == ["control", "edit", "view"]
    assert permissions_for("guest") == ["view"]
    assert permissions_for("unknown") == ["view"]
    assert role_has_permission("member", "edit") is True
    assert role_has_permission("guest", "control") is False
    assert set(ROLE_PERMISSIONS) == {"admin", "member", "guest"}

    with TestClient(app) as client:
        for username in PASSWORDS:
            me = client.get("/api/auth/me", headers=_login(client, username))
            assert me.status_code == 200
            body = me.json()
            assert body["role"] == username
            assert body["permissions"] == permissions_for(username)


def test_guest_is_read_only_for_control_and_edit_endpoints():
    with TestClient(app) as client:
        admin = _login(client, "admin")
        member = _login(client, "member")
        guest = _login(client, "guest")

        entities = client.get("/api/entities", headers=admin).json()["items"]
        light = next(item for item in entities if item["domain"] == "light")
        command = {"service": "turn_on"}

        assert (
            client.post(
                f"/api/entities/{light['entityId']}/commands",
                headers=guest,
                json=command,
            ).status_code
            == 403
        )
        assert (
            client.post(
                f"/api/entities/{light['entityId']}/commands",
                headers=member,
                json=command,
            ).status_code
            == 200
        )

        scenes = client.get("/api/scenes", headers=admin).json()
        scene_id = scenes[0]["id"]
        assert client.post(f"/api/scenes/{scene_id}/run", headers=guest).status_code == 403
        assert client.post(f"/api/scenes/{scene_id}/run", headers=member).status_code == 200

        layout = {
            "data": {
                "version": 1,
                "sections": [
                    {"id": "stats", "visible": True},
                    {"id": "scenes", "visible": True},
                    {"id": "areas", "visible": True},
                    {"id": "automations", "visible": True},
                ],
            }
        }
        assert client.put("/api/dashboard/layout", headers=guest, json=layout).status_code == 403
        assert client.put("/api/dashboard/layout", headers=member, json=layout).status_code == 200

        new_type = {
            "key": "permission_probe",
            "name": "权限测试类型",
            "category": "test",
        }
        assert (
            client.post("/api/furniture-types", headers=guest, json=new_type).status_code
            == 403
        )
        assert (
            client.post("/api/furniture-types", headers=member, json=new_type).status_code
            == 200
        )


def test_admin_only_audit_and_integration_actions():
    with TestClient(app) as client:
        admin = _login(client, "admin")
        member = _login(client, "member")
        guest = _login(client, "guest")

        for headers in (member, guest):
            assert client.get("/api/audit", headers=headers).status_code == 403
            assert (
                client.post("/api/integrations/mqtt/republish", headers=headers).status_code
                == 403
            )
            assert (
                client.post("/api/integrations/mqtt/reconnect", headers=headers).status_code
                == 403
            )

        assert client.get("/api/audit", headers=admin).status_code == 200
        assert client.get("/api/audit/actions", headers=admin).status_code == 200
        assert client.post("/api/integrations/mqtt/republish", headers=admin).status_code == 200
        assert client.post("/api/integrations/mqtt/reconnect", headers=admin).status_code == 200
