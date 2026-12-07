import asyncio

from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.data.discovery_import import EXTERNAL_TYPE_KEY, import_discovery_entity
from app.data.models import Base, Home
from app.data.repositories import DeviceRepository, EntityRepository
from app.device.discovery import (
    build_import,
    derive_state,
    parse_discovery_topic,
)
from app.device.mqtt_bridge import MqttBridge


def test_parse_discovery_topic_variants():
    short = parse_discovery_topic("homeassistant/sensor/esp32/temp/config")
    assert short is not None
    assert (short.domain, short.node_id, short.object_id) == ("sensor", "esp32", "temp")

    long = parse_discovery_topic("homeassistant/switch/gateway/relay-1/config")
    assert long is not None
    assert (long.domain, long.node_id, long.object_id) == ("switch", "gateway", "relay-1")

    assert parse_discovery_topic("homeassistant/light/smart_home/light_1/config") is None
    assert parse_discovery_topic("smarthome/light/light_1/config") is None
    assert parse_discovery_topic("homeassistant/sensor/esp32/temp/state") is None


def test_build_import_spec_from_discovery_payload():
    topic = parse_discovery_topic("homeassistant/sensor/esp32/temp/config")
    spec = build_import(
        topic,
        {
            "name": "阳台温度",
            "unique_id": "esp32_temp",
            "state_topic": "esp32/temp/state",
            "value_template": "{{ value_json.temperature }}",
            "availability_topic": "esp32/status",
            "payload_available": "up",
            "payload_not_available": "down",
            "unit_of_measurement": "°C",
            "device_class": "temperature",
            "state_class": "measurement",
            "device": {
                "identifiers": ["esp32-01"],
                "name": "ESP32 传感器",
                "manufacturer": "Espressif",
                "suggested_area": "客厅",
            },
        },
    )
    assert spec.entity_id == "sensor.ext_esp32_01_temp"
    assert spec.device_key == "ext_esp32_01"
    assert spec.device_name == "ESP32 传感器"
    assert spec.state_topic == "esp32/temp/state"
    assert spec.value_template == "{{ value_json.temperature }}"
    assert spec.availability_topic == "esp32/status"
    assert spec.payload_available == "up"
    assert spec.payload_not_available == "down"
    assert spec.unit == "°C"
    assert spec.device_class == "temperature"
    assert spec.unique_id == "esp32_temp"


def test_derive_state_supports_common_templates():
    assert derive_state("ON") == "on"
    assert derive_state("OFF") == "off"
    assert derive_state("23.5") == "23.5"
    assert derive_state('{"temperature": 21.8}', "{{ value_json.temperature }}") == "21.8"
    assert (
        derive_state(
            '{"state": "on"}',
            "{{ 'ON' if value_json.state == 'on' else 'OFF' }}",
        )
        == "on"
    )
    assert (
        derive_state(
            '{"state": "off"}',
            "{{ 'ON' if value_json.state == 'on' else 'OFF' }}",
        )
        == "off"
    )
    assert derive_state("", "{{ value_json.missing }}") == "unknown"


def test_bridge_discovery_routing_skips_own_topics():
    bridge = MqttBridge()
    assert bridge._handle_discovery("homeassistant/sensor/smart_home/light_1/config", "{}") is True
    assert bridge._handle_discovery("smarthome/light/light_1/config", "{}") is False
    assert bridge._handle_discovery("homeassistant/sensor/esp32/temp/config", "{}") is True
    assert bridge.imported_entities == 0


def test_import_creates_device_and_entity_idempotently(tmp_path):
    url = f"sqlite+aiosqlite:///{tmp_path / 'discovery.db'}"

    async def run() -> None:
        engine = create_async_engine(url)
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        Session = async_sessionmaker(engine, expire_on_commit=False)

        topic = parse_discovery_topic("homeassistant/sensor/esp32/temp/config")
        assert topic is not None
        spec = build_import(
            topic,
            {
                "name": "阳台温度",
                "unique_id": "esp32_temp",
                "state_topic": "esp32/temp/state",
                "value_template": "{{ value_json.temperature }}",
                "unit_of_measurement": "°C",
                "device": {"identifiers": ["esp32-01"], "name": "ESP32 传感器"},
            },
        )

        async with Session() as session:
            session.add(Home(name="测试家庭"))
            await session.flush()
            entity = await import_discovery_entity(session, spec)
            await session.commit()
            assert entity.entity_id == "sensor.ext_esp32_01_temp"
            assert entity.state == "unknown"
            assert entity.attributes["state_topic"] == "esp32/temp/state"
            device_id = entity.device_id

        # A retained config arriving again must not duplicate rows.
        async with Session() as session:
            await import_discovery_entity(session, spec)
            await session.commit()
            entity = await EntityRepository(session).get("sensor.ext_esp32_01_temp")
            assert entity is not None
            assert entity.device_id == device_id
            device = await DeviceRepository(session).get(device_id)
            assert device is not None
            assert device.type_key == EXTERNAL_TYPE_KEY
            assert device.name == "ESP32 传感器"
            assert device.object_id == "ext_esp32_01"

        await engine.dispose()

    asyncio.run(run())
