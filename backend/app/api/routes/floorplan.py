from typing import Any

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_home, require_permission
from app.api.schemas import FloorplanSaveRequest
from app.api.serializers import iso, serialize_device
from app.control.floorplan import FloorplanService
from app.data.db import get_session
from app.data.models import Home, User
from app.data.repositories import EntityRepository, FurnitureTypeRepository, RoomRepository

router = APIRouter(prefix="/floorplan", tags=["floorplan"])


async def device_payload(session: AsyncSession, home_id: int) -> list[dict[str, Any]]:
    types = await FurnitureTypeRepository(session).map_by_keys()
    rooms = {room.id: room for room in await RoomRepository(session).list_by_home(home_id)}
    devices = await FloorplanService(session).devices.list_by_home(home_id)
    entity_rows = await EntityRepository(session).list_by_home(home_id)
    entities_by_device: dict[int, list] = {}
    for entity in entity_rows:
        entities_by_device.setdefault(entity.device_id, []).append(entity)
    return [
        serialize_device(device, types, rooms, entities_by_device.get(device.id))
        for device in devices
    ]


@router.get("")
async def get_floorplan(
    home: Home = Depends(get_current_home),
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    floorplan = await FloorplanService(session).get(home.id)
    return {
        "revision": floorplan.revision,
        "data": floorplan.data,
        "updatedAt": iso(floorplan.updated_at),
    }


@router.put("")
async def save_floorplan(
    payload: FloorplanSaveRequest,
    home: Home = Depends(get_current_home),
    user: User = Depends(require_permission("edit")),
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    floorplan, _ = await FloorplanService(session).save(
        home.id, payload.revision, payload.data, actor=user.username
    )
    return {
        "revision": floorplan.revision,
        "data": floorplan.data,
        "updatedAt": iso(floorplan.updated_at),
        "devices": await device_payload(session, home.id),
    }
