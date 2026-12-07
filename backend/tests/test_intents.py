from fastapi.testclient import TestClient

from app.main import app
from app.strategy.intents import INTENT_REGISTRY, resolve_intent
from app.strategy.nl import parse_intent


def test_intent_registry_exposes_home_assistant_names_and_services():
    with TestClient(app) as client:
        response = client.get("/api/nl/intents")
        assert response.status_code == 200, response.text
        items = response.json()["intents"]
        names = {item["name"] for item in items}
        assert {"HassTurnOn", "HassTurnOff", "HassSetTemperature", "HassSetBrightness"}.issubset(
            names
        )

        by_name = {item["name"]: item for item in items}
        assert by_name["HassTurnOn"]["service"] == "homeassistant.turn_on"
        assert by_name["HassTurnOff"]["service"] == "homeassistant.turn_off"
        assert by_name["HassSetTemperature"]["service"] == "climate.set_temperature"
        assert by_name["HassSetTemperature"]["valueKey"] == "temperature"


def test_keyword_parser_annotates_stable_hass_intents():
    turn_on = parse_intent("打开主卧灯")
    assert turn_on["hassIntent"]["name"] == "HassTurnOn"
    assert turn_on["hassIntent"]["domain"] == "light"
    assert turn_on["hassIntent"]["serviceData"] == {}
    assert turn_on["hassIntent"]["slots"]["room"] == "主卧"

    turn_off = parse_intent("关闭所有灯")
    assert turn_off["hassIntent"]["name"] == "HassTurnOff"
    assert turn_off["hassIntent"]["dangerous"] is True

    temperature = parse_intent("把客厅空调调到26度")
    assert temperature["hassIntent"]["name"] == "HassSetTemperature"
    assert temperature["hassIntent"]["domain"] == "climate"
    assert temperature["hassIntent"]["serviceData"] == {"temperature": 26}

    curtain = parse_intent("把客厅窗帘拉开")
    assert curtain["hassIntent"]["name"] == "HassSetPosition"
    assert curtain["hassIntent"]["serviceData"] == {"position": 100}


def test_resolve_intent_falls_back_and_maps_service_data():
    assert set(INTENT_REGISTRY) >= {
        "HassTurnOn",
        "HassTurnOff",
        "HassSetTemperature",
        "HassSetHumidity",
        "HassSetVolume",
        "HassSetFanSpeed",
        "HassSetPosition",
    }

    humidity = resolve_intent("target_humidity", 55, "dehumidifier", "客厅")
    assert humidity["name"] == "HassSetHumidity"
    assert humidity["service"] == "humidifier.set_humidity"
    assert humidity["serviceData"] == {"humidity": 55}
    assert humidity["domain"] == "humidifier"

    fallback = resolve_intent("power", True, "unknown-type", None)
    assert fallback["name"] == "HassTurnOn"
    assert fallback["domain"] is None
    assert fallback["slots"]["type"] == "unknown-type"
