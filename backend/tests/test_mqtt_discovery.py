from types import SimpleNamespace

from app.data.models import Entity
from app.device.mqtt_bridge import MqttBridge


def _entity(domain: str, **kwargs):
    return Entity(
        entity_id=kwargs.pop("entity_id", f"{domain}.obj_1"),
        unique_id=kwargs.pop("unique_id", f"obj_1_{domain}"),
        name=kwargs.pop("name", "测试实体"),
        domain=domain,
        key=domain,
        unit=kwargs.pop("unit", None),
        device_class=kwargs.pop("device_class", None),
        state_class=kwargs.pop("state_class", None),
        **kwargs,
    )


def _device():
    return SimpleNamespace(id=1, name="客厅设备", type_key="light", room_id=1)


def test_light_discovery_payload():
    bridge = MqttBridge()
    payload = bridge._ha_discovery_payload(_entity("light"), _device(), "智能灯", "客厅")
    assert payload["schema"] == "json"
    assert payload["brightness"] is True
    assert payload["command_topic"].endswith("/light.obj_1/set")
    assert payload["device"]["suggested_area"] == "客厅"
    topics = {item["topic"] for item in payload["availability"]}
    assert any(topic.endswith("/light.obj_1/availability") for topic in topics)
    assert any(topic.endswith("/bridge/availability") for topic in topics)
    assert payload["availability_mode"] == "all"


def test_sensor_discovery_uses_value_template():
    entity = _entity("sensor", unit="°C", device_class="temperature", state_class="measurement")
    payload = MqttBridge()._ha_discovery_payload(entity, _device(), "温度", "客厅")
    assert payload["unit_of_measurement"] == "°C"
    assert payload["value_template"] == "{{ value_json.state }}"
    assert payload["device_class"] == "temperature"


def test_climate_discovery_uses_split_topics():
    payload = MqttBridge()._ha_discovery_payload(_entity("climate"), _device(), "空调", "客厅")
    assert payload["mode_command_topic"].endswith("/mode_set")
    assert payload["temperature_command_topic"].endswith("/temperature_set")
    assert payload["current_temperature_topic"].endswith("/current_temperature")
    assert "off" in payload["modes"]


def test_cover_and_media_discovery():
    cover = MqttBridge()._ha_discovery_payload(_entity("cover"), _device(), "窗帘", "客厅")
    assert cover["set_position_topic"].endswith("/set_position")
    assert cover["position_template"]

    media = MqttBridge()._ha_discovery_payload(_entity("media_player"), _device(), "电视", "客厅")
    assert media["volume_command_topic"].endswith("/volume_set")
    assert media["source_command_topic"].endswith("/source_set")
