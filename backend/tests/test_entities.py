from types import SimpleNamespace

from app.control.entities import resolve_service_command
from app.data.models import Entity
from app.device.entity_model import build_entity_specs, entity_id_for


def _device(type_key: str, state: dict, object_id: str = "obj-1"):
    return SimpleNamespace(
        id=1,
        type_key=type_key,
        name="测试设备",
        object_id=object_id,
        state=state,
        online=True,
    )


def _entity(domain: str) -> Entity:
    return Entity(entity_id=f"{domain}.test", domain=domain, key=domain)


def test_light_entity_mapping_and_commands():
    device = _device("light", {"power": True, "brightness": 80, "color_temp": 4000})
    specs = build_entity_specs(device)
    assert specs[0]["domain"] == "light"
    assert specs[0]["state"] == "on"
    assert specs[0]["attributes"]["brightness_pct"] == 80
    assert entity_id_for(device, specs[0]) == "light.obj_1"

    entity = _entity("light")
    assert resolve_service_command(entity, "turn_off") == ("power", False)
    assert resolve_service_command(entity, "set_brightness", {"brightness_pct": 30}) == ("brightness", 30)
    assert resolve_service_command(entity, "set_brightness", {"brightness": 255}) == ("brightness", 100)


def test_climate_entity_mapping_and_commands():
    device = _device(
        "ac",
        {
            "power": True,
            "mode": "cool",
            "target_temp": 26,
            "fan_speed": "auto",
            "current_temp": 29.5,
            "indoor_humidity": 60,
        },
    )
    specs = build_entity_specs(device)
    assert {spec["domain"] for spec in specs} == {"climate", "sensor"}
    climate = next(spec for spec in specs if spec["domain"] == "climate")
    assert climate["state"] == "cool"
    assert climate["attributes"]["temperature"] == 26

    entity = _entity("climate")
    assert resolve_service_command(entity, "set_temperature", {"temperature": 24}) == ("target_temp", 24)
    assert resolve_service_command(entity, "set_hvac_mode", {"hvac_mode": "heat"}) == ("mode", "heat")
    assert resolve_service_command(entity, "turn_on") == ("power", True)


def test_cover_humidifier_media_and_switch_commands():
    cover = _entity("cover")
    assert resolve_service_command(cover, "open_cover") == ("opening", 100)
    assert resolve_service_command(cover, "set_cover_position", {"position": 45}) == ("opening", 45)

    humidifier = _entity("humidifier")
    assert resolve_service_command(humidifier, "set_humidity", {"humidity": 50}) == ("target_humidity", 50)
    assert resolve_service_command(humidifier, "set_mode", {"mode": "high"}) == ("fan_speed", "high")

    media = _entity("media_player")
    assert resolve_service_command(media, "volume_set", {"volume_level": 0.35}) == ("volume", 35)
    assert resolve_service_command(media, "select_source", {"source": "hdmi2"}) == ("input", "hdmi2")

    switch = _entity("switch")
    assert resolve_service_command(switch, "turn_on") == ("power", True)


def test_sensor_device_creates_multiple_entities():
    device = _device(
        "sensor",
        {"temperature": 26.5, "humidity": 55, "illuminance": 320, "occupancy": True},
        object_id="sensor-1",
    )
    specs = build_entity_specs(device)
    ids = {entity_id_for(device, spec) for spec in specs}
    assert ids == {
        "sensor.sensor_1_temperature",
        "sensor.sensor_1_humidity",
        "sensor.sensor_1_illuminance",
        "binary_sensor.sensor_1_occupancy",
    }
    assert next(spec for spec in specs if spec["key"] == "occupancy")["state"] == "on"
