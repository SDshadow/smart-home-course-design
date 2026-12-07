"""Import external Home Assistant MQTT discovery configs.

Pure functions only: topic parsing, discovery payload -> import spec and a
small subset of HA value templates used to turn state payloads into entity
states. Persistence lives in ``app.data.discovery_import``.

Supported discovery topics (``MQTT_DISCOVERY_PREFIX`` defaults to
``homeassistant``)::

    homeassistant/<domain>/<node_id>/config
    homeassistant/<domain>/<node_id>/<object_id>/config

Topics published by this project use the fixed node id ``smart_home`` and are
ignored so that our own entities are not re-imported.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from typing import Any

OWN_DISCOVERY_NODE = "smart_home"

_JSON_PATH_RE = re.compile(r"value_json((?:\.[A-Za-z0-9_]+)+)")
_COMPARE_RE = re.compile(
    r"value_json((?:\.[A-Za-z0-9_]+)+)\s*(==|!=)\s*['\"]([^'\"]*)['\"]"
)
_ON_OFF_TERNARY_RE = re.compile(
    r"['\"]ON['\"]\s+if\s+(.+?)\s+else\s+['\"]OFF['\"]", re.IGNORECASE | re.DOTALL
)
_PLACEHOLDER_RE = re.compile(r"\{\{.*?\}\}", re.DOTALL)

# Discovery keys that can carry the primary state for each domain.
_STATE_TOPIC_KEYS = (
    "state_topic",
    "mode_state_topic",
    "position_topic",
    "current_temperature_topic",
)


def slug(value: Any) -> str:
    text = re.sub(r"[^a-z0-9_]+", "_", str(value).lower()).strip("_")
    return text or "item"


@dataclass(frozen=True)
class DiscoveryTopic:
    domain: str
    node_id: str
    object_id: str | None = None


@dataclass(frozen=True)
class ImportSpec:
    """Everything needed to upsert one imported device + entity."""

    domain: str
    node_id: str
    object_id: str | None
    key: str
    entity_id: str
    unique_id: str
    name: str
    device_key: str
    device_name: str
    device_identifiers: list[str]
    manufacturer: str | None
    model: str | None
    suggested_area: str | None
    state_topic: str | None
    value_template: str | None
    availability_topic: str | None
    payload_available: str
    payload_not_available: str
    payload_on: str
    payload_off: str
    unit: str | None
    device_class: str | None
    state_class: str | None


def parse_discovery_topic(
    topic: str,
    prefix: str = "homeassistant",
    *,
    ignore_nodes: tuple[str, ...] = (OWN_DISCOVERY_NODE,),
) -> DiscoveryTopic | None:
    parts = (topic or "").strip("/").split("/")
    if len(parts) not in (4, 5) or parts[-1] != "config":
        return None
    if parts[0] != prefix.strip("/"):
        return None
    domain, node_id = parts[1], parts[2]
    if not domain or not node_id or node_id in ignore_nodes:
        return None
    object_id = parts[3] if len(parts) == 5 else None
    return DiscoveryTopic(domain=domain, node_id=node_id, object_id=object_id)


def _first_str(payload: dict[str, Any], *keys: str) -> str | None:
    for key in keys:
        value = payload.get(key)
        if isinstance(value, str) and value:
            return value
    return None


def _identifiers(device_info: dict[str, Any], node_id: str) -> list[str]:
    raw = device_info.get("identifiers")
    if isinstance(raw, str):
        return [raw]
    if isinstance(raw, (list, tuple, set)):
        return [str(item) for item in raw if item]
    return [node_id]


def _availability_topic(payload: dict[str, Any]) -> str | None:
    topic = _first_str(payload, "availability_topic")
    if topic:
        return topic
    availability = payload.get("availability")
    if isinstance(availability, list):
        for item in availability:
            if isinstance(item, dict) and item.get("topic"):
                return str(item["topic"])
    return None


def build_import(topic: DiscoveryTopic, payload: dict[str, Any]) -> ImportSpec:
    """Map a discovery payload to an import spec.

    Device grouping follows HA semantics: entities sharing the first
    ``device.identifiers`` value become one device. Without identifiers the
    discovery node id is used as the device identity.
    """

    device_info = payload.get("device")
    if not isinstance(device_info, dict):
        device_info = {}

    identifiers = _identifiers(device_info, topic.node_id)
    device_key = f"ext_{slug(identifiers[0])}"
    device_name = _first_str(device_info, "name") or topic.node_id

    raw_key = (
        topic.object_id
        or payload.get("object_id")
        or payload.get("unique_id")
        or payload.get("name")
        or topic.domain
    )
    key = f"{topic.domain}_{slug(raw_key)}"
    entity_id = f"{topic.domain}.{device_key}_{slug(raw_key)}"[:128]
    unique_id = str(payload.get("unique_id") or f"{device_key}_{key}")[:160]

    name = _first_str(payload, "name") or f"{device_name} {topic.domain}"

    return ImportSpec(
        domain=topic.domain,
        node_id=topic.node_id,
        object_id=topic.object_id,
        key=key,
        entity_id=entity_id,
        unique_id=unique_id,
        name=name,
        device_key=device_key,
        device_name=device_name,
        device_identifiers=identifiers,
        manufacturer=_first_str(device_info, "manufacturer"),
        model=_first_str(device_info, "model"),
        suggested_area=_first_str(device_info, "suggested_area"),
        state_topic=_first_str(payload, *_STATE_TOPIC_KEYS),
        value_template=_first_str(payload, "value_template"),
        availability_topic=_availability_topic(payload),
        payload_available=str(payload.get("payload_available") or "online"),
        payload_not_available=str(payload.get("payload_not_available") or "offline"),
        payload_on=str(payload.get("payload_on") or "ON"),
        payload_off=str(payload.get("payload_off") or "OFF"),
        unit=_first_str(payload, "unit_of_measurement"),
        device_class=_first_str(payload, "device_class"),
        state_class=_first_str(payload, "state_class"),
    )


def _json_path(data: Any, path: str) -> Any:
    current = data
    for part in path.strip(".").split("."):
        if isinstance(current, dict):
            current = current.get(part)
        elif isinstance(current, list) and part.isdigit():
            index = int(part)
            current = current[index] if index < len(current) else None
        else:
            return None
    return current


def _is_truthy(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return value != 0
    return str(value).strip().lower() in {"on", "true", "1", "open", "home", "yes"}


def _evaluate_on_off(template: str, data: Any) -> str | None:
    match = _ON_OFF_TERNARY_RE.search(template)
    if not match:
        return None
    condition = match.group(1).strip()
    compare = _COMPARE_RE.search(condition)
    if compare:
        left = _json_path(data, compare.group(1))
        equal = str(left) == compare.group(3)
        if compare.group(2) == "!=":
            equal = not equal
        return "on" if equal else "off"
    path = _JSON_PATH_RE.search(condition)
    if path:
        return "on" if _is_truthy(_json_path(data, path.group(1))) else "off"
    return None


def derive_state(
    raw: str,
    value_template: str | None = None,
    payload_on: str = "ON",
    payload_off: str = "OFF",
) -> str:
    """Convert an external state payload into an entity state string.

    Covers the common discovery templates:

    - ``{{ value_json.state }}`` / ``{{ value_json.attributes.x }}``
    - ``{{ 'ON' if value_json.state == 'on' else 'OFF' }}``
    - plain payloads (``ON`` / ``OFF`` / numbers)
    """

    text = (raw or "").strip()
    data: Any = None
    if text.startswith("{") or text.startswith("["):
        try:
            data = json.loads(text)
        except json.JSONDecodeError:
            data = None

    template = (value_template or "").strip()
    if template and data is not None:
        on_off = _evaluate_on_off(template, data)
        if on_off is not None:
            return on_off

    value: Any = text
    if template:
        path = _JSON_PATH_RE.search(template)
        if path and data is not None:
            value = _json_path(data, path.group(1))
        elif _PLACEHOLDER_RE.search(template) and "value_json" not in template:
            value = text

    if value is None:
        return "unknown"
    if isinstance(value, bool):
        return "on" if value else "off"
    if isinstance(value, (int, float)):
        return str(value)
    state = str(value).strip()
    if not state:
        return "unknown"
    if state == payload_on:
        return "on"
    if state == payload_off:
        return "off"
    lowered = state.lower()
    if lowered in {"on", "off"}:
        return lowered
    if lowered in {"true", "false"}:
        return "on" if lowered == "true" else "off"
    return state
