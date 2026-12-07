from typing import Any

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_home, get_current_user
from app.api.schemas import EntityCommandRequest
from app.api.serializers import iso, serialize_entity
from app.control.entities import EntityService
from app.data.db import get_session
from app.data.models import Home, User
from app.data.repositories import DeviceRepository, FurnitureTypeRepository, RoomRepository

router = APIRouter(prefix="/entities", tags=["entities"])


async def _context(session: AsyncSession, home_id: int):
    types = await FurnitureTypeRepository(session).map_by_keys()
    rooms = {room.id: room for room in await RoomRepository(session).list_by_home(home_id)}
    devices = {device.id: device for device in await DeviceRepository(session).list_by_home(home_id)}
    return types, rooms, devices


@router.get("")
async def list_entities(
    domain: str | None = Query(default=None),
    area_id: int | None = Query(default=None),
    device_id: int | None = Query(default=None),
    q: str | None = Query(default=None),
    home: Home = Depends(get_current_home),
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    service = EntityService(session)
    entities = await service.list(
        home.id, domain=domain, area_id=area_id, device_id=device_id, keyword=q
    )
    types, rooms, devices = await _context(session, home.id)
    items = []
    for entity in entities:
        device = devices.get(entity.device_id)
        type_row = types.get(device.type_key) if device else None
        room = rooms.get(device.room_id) if device and device.room_id else None
        items.append(serialize_entity(entity, device, type_row, room))
    return {"total": len(items), "items": items}


@router.get("/{entity_id}")
async def get_entity(
    entity_id: str,
    home: Home = Depends(get_current_home),
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    service = EntityService(session)
    entity = await service.get(entity_id)
    types, rooms, devices = await _context(session, home.id)
    device = devices.get(entity.device_id)
    type_row = types.get(device.type_key) if device else None
    room = rooms.get(device.room_id) if device and device.room_id else None
    return serialize_entity(entity, device, type_row, room)


@router.get("/{entity_id}/history")
async def entity_history(
    entity_id: str,
    limit: int = Query(default=200, ge=1, le=1000),
    session: AsyncSession = Depends(get_session),
) -> list[dict[str, Any]]:
    rows = await EntityService(session).history(entity_id, limit)
    return [
        {
            "state": row.state,
            "attributes": row.attributes,
            "source": row.source,
            "ts": iso(row.ts),
        }
        for row in reversed(rows)
    ]


@router.post("/{entity_id}/commands")
async def entity_command(
    entity_id: str,
    payload: EntityCommandRequest,
    user: User = Depends(get_current_user),
    home: Home = Depends(get_current_home),
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    entity, command = await EntityService(session).command(
        entity_id,
        payload.service,
        payload.data,
        actor=user.username,
        request_id=payload.requestId,
    )
    types, rooms, devices = await _context(session, home.id)
    device = devices.get(entity.device_id)
    type_row = types.get(device.type_key) if device else None
    room = rooms.get(device.room_id) if device and device.room_id else None
    return {
        "entity": serialize_entity(entity, device, type_row, room),
        "command": {
            "requestId": command.request_id,
            "status": command.status,
            "error": command.error,
            "capability": command.capability,
            "value": command.value,
            "retries": command.retries,
        },
    }
