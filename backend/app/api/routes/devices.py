from typing import Any

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_home, require_permission
from app.api.schemas import CommandRequest
from app.api.serializers import iso, serialize_device, serialize_log
from app.control.commands import apply_command
from app.data.db import get_session
from app.data.models import Home, User
from app.data.repositories import (
    CommandRepository,
    DeviceRepository,
    EntityRepository,
    EnvRepository,
    FurnitureTypeRepository,
    RoomRepository,
)

router = APIRouter(prefix="/devices", tags=["devices"])


async def _context(session: AsyncSession, home_id: int):
    types = await FurnitureTypeRepository(session).map_by_keys()
    rooms = {room.id: room for room in await RoomRepository(session).list_by_home(home_id)}
    return types, rooms


@router.get("")
async def list_devices(
    room_id: int | None = Query(default=None),
    type_key: str | None = Query(default=None),
    home: Home = Depends(get_current_home),
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    types, rooms = await _context(session, home.id)
    devices = await DeviceRepository(session).list_by_home(home.id)
    if room_id is not None:
        devices = [device for device in devices if device.room_id == room_id]
    if type_key:
        devices = [device for device in devices if device.type_key == type_key]

    latest_env = await EnvRepository(session).latest_per_room(home.id)
    env_by_room = {
        sample.room_id: {
            "temperature": sample.temperature,
            "humidity": sample.humidity,
            "illuminance": sample.illuminance,
            "occupancy": sample.occupancy,
            "outdoorTemp": sample.outdoor_temp,
            "ts": iso(sample.ts),
        }
        for sample in latest_env
    }
    entity_rows = await EntityRepository(session).list_by_home(home.id)
    entities_by_device: dict[int, list] = {}
    for entity in entity_rows:
        entities_by_device.setdefault(entity.device_id, []).append(entity)

    return {
        "total": len(devices),
        "items": [
            serialize_device(device, types, rooms, entities_by_device.get(device.id))
            for device in devices
        ],
        "env": env_by_room,
    }


@router.post("/{device_id}/commands")
async def send_command(
    device_id: int,
    payload: CommandRequest,
    user: User = Depends(require_permission("control")),
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    command = await apply_command(
        session,
        device_id,
        payload.capability,
        payload.value,
        actor=user.username,
        request_id=payload.requestId,
        source="command",
        manual=True,
    )
    device = await DeviceRepository(session).get(device_id)
    return {
        "requestId": command.request_id,
        "status": command.status,
        "error": command.error,
        "retries": command.retries,
        "capability": command.capability,
        "value": command.value,
        "deviceId": device_id,
        "state": device.state if device else None,
    }


@router.get("/{device_id}/state-logs")
async def state_logs(
    device_id: int,
    limit: int = Query(default=100, ge=1, le=500),
    home: Home = Depends(get_current_home),
    session: AsyncSession = Depends(get_session),
) -> list[dict[str, Any]]:
    return [serialize_log(log) for log in await DeviceRepository(session).list_logs(device_id, limit)]


@router.get("/{device_id}/history")
async def capability_history(
    device_id: int,
    capability: str = Query(...),
    limit: int = Query(default=200, ge=1, le=1000),
    home: Home = Depends(get_current_home),
    session: AsyncSession = Depends(get_session),
) -> list[dict[str, Any]]:
    rows = await DeviceRepository(session).history(device_id, capability, limit)
    return [serialize_log(log) for log in reversed(rows)]


@router.get("/{device_id}/commands")
async def recent_commands(
    device_id: int,
    limit: int = Query(default=20, ge=1, le=100),
    home: Home = Depends(get_current_home),
    session: AsyncSession = Depends(get_session),
) -> list[dict[str, Any]]:
    rows = await CommandRepository(session).recent(device_id, limit)
    return [
        {
            "id": row.id,
            "requestId": row.request_id,
            "capability": row.capability,
            "value": row.value,
            "status": row.status,
            "retries": row.retries,
            "error": row.error,
            "createdAt": iso(row.created_at),
            "finishedAt": iso(row.finished_at),
        }
        for row in rows
    ]
