from fastapi.testclient import TestClient

from app.main import app


def _login(client: TestClient, username: str, password: str) -> str:
    response = client.post(
        "/api/auth/login", json={"username": username, "password": password}
    )
    assert response.status_code == 200, response.text
    return response.json()["access_token"]


def _headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def test_api_token_lifecycle_and_long_lived_auth():
    with TestClient(app) as client:
        jwt = _login(client, "admin", "admin123")

        created = client.post(
            "/api/auth/tokens",
            headers=_headers(jwt),
            json={"name": "Home Assistant 集成", "expiresInDays": 30},
        )
        assert created.status_code == 200, created.text
        payload = created.json()
        assert payload["token"].startswith("shp_")
        assert payload["prefix"] == payload["token"][:12]
        assert payload["status"] == "active"
        assert payload["expiresAt"]

        token_id = payload["id"]
        long_lived = payload["token"]

        # The long-lived token authenticates requests and inherits the admin role.
        me = client.get("/api/auth/me", headers=_headers(long_lived))
        assert me.status_code == 200
        assert me.json()["role"] == "admin"
        assert "control" in me.json()["permissions"]

        entities = client.get("/api/entities", headers=_headers(long_lived))
        assert entities.status_code == 200
        light = next(item for item in entities.json()["items"] if item["domain"] == "light")
        command = client.post(
            f"/api/entities/{light['entityId']}/commands",
            headers=_headers(long_lived),
            json={"service": "turn_on"},
        )
        assert command.status_code == 200

        listed = client.get("/api/auth/tokens", headers=_headers(jwt)).json()["items"]
        row = next(item for item in listed if item["id"] == token_id)
        assert row["name"] == "Home Assistant 集成"
        assert row["lastUsedAt"] is not None
        assert "token" not in row
        assert "tokenHash" not in row

        revoked = client.delete(f"/api/auth/tokens/{token_id}", headers=_headers(jwt))
        assert revoked.status_code == 200
        assert revoked.json()["status"] == "revoked"
        assert (
            client.get("/api/auth/me", headers=_headers(long_lived)).status_code == 401
        )

        listed = client.get("/api/auth/tokens", headers=_headers(jwt)).json()["items"]
        assert next(item for item in listed if item["id"] == token_id)["status"] == "revoked"


def test_api_tokens_are_scoped_to_owner_and_role():
    with TestClient(app) as client:
        admin_jwt = _login(client, "admin", "admin123")
        member_jwt = _login(client, "member", "member123")
        guest_jwt = _login(client, "guest", "guest123")

        admin_token = client.post(
            "/api/auth/tokens", headers=_headers(admin_jwt), json={"name": "admin-cli"}
        ).json()
        member_token = client.post(
            "/api/auth/tokens", headers=_headers(member_jwt), json={"name": "member-cli"}
        ).json()
        guest_token = client.post(
            "/api/auth/tokens", headers=_headers(guest_jwt), json={"name": "guest-reader"}
        ).json()

        member_list = client.get("/api/auth/tokens", headers=_headers(member_jwt)).json()
        assert [item["id"] for item in member_list["items"]] == [member_token["id"]]

        assert (
            client.delete(
                f"/api/auth/tokens/{admin_token['id']}", headers=_headers(member_jwt)
            ).status_code
            == 404
        )

        # A guest token can read but cannot control devices.
        assert (
            client.get("/api/entities", headers=_headers(guest_token["token"])).status_code
            == 200
        )
        light = next(
            item
            for item in client.get("/api/entities", headers=_headers(guest_token["token"])).json()[
                "items"
            ]
            if item["domain"] == "light"
        )
        assert (
            client.post(
                f"/api/entities/{light['entityId']}/commands",
                headers=_headers(guest_token["token"]),
                json={"service": "turn_on"},
            ).status_code
            == 403
        )

        assert client.get("/api/auth/tokens").status_code == 401
        assert (
            client.get("/api/auth/me", headers=_headers("shp_invalid_token")).status_code
            == 401
        )
        assert (
            client.post(
                "/api/auth/tokens", headers=_headers("shp_invalid_token"), json={"name": "x"}
            ).status_code
            == 401
        )
