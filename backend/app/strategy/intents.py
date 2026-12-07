"""Home Assistant style intent registry.

The natural-language parser still targets devices/capabilities, but every parsed
command is annotated with a stable HA-style intent name. Keeping the registry in
one place makes it reusable by the dialog API (H6.2) and by external clients
that want to inspect supported intents without guessing service names.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

TYPE_DOMAINS = {
    "ac": "climate",
    "light": "light",
    "curtain": "cover",
    "dehumidifier": "humidifier",
    "humidifier": "humidifier",
    "tv": "media_player",
    "socket": "switch",
    "sensor": "sensor",
}


@dataclass(frozen=True)
class IntentDefinition:
    name: str
    description: str
    service: str
    domains: tuple[str, ...]
    value_key: str | None = None
    dangerous: bool = False


INTENT_REGISTRY: dict[str, IntentDefinition] = {
    "HassTurnOn": IntentDefinition(
        name="HassTurnOn",
        description="打开设备或实体",
        service="homeassistant.turn_on",
        domains=("light", "switch", "climate", "humidifier", "media_player", "cover"),
    ),
    "HassTurnOff": IntentDefinition(
        name="HassTurnOff",
        description="关闭设备或实体",
        service="homeassistant.turn_off",
        domains=("light", "switch", "climate", "humidifier", "media_player", "cover"),
    ),
    "HassToggle": IntentDefinition(
        name="HassToggle",
        description="切换设备开关状态",
        service="homeassistant.toggle",
        domains=("light", "switch", "climate", "humidifier", "media_player"),
    ),
    "HassSetTemperature": IntentDefinition(
        name="HassSetTemperature",
        description="设置目标温度",
        service="climate.set_temperature",
        domains=("climate",),
        value_key="temperature",
    ),
    "HassSetBrightness": IntentDefinition(
        name="HassSetBrightness",
        description="设置灯光亮度",
        service="light.turn_on",
        domains=("light",),
        value_key="brightness_pct",
    ),
    "HassSetColorTemperature": IntentDefinition(
        name="HassSetColorTemperature",
        description="设置灯光色温",
        service="light.turn_on",
        domains=("light",),
        value_key="color_temp_kelvin",
    ),
    "HassSetHumidity": IntentDefinition(
        name="HassSetHumidity",
        description="设置目标湿度",
        service="humidifier.set_humidity",
        domains=("humidifier",),
        value_key="humidity",
    ),
    "HassSetFanSpeed": IntentDefinition(
        name="HassSetFanSpeed",
        description="设置风速或风扇模式",
        service="climate.set_fan_mode",
        domains=("climate", "fan"),
        value_key="fan_mode",
    ),
    "HassSetVolume": IntentDefinition(
        name="HassSetVolume",
        description="设置媒体音量",
        service="media_player.volume_set",
        domains=("media_player",),
        value_key="volume_level",
    ),
    "HassSetPosition": IntentDefinition(
        name="HassSetPosition",
        description="设置窗帘开合位置",
        service="cover.set_cover_position",
        domains=("cover",),
        value_key="position",
    ),
    "HassGetState": IntentDefinition(
        name="HassGetState",
        description="查询实体或设备状态",
        service="homeassistant.get_state",
        domains=("light", "switch", "climate", "humidifier", "media_player", "cover", "sensor"),
    ),
}

CAPABILITY_INTENTS: dict[str, str] = {
    "target_temp": "HassSetTemperature",
    "brightness": "HassSetBrightness",
    "color_temp": "HassSetColorTemperature",
    "target_humidity": "HassSetHumidity",
    "fan_speed": "HassSetFanSpeed",
    "volume": "HassSetVolume",
    "opening": "HassSetPosition",
}

# Legacy capability values are 0-100 for volume/brightness/position while Home
# Assistant expects different units for some services; the registry exposes the
# raw value plus the target service data key so callers can convert explicitly.
SERVICE_DATA_KEYS = {
    "HassSetTemperature": "temperature",
    "HassSetBrightness": "brightness_pct",
    "HassSetColorTemperature": "color_temp_kelvin",
    "HassSetHumidity": "humidity",
    "HassSetFanSpeed": "fan_mode",
    "HassSetVolume": "volume_level",
    "HassSetPosition": "position",
}


def list_intents() -> list[dict[str, Any]]:
    return [
        {
            "name": definition.name,
            "description": definition.description,
            "service": definition.service,
            "domains": list(definition.domains),
            "valueKey": definition.value_key,
            "dangerous": definition.dangerous,
        }
        for definition in INTENT_REGISTRY.values()
    ]


def resolve_intent(
    capability: str,
    value: Any,
    type_key: str | None = None,
    room: str | None = None,
) -> dict[str, Any]:
    """Map a parsed capability/value pair to a stable HA intent descriptor."""

    if capability == "power":
        name = "HassTurnOn" if bool(value) else "HassTurnOff"
    else:
        name = CAPABILITY_INTENTS.get(capability, "HassToggle")

    definition = INTENT_REGISTRY[name]
    domain = TYPE_DOMAINS.get(type_key or "")
    value_key = SERVICE_DATA_KEYS.get(name, definition.value_key)
    service_data = {} if value_key is None else {value_key: value}

    return {
        "name": definition.name,
        "description": definition.description,
        "service": definition.service,
        "domain": domain,
        "domains": list(definition.domains),
        "valueKey": value_key,
        "dangerous": definition.dangerous,
        "serviceData": service_data,
        "slots": {
            "room": room,
            "type": type_key,
            "capability": capability,
            "value": value,
        },
    }
