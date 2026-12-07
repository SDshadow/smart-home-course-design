"""Persist external Home Assistant discovery imports.

One external HA device maps to one ``devices`` row (``type_key="external"``)
grouped by ``device.identifiers``; every discovery config adds/updates one
``entities`` row. Repeated config messages are idempotent, which is important
because HA discovery configs are retained and re-delivered after reconnect.
"""

from __future__ import annotations

from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.data.models import Device, Entity, utcnow
from app.data.repositories import (
    DeviceRepository,
    EntityRepository,
    HomeRepository,
    RoomRepository,
)
from app.device.discovery import ImportSpec

EXTERNAL_TYPE_KEY = "external"


def _attributes(spec: ImportSpec) -> dict[str, Any]:
    attributes: dict[str, Any] = {
        "friendly_name": spec.name,
        "source": "mqtt_discovery",
        "node_id": spec.node_id,
    }
    if spec.state_topic:
        attributes["state_topic"] = spec.state_topic
    if spec.value_template:
        attributes["value_template"] = spec.value_template
    if spec.availability_topic:
        attributes["availability_topic"] = spec.availability_topic
        attributes["payload_available"] = spec.payload_available
        attributes["payload_not_available"] = spec.payload_not_available
    if spec.payload_on != "ON" or spec.payload_off != "OFF":
        attributes["payload_on"] = spec.payload_on
        attributes["payload_off"] = spec.payload_off
    if spec.manufacturer:
        attributes["manufacturer"] = spec.manufacturer
    if spec.model:
        attributes["model"] = spec.model
    if spec.suggested_area:
        attributes["suggested_area"] = spec.suggested_area
    return attributes


async def import_discovery_entity(session: AsyncSession, spec: ImportSpec) -> Entity:
    """Create or update the device/entity described by one discovery config."""

    home = await HomeRepository(session).first()
    if home is None:
        raise RuntimeError("home is not initialised")

    rooms = RoomRepository(session)
    room = await rooms.get_by_name(home.id, spec.suggested_area) if spec.suggested_area else None

    devices = DeviceRepository(session)
    device = await devices.get_by_object(home.id, spec.device_key)
    device_state = {
        "source": "mqtt_discovery",
        "node_id": spec.node_id,
        "identifiers": spec.device_identifiers,
    }
    if spec.manufacturer:
        device_state["manufacturer"] = spec.manufacturer
    if spec.model:
        device_state["model"] = spec.model

    if device is None:
        device = Device(
            home_id=home.id,
            room_id=room.id if room else None,
            object_id=spec.device_key,
            type_key=EXTERNAL_TYPE_KEY,
            name=spec.device_name,
            online=True,
            state=device_state,
        )
        session.add(device)
        await session.flush()
    else:
        device.name = spec.device_name or device.name
        device.state = {**(device.state or {}), **device_state}
        device.reported_at = utcnow()
        if room is not None and device.room_id is None:
            device.room_id = room.id

    repo = EntityRepository(session)
    entity = await repo.get(spec.entity_id)
    attributes = _attributes(spec)
    now = utcnow()

    if entity is None:
        entity = Entity(
            device_id=device.id,
            entity_id=spec.entity_id,
            unique_id=spec.unique_id,
            name=spec.name,
            domain=spec.domain,
            key=spec.key,
            state="unknown",
            attributes=attributes,
            unit=spec.unit,
            device_class=spec.device_class,
            state_class=spec.state_class,
            available=True,
            last_changed=now,
            last_reported=now,
        )
        session.add(entity)
        await session.flush()
        await repo.add_log(entity, source="mqtt_discovery")
        return entity

    attributes_changed = entity.attributes != attributes
    entity.device_id = device.id
    entity.name = spec.name
    entity.domain = spec.domain
    entity.unique_id = spec.unique_id
    entity.unit = spec.unit
    entity.device_class = spec.device_class
    entity.state_class = spec.state_class
    entity.attributes = attributes
    entity.available = True
    if attributes_changed:
        entity.last_reported = now
    return entity
