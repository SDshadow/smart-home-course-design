"""Persist HA-style entities derived from device state.

This module owns the device -> entity projection. It is intentionally kept in
the data layer because it only reads/writes models; the pure mapping lives in
``app.device.entity_model``.
"""

from datetime import datetime, timezone
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.ha_state import state_dict
from app.core.ws import manager
from app.data.models import Device, Entity, utcnow
from app.data.repositories import DeviceRepository, EntityRepository, HomeRepository
from app.device.entity_model import build_entity_specs, entity_id_for, unique_id_for


def _as_state(value: Any) -> str:
    if value is None:
        return "unknown"
    if isinstance(value, bool):
        return "on" if value else "off"
    return str(value)


async def sync_device_entities(
    session: AsyncSession,
    device: Device,
    *,
    source: str = "system",
) -> list[Entity]:
    """Create/update entities for one device and record state changes."""

    specs = build_entity_specs(device)
    if not specs:
        return []

    repo = EntityRepository(session)
    existing = {entity.key: entity for entity in await repo.list_by_device(device.id)}
    wanted_keys = {spec["key"] for spec in specs}
    changed: list[Entity] = []
    state_events: list[tuple[Entity, dict[str, Any] | None]] = []

    for spec in specs:
        state = _as_state(spec["state"])
        attributes = spec.get("attributes") or {}
        entity = existing.get(spec["key"])
        now = utcnow()

        if entity is None:
            entity = Entity(
                device_id=device.id,
                entity_id=entity_id_for(device, spec),
                unique_id=unique_id_for(device, spec),
                name=spec["name"],
                domain=spec["domain"],
                key=spec["key"],
                state=state,
                attributes=attributes,
                unit=spec.get("unit"),
                device_class=spec.get("device_class"),
                state_class=spec.get("state_class"),
                available=device.online,
                last_changed=now,
                last_reported=now,
            )
            session.add(entity)
            await session.flush()
            await repo.add_log(entity, source=source)
            changed.append(entity)
            state_events.append((entity, None))
            continue

        old_state = state_dict(entity)
        state_changed = entity.state != state
        attributes_changed = entity.attributes != attributes

        entity.name = spec["name"]
        entity.domain = spec["domain"]
        entity.unit = spec.get("unit")
        entity.device_class = spec.get("device_class")
        entity.state_class = spec.get("state_class")
        entity.attributes = attributes
        entity.available = device.online
        entity.last_reported = now

        if state_changed:
            entity.state = state
            entity.last_changed = now
            await repo.add_log(entity, source=source)
            state_events.append((entity, old_state))
        if state_changed or attributes_changed:
            changed.append(entity)

    stale = [entity for key, entity in existing.items() if key not in wanted_keys]
    for entity in stale:
        await session.delete(entity)

    await session.flush()

    for entity, old_state in state_events:
        await manager.broadcast_event(
            "state_changed",
            {
                "entity_id": entity.entity_id,
                "old_state": old_state,
                "new_state": state_dict(entity),
            },
        )

    return changed


async def sync_all_entities(session: AsyncSession) -> list[Entity]:
    changed: list[Entity] = []
    home = await HomeRepository(session).first()
    if home is None:
        return changed
    for device in await DeviceRepository(session).list_by_home(home.id):
        changed.extend(await sync_device_entities(session, device))
    return changed


async def entity_snapshot(session: AsyncSession, entity_id: str) -> dict[str, Any] | None:
    entity = await EntityRepository(session).get(entity_id)
    if entity is None:
        return None
    return {
        "entity_id": entity.entity_id,
        "state": entity.state,
        "attributes": entity.attributes,
        "last_changed": entity.last_changed.isoformat() if entity.last_changed else None,
        "last_reported": entity.last_reported.isoformat() if entity.last_reported else None,
    }
