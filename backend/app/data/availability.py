"""Device availability: heartbeat, offline timeout and reconnect state.

Only externally imported devices (``type_key="external"``) are subject to the
offline timeout. Simulated demo devices keep their existing behaviour so the
F1-F5 walkthrough is unaffected.
"""

from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.ws import manager
from app.data.db import SessionLocal
from app.data.discovery_import import EXTERNAL_TYPE_KEY
from app.data.models import Device, Entity, utcnow
from app.data.repositories import DeviceRepository, EntityRepository

logger = logging.getLogger(__name__)


def ensure_aware(value: datetime | None) -> datetime | None:
    if value is None:
        return None
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value


def is_stale(reported_at: datetime | None, timeout_s: float, now: datetime | None = None) -> bool:
    if reported_at is None:
        return True
    moment = ensure_aware(now) or utcnow()
    return ensure_aware(reported_at) < moment - timedelta(seconds=timeout_s)


def parse_availability(
    payload: str,
    payload_available: str = "online",
    payload_not_available: str = "offline",
) -> bool | None:
    """Interpret a device availability payload/LWT message."""

    text = (payload or "").strip()
    if not text:
        return None
    lowered = text.lower()
    if text == payload_available or lowered == payload_available.lower():
        return True
    if text == payload_not_available or lowered == payload_not_available.lower():
        return False
    # Common aliases used by devices that do not follow the discovery payloads.
    if lowered in {"online", "true", "1", "up", "connected"}:
        return True
    if lowered in {"offline", "false", "0", "down", "disconnected"}:
        return False
    return None


async def set_device_availability(
    session: AsyncSession,
    device: Device,
    online: bool,
    *,
    source: str = "mqtt",
    now: datetime | None = None,
) -> list[Entity]:
    """Update a device and all of its entities; log transitions once."""

    moment = now or utcnow()
    changed_entities: list[Entity] = []
    if device.online != online:
        device.online = online
        await DeviceRepository(session).add_log(
            device.id,
            "availability",
            "online" if online else "offline",
            source=source,
        )
    if online:
        device.reported_at = moment

    for entity in await EntityRepository(session).list_by_device(device.id):
        if entity.available != online:
            entity.available = online
            entity.last_reported = moment
            changed_entities.append(entity)
    return changed_entities


async def expire_stale_devices(
    session: AsyncSession,
    timeout_s: float,
    *,
    now: datetime | None = None,
) -> list[tuple[Device, list[Entity]]]:
    """Mark external devices offline when their heartbeat is too old."""

    moment = now or utcnow()
    rows = list(
        await session.scalars(
            select(Device).where(
                Device.type_key == EXTERNAL_TYPE_KEY,
                Device.online.is_(True),
            )
        )
    )
    expired: list[tuple[Device, list[Entity]]] = []
    for device in rows:
        if not is_stale(device.reported_at, timeout_s, moment):
            continue
        changed = await set_device_availability(
            session, device, False, source="timeout", now=moment
        )
        expired.append((device, changed))
    return expired


async def device_availability_loop() -> None:
    """Periodic sweep; imported devices without heartbeats go offline."""

    while True:
        try:
            async with SessionLocal() as session:
                expired = await expire_stale_devices(session, settings.device_offline_timeout_s)
                await session.commit()

            for device, entities in expired:
                from app.device.mqtt_bridge import mqtt_bridge

                for entity in entities:
                    mqtt_bridge.publish_availability(entity.entity_id, False)
                await manager.broadcast(
                    {
                        "type": "device.availability",
                        "deviceId": device.id,
                        "objectId": device.object_id,
                        "online": False,
                        "reason": "timeout",
                        "reportedAt": (
                            device.reported_at.isoformat() if device.reported_at else None
                        ),
                    }
                )
                logger.info("Device %s marked offline after heartbeat timeout", device.id)
        except asyncio.CancelledError:
            raise
        except Exception as exc:  # noqa: BLE001 - keep the sweep alive
            logger.warning("Availability sweep failed: %s", exc)
        await asyncio.sleep(settings.device_availability_check_s)
