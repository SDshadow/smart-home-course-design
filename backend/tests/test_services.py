from fastapi.testclient import TestClient

from app.main import app


def _login(client: TestClient, username: str = "admin", password: str = "admin123") -> dict[str, str]:
    login = client.post("/api/auth/login", json={"username": username, "password": password})
    assert login.status_code == 200
    return {"Authorization": f"Bearer {login.json()['access_token']}"}


def _entities(client: TestClient, headers: dict[str, str]) -> list[dict]:
    response = client.get("/api/entities", headers=headers)
    assert response.status_code == 200
    return response.json()["items"]


def test_service_registry_exposes_domains_fields_and_selectors():
    with TestClient(app) as client:
        assert client.get("/api/services").status_code == 401
        headers = _login(client)

        response = client.get("/api/services", headers=headers)
        assert response.status_code == 200
        registry = {item["domain"]: item for item in response.json()}
        assert {"light", "switch", "climate", "cover", "humidifier", "media_player"} <= set(registry)

        light = registry["light"]
        assert light["name"] == "灯光"
        turn_on = light["services"]["turn_on"]
        assert turn_on["target"] == {"entity": {"domain": ["light"]}}

        brightness = light["services"]["set_brightness"]["fields"]["brightness_pct"]
        assert brightness["required"] is True
        assert brightness["selector"]["number"]["min"] == 0
        assert brightness["selector"]["number"]["max"] == 100

        climate = registry["climate"]["services"]
        assert climate["set_hvac_mode"]["fields"]["hvac_mode"]["selector"]["select"]["options"] == [
            "cool",
            "heat",
            "dry",
            "fan",
            "auto",
        ]


def test_service_call_with_entity_target_updates_state():
    with TestClient(app) as client:
        headers = _login(client)
        light = next(item for item in _entities(client, headers) if item["domain"] == "light")

        response = client.post(
            "/api/services/light/turn_on",
            headers=headers,
            json={"target": {"entity_id": light["entityId"]}},
        )
        assert response.status_code == 200
        body = response.json()
        assert body["domain"] == "light"
        assert body["service"] == "turn_on"
        assert body["success"] is True
        assert body["count"] == 1
        assert body["results"][0]["entityId"] == light["entityId"]
        assert body["results"][0]["status"] == "ok"
        assert body["changed"][0]["entity_id"] == light["entityId"]
        assert body["changed"][0]["state"] == "on"

        state = client.get(
            "/api/states", headers=headers, params={"entity_id": light["entityId"]}
        ).json()[0]
        assert state["state"] == "on"

        off = client.post(
            "/api/services/light/turn_off",
            headers=headers,
            json={"target": {"entity_id": light["entityId"]}},
        )
        assert off.status_code == 200
        assert off.json()["changed"][0]["state"] == "off"


def test_service_call_resolves_device_and_area_targets():
    with TestClient(app) as client:
        headers = _login(client)
        light = next(item for item in _entities(client, headers) if item["domain"] == "light")
        area_id = light["device"]["areaId"]
        device_id = light["device"]["id"]

        by_device = client.post(
            "/api/services/light/turn_on",
            headers=headers,
            json={"target": {"device_id": device_id}},
        )
        assert by_device.status_code == 200
        assert [item["entityId"] for item in by_device.json()["results"]] == [light["entityId"]]

        by_area = client.post(
            "/api/services/light/turn_off",
            headers=headers,
            json={"target": {"area_id": area_id}},
        )
        assert by_area.status_code == 200
        matched = {item["entityId"] for item in by_area.json()["results"]}
        assert light["entityId"] in matched
        assert all(entity_id.startswith("light.") for entity_id in matched)

        states = client.get(
            "/api/states", headers=headers, params={"entity_id": list(matched)}
        ).json()
        assert all(state["state"] == "off" for state in states)


def test_service_call_validates_service_target_and_domain():
    with TestClient(app) as client:
        headers = _login(client)
        entities = _entities(client, headers)
        light = next(item for item in entities if item["domain"] == "light")
        climate = next(item for item in entities if item["domain"] == "climate")

        unknown = client.post(
            "/api/services/light/does_not_exist",
            headers=headers,
            json={"target": {"entity_id": light["entityId"]}},
        )
        assert unknown.status_code == 404

        missing_target = client.post("/api/services/light/turn_on", headers=headers, json={})
        assert missing_target.status_code == 422

        mismatch = client.post(
            "/api/services/climate/turn_on",
            headers=headers,
            json={"target": {"entity_id": light["entityId"]}},
        )
        assert mismatch.status_code == 422
        assert "不能调用 climate 服务" in mismatch.json()["detail"]

        missing_entity = client.post(
            "/api/services/light/turn_on",
            headers=headers,
            json={"target": {"entity_id": "light.not_found"}},
        )
        assert missing_entity.status_code == 404

        missing_field = client.post(
            "/api/services/climate/set_temperature",
            headers=headers,
            json={"target": {"entity_id": climate["entityId"]}, "data": {}},
        )
        assert missing_field.status_code == 422


def test_service_call_requires_control_permission():
    with TestClient(app) as client:
        headers = _login(client, "guest", "guest123")
        entities = _entities(client, headers)
        light = next(item for item in entities if item["domain"] == "light")

        assert client.get("/api/services", headers=headers).status_code == 200
        denied = client.post(
            "/api/services/light/turn_on",
            headers=headers,
            json={"target": {"entity_id": light["entityId"]}},
        )
        assert denied.status_code == 403
