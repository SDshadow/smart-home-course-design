"""Home Assistant style registry projections.

``GET /api/config/{areas,devices,entities}`` expose the existing
Area → Device → Entity model using HA registry field names, so the upcoming
registry pages can be built without touching the richer ``/api/entities``
payload used by current React pages.

The projections are read-only and derived from existing rows; no new tables.
Fields that the project does not model yet (floors, disabled/hidden state,
config entries) are returned as ``None`` / empty lists so clients can rely on
a stable HA-like shape.
"""

from __future__ import annotations

from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import ValidationError
from app.data.models import Device, Entity, FurnitureType, Room
from app.data.repositories import (
    DeviceRepository,
    EntityRepository,
    FurnitureTypeRepository,
    RoomRepository,
)

PLATFORM_DEMO = "demo"
PLATFORM_MQTT = "mqtt"

# Sensor entities that are primary readings of a sensor device keep
# ``entity_category=None``; telemetry attached to an actuator is diagnostic.
_SENSOR_DOMAINS = {"sensor", "binary_sensor"}
_PRIMARY_SENSOR_DEVICES = {"sensor", "external"}


def area_ref(room_id: int | None) -> str | None:
    return f"room_{room_id}" if room_id is not None else None


def parse_area_ref(value: str | int) -> int:
    """Accept ``room_3`` (registry format) or a raw integer id."""

    text = str(value).strip()
    if text.startswith("room_"):
        text = text[len("room_") :]
    try:
        return int(text)
    except ValueError as exc:
        raise ValidationError(f"无效的 area_id：{value!r}") from exc


def _platform(device: Device) -> str:
    return PLATFORM_MQTT if device.type_key == "external" else PLATFORM_DEMO


def serialize_area(room: Room) -> dict[str, Any]:
    area_id = area_ref(room.id)
    return {
        "id": area_id,
        "area_id": area_id,
        "name": room.name,
        "icon": room.icon,
        "floor_id": None,
        "aliases": [],
        "labels": [],
        "picture": None,
    }


def serialize_device(
    device: Device,
    type_row: FurnitureType | None,
    room: Room | None,
) -> dict[str, Any]:
    state = device.state or {}
    identifiers = []
    if device.object_id:
        identifiers.append([device.type_key, device.object_id])
    return {
        "id": str(device.id),
        "name": device.name,
        "name_by_user": None,
        "area_id": area_ref(device.room_id),
        "area_name": room.name if room else None,
        "platform": _platform(device),
        "type_key": device.type_key,
        "manufacturer": state.get("manufacturer"),
        "model": state.get("model") or (type_row.name if type_row else None),
        "model_id": device.type_key,
        "sw_version": state.get("sw_version"),
        "hw_version": state.get("hw_version"),
        "identifiers": identifiers,
        "connections": [],
        "via_device_id": None,
        "disabled_by": None,
        "hidden_by": None,
        "entry_type": "service" if device.type_key == "external" else None,
        "config_entries": [],
        "online": device.online,
        "object_id": device.object_id,
    }


def _entity_category(entity: Entity, device: Device | None) -> str | None:
    if entity.domain not in _SENSOR_DOMAINS:
        return None
    if device is None or device.type_key in _PRIMARY_SENSOR_DEVICES:
        return None
    return "diagnostic"


def serialize_registry_entity(
    entity: Entity,
    device: Device | None,
    room: Room | None,
) -> dict[str, Any]:
    return {
        "id": entity.entity_id,
        "entity_id": entity.entity_id,
        "unique_id": entity.unique_id,
        "name": entity.name,
        "original_name": entity.name,
        "domain": entity.domain,
        "key": entity.key,
        "platform": _platform(device) if device else entity.domain,
        "device_id": str(device.id) if device else None,
        "area_id": area_ref(device.room_id) if device else None,
        "area_name": room.name if room else None,
        "entity_category": _entity_category(entity, device),
        "disabled_by": None,
        "hidden_by": None,
        "unit_of_measurement": entity.unit,
        "device_class": entity.device_class,
        "original_device_class": entity.device_class,
        "state_class": entity.state_class,
        "available": entity.available,
    }


async def list_areas(session: AsyncSession, home_id: int) -> list[dict[str, Any]]:
    rooms = await RoomRepository(session).list_by_home(home_id)
    return [serialize_area(room) for room in rooms]


async def list_devices(
    session: AsyncSession,
    home_id: int,
    *,
    area_id: str | int | None = None,
    platform: str | None = None,
) -> list[dict[str, Any]]:
    rooms = {room.id: room for room in await RoomRepository(session).list_by_home(home_id)}
    types = await FurnitureTypeRepository(session).map_by_keys()
    wanted_area = parse_area_ref(area_id) if area_id is not None else None

    items = []
    for device in await DeviceRepository(session).list_by_home(home_id):
        if wanted_area is not None and device.room_id != wanted_area:
            continue
        if platform and _platform(device) != platform:
            continue
        items.append(
            serialize_device(device, types.get(device.type_key), rooms.get(device.room_id or -1))
        )
    return items


async def list_registry_entities(
    session: AsyncSession,
    home_id: int,
    *,
    domain: str | None = None,
    area_id: str | int | None = None,
    device_id: str | int | None = None,
    platform: str | None = None,
) -> list[dict[str, Any]]:
    rooms = {room.id: room for room in await RoomRepository(session).list_by_home(home_id)}
    devices = {device.id: device for device in await DeviceRepository(session).list_by_home(home_id)}
    wanted_area = parse_area_ref(area_id) if area_id is not None else None
    wanted_device: int | None = None
    if device_id is not None:
        try:
            wanted_device = int(device_id)
        except (TypeError, ValueError) as exc:
            raise ValidationError(f"无效的 device_id：{device_id!r}") from exc

    items = []
    for entity in await EntityRepository(session).list_by_home(
        home_id, domain=domain, area_id=wanted_area, device_id=wanted_device
    ):
        device = devices.get(entity.device_id)
        if platform and (device is None or _platform(device) != platform):
            continue
        items.append(
            serialize_registry_entity(
                entity, device, rooms.get(device.room_id) if device and device.room_id else None
            )
        )
    return items
