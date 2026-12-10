from fastapi.testclient import TestClient

from app.main import app

AREA_KEYS = {"id", "area_id", "name", "icon", "floor_id", "aliases", "labels", "picture"}
DEVICE_KEYS = {
    "id",
    "name",
    "area_id",
    "platform",
    "model",
    "model_id",
    "identifiers",
    "disabled_by",
    "hidden_by",
}
ENTITY_KEYS = {
    "id",
    "entity_id",
    "unique_id",
    "name",
    "platform",
    "device_id",
    "area_id",
    "entity_category",
    "disabled_by",
    "hidden_by",
}


def _login(client: TestClient, username: str = "admin", password: str = "admin123") -> dict[str, str]:
    login = client.post("/api/auth/login", json={"username": username, "password": password})
    assert login.status_code == 200
    return {"Authorization": f"Bearer {login.json()['access_token']}"}


def test_config_registry_requires_login():
    with TestClient(app) as client:
        for path in ("/api/config/areas", "/api/config/devices", "/api/config/entities"):
            assert client.get(path).status_code == 401

        headers = _login(client)
        for path in ("/api/config/areas", "/api/config/devices", "/api/config/entities"):
            assert client.get(path, headers=headers).status_code == 200


def test_config_areas_returns_ha_area_fields():
    with TestClient(app) as client:
        headers = _login(client)
        areas = client.get("/api/config/areas", headers=headers).json()
        assert len(areas) == 14
        assert {area["name"] for area in areas} == {
            "玄关",
            "客厅",
            "餐厅",
            "厨房",
            "书房",
            "储物间",
            "阳台",
            "主卧",
            "衣帽间",
            "主卫",
            "次卧1",
            "次卧2",
            "公卫",
            "走廊",
        }
        for area in areas:
            assert AREA_KEYS <= set(area)
            assert area["area_id"] == area["id"]
            assert area["area_id"].startswith("room_")
            assert area["floor_id"] is None
            assert area["aliases"] == []
            assert area["labels"] == []


def test_config_devices_links_area_and_platform():
    with TestClient(app) as client:
        headers = _login(client)
        areas = {area["area_id"] for area in client.get("/api/config/areas", headers=headers).json()}
        devices = client.get("/api/config/devices", headers=headers).json()
        assert len(devices) >= 6
        for device in devices:
            assert DEVICE_KEYS <= set(device)
            assert device["id"].isdigit()
            assert device["area_id"] in areas
            assert device["platform"] == "demo"
            assert device["disabled_by"] is None
            assert device["hidden_by"] is None
            if device["object_id"]:
                assert [device["type_key"], device["object_id"]] in device["identifiers"]

        light = next(device for device in devices if device["type_key"] == "light")
        assert light["model"] == "智能灯"
        assert light["model_id"] == "light"


def test_config_entities_exposes_registry_fields_and_categories():
    with TestClient(app) as client:
        headers = _login(client)
        devices = {device["id"]: device for device in client.get("/api/config/devices", headers=headers).json()}
        entities = client.get("/api/config/entities", headers=headers).json()
        assert len(entities) >= 10
        for entity in entities:
            assert ENTITY_KEYS <= set(entity)
            assert entity["entity_id"].startswith(f"{entity['domain']}.")
            assert entity["unique_id"]
            assert entity["device_id"] in devices
            assert entity["area_id"] == devices[entity["device_id"]]["area_id"]
            assert entity["platform"] == "demo"
            assert entity["disabled_by"] is None
            assert entity["hidden_by"] is None

        light = next(entity for entity in entities if entity["entity_id"] == "light.light_1")
        assert light["entity_category"] is None
        assert light["name"] == "客厅主灯"

        ac_temp = next(
            entity for entity in entities if entity["entity_id"] == "sensor.ac_1_current_temp"
        )
        assert ac_temp["entity_category"] == "diagnostic"

        sensor_temp = next(
            entity for entity in entities if entity["entity_id"] == "sensor.sensor_1_temperature"
        )
        assert sensor_temp["entity_category"] is None


def test_config_registry_filters():
    with TestClient(app) as client:
        headers = _login(client)
        devices = client.get("/api/config/devices", headers=headers).json()
        light = next(device for device in devices if device["type_key"] == "light")

        by_area = client.get(
            "/api/config/devices", headers=headers, params={"area_id": light["area_id"]}
        ).json()
        assert by_area
        assert all(device["area_id"] == light["area_id"] for device in by_area)

        lights = client.get(
            "/api/config/entities", headers=headers, params={"domain": "light"}
        ).json()
        assert lights
        assert all(entity["domain"] == "light" for entity in lights)

        by_device = client.get(
            "/api/config/entities", headers=headers, params={"device_id": light["id"]}
        ).json()
        assert by_device
        assert all(entity["device_id"] == light["id"] for entity in by_device)

        by_platform = client.get(
            "/api/config/entities", headers=headers, params={"platform": "demo"}
        ).json()
        assert len(by_platform) == len(client.get("/api/config/entities", headers=headers).json())
        assert (
            client.get(
                "/api/config/entities", headers=headers, params={"platform": "mqtt"}
            ).json()
            == []
        )

        invalid = client.get(
            "/api/config/devices", headers=headers, params={"area_id": "not-an-area"}
        )
        assert invalid.status_code == 422


def test_config_registry_is_readable_by_guest():
    with TestClient(app) as client:
        headers = _login(client, "guest", "guest123")
        assert client.get("/api/config/areas", headers=headers).status_code == 200
        assert client.get("/api/config/devices", headers=headers).status_code == 200
        assert client.get("/api/config/entities", headers=headers).status_code == 200
