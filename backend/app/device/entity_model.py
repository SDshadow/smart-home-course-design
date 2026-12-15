"""Entity model: turn a device's capability state into HA-style entities.

Pure functions only. Persistence lives in ``app.data.entities``.
"""

import re
from typing import Any


def _on_off(value: Any) -> str:
    return "on" if value else "off"


def _point_text(value: Any) -> str | None:
    if isinstance(value, dict):
        x, y = value.get("x"), value.get("y")
        if x is None or y is None:
            return None
        return f"({x}, {y})"
    return None


def _slug(device: Any) -> str:
    raw = device.object_id or f"device_{device.id}"
    slug = re.sub(r"[^a-z0-9_]+", "_", str(raw).lower()).strip("_")
    return slug or f"device_{device.id}"


def entity_id_for(device: Any, spec: dict[str, Any]) -> str:
    base = _slug(device)
    if spec["key"] in {"climate", "light", "cover", "humidifier", "media_player", "switch", "vacuum"}:
        return f"{spec['domain']}.{base}"
    return f"{spec['domain']}.{base}_{spec['key']}"


def unique_id_for(device: Any, spec: dict[str, Any]) -> str:
    return f"{device.type_key}_{_slug(device)}_{spec['key']}"


def build_entity_specs(device: Any) -> list[dict[str, Any]]:
    state: dict[str, Any] = device.state or {}
    type_key = device.type_key
    specs: list[dict[str, Any]] = []

    if type_key == "ac":
        specs.append(
            {
                "key": "climate",
                "domain": "climate",
                "name": device.name,
                "state": "off" if not state.get("power") else state.get("mode", "cool"),
                "attributes": {
                    "current_temperature": state.get("current_temp"),
                    "temperature": state.get("target_temp"),
                    "fan_mode": state.get("fan_speed"),
                    "hvac_mode": state.get("mode"),
                    "humidity": state.get("indoor_humidity"),
                    "friendly_name": device.name,
                },
                "unit": None,
                "device_class": None,
                "state_class": None,
            }
        )
        specs.append(
            {
                "key": "current_temp",
                "domain": "sensor",
                "name": f"{device.name} 室内温度",
                "state": state.get("current_temp", "unknown"),
                "attributes": {"friendly_name": f"{device.name} 室内温度"},
                "unit": "°C",
                "device_class": "temperature",
                "state_class": "measurement",
            }
        )
        specs.append(
            {
                "key": "humidity",
                "domain": "sensor",
                "name": f"{device.name} 室内湿度",
                "state": state.get("indoor_humidity", "unknown"),
                "attributes": {"friendly_name": f"{device.name} 室内湿度"},
                "unit": "%",
                "device_class": "humidity",
                "state_class": "measurement",
            }
        )

    elif type_key == "light":
        brightness = int(state.get("brightness") or 0)
        specs.append(
            {
                "key": "light",
                "domain": "light",
                "name": device.name,
                "state": _on_off(state.get("power")),
                "attributes": {
                    "brightness": round(brightness * 2.55),
                    "brightness_pct": brightness,
                    "color_temp_kelvin": state.get("color_temp"),
                    "friendly_name": device.name,
                },
                "unit": None,
                "device_class": None,
                "state_class": None,
            }
        )

    elif type_key == "curtain":
        opening = int(state.get("opening") or 0)
        cover_state = "closed" if opening <= 0 else "open"
        specs.append(
            {
                "key": "cover",
                "domain": "cover",
                "name": device.name,
                "state": cover_state,
                "attributes": {
                    "current_position": opening,
                    "friendly_name": device.name,
                },
                "unit": None,
                "device_class": "curtain",
                "state_class": None,
            }
        )

    elif type_key == "dehumidifier":
        specs.append(
            {
                "key": "humidifier",
                "domain": "humidifier",
                "name": device.name,
                "state": _on_off(state.get("power")),
                "attributes": {
                    "target_humidity": state.get("target_humidity"),
                    "current_humidity": state.get("current_humidity"),
                    "mode": state.get("fan_speed"),
                    "friendly_name": device.name,
                },
                "unit": None,
                "device_class": "dehumidifier",
                "state_class": None,
            }
        )
        specs.append(
            {
                "key": "humidity",
                "domain": "sensor",
                "name": f"{device.name} 当前湿度",
                "state": state.get("current_humidity", "unknown"),
                "attributes": {"friendly_name": f"{device.name} 当前湿度"},
                "unit": "%",
                "device_class": "humidity",
                "state_class": "measurement",
            }
        )

    elif type_key == "tv":
        specs.append(
            {
                "key": "media_player",
                "domain": "media_player",
                "name": device.name,
                "state": _on_off(state.get("power")),
                "attributes": {
                    "volume_level": round((int(state.get("volume") or 0)) / 100, 2),
                    "source": state.get("input"),
                    "source_list": ["hdmi1", "hdmi2", "cast"],
                    "friendly_name": device.name,
                },
                "unit": None,
                "device_class": "tv",
                "state_class": None,
            }
        )

    elif type_key == "socket":
        specs.append(
            {
                "key": "switch",
                "domain": "switch",
                "name": device.name,
                "state": _on_off(state.get("power")),
                "attributes": {
                    "power_w": state.get("power_w"),
                    "friendly_name": device.name,
                },
                "unit": None,
                "device_class": "outlet",
                "state_class": None,
            }
        )

    elif type_key == "sensor":
        specs.extend(
            [
                {
                    "key": "temperature",
                    "domain": "sensor",
                    "name": f"{device.name} 温度",
                    "state": state.get("temperature", "unknown"),
                    "attributes": {"friendly_name": f"{device.name} 温度"},
                    "unit": "°C",
                    "device_class": "temperature",
                    "state_class": "measurement",
                },
                {
                    "key": "humidity",
                    "domain": "sensor",
                    "name": f"{device.name} 湿度",
                    "state": state.get("humidity", "unknown"),
                    "attributes": {"friendly_name": f"{device.name} 湿度"},
                    "unit": "%",
                    "device_class": "humidity",
                    "state_class": "measurement",
                },
                {
                    "key": "illuminance",
                    "domain": "sensor",
                    "name": f"{device.name} 光照",
                    "state": state.get("illuminance", "unknown"),
                    "attributes": {"friendly_name": f"{device.name} 光照"},
                    "unit": "lx",
                    "device_class": "illuminance",
                    "state_class": "measurement",
                },
                {
                    "key": "occupancy",
                    "domain": "binary_sensor",
                    "name": f"{device.name} 人体存在",
                    "state": _on_off(state.get("occupancy")),
                    "attributes": {"friendly_name": f"{device.name} 人体存在"},
                    "unit": None,
                    "device_class": "occupancy",
                    "state_class": None,
                },
            ]
        )

    elif type_key == "vacuum":
        specs.append(
            {
                "key": "vacuum",
                "domain": "vacuum",
                "name": device.name,
                "state": state.get("status", "idle"),
                "attributes": {
                    "friendly_name": device.name,
                    "status_label": state.get("statusLabel"),
                    "battery": state.get("battery"),
                    "coverage": state.get("coverage"),
                    "cleaned_area_m2": state.get("cleanedAreaM2"),
                    "total_area_m2": state.get("totalAreaM2"),
                    "distance_m": state.get("distanceM"),
                    "duration_s": state.get("durationS"),
                    "progress": state.get("progress"),
                    "position": _point_text(state.get("position")),
                    "dock": _point_text(state.get("dock")),
                    "living_room": state.get("livingRoom"),
                },
                "unit": None,
                "device_class": None,
                "state_class": None,
            }
        )

    return specs
