from typing import Any

from fastapi import APIRouter, Body, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_home, require_permission
from app.api.routes.floorplan import device_payload
from app.api.schemas import ObjectPatchRequest
from app.api.serializers import serialize_type
from app.control.floorplan import FloorplanService
from app.data.db import get_session
from app.data.models import Home, User
from app.data.repositories import FurnitureRepository, FurnitureTypeRepository, RoomRepository

router = APIRouter(prefix="/furniture", tags=["furniture"])


@router.get("")
async def list_furniture(
    room_id: int | None = Query(default=None),
    category: str | None = Query(default=None),
    q: str | None = Query(default=None),
    home: Home = Depends(get_current_home),
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    rows = await FurnitureRepository(session).list(
        home.id, room_id=room_id, category=category, keyword=q
    )
    types = await FurnitureTypeRepository(session).map_by_keys()
    rooms = {room.id: room for room in await RoomRepository(session).list_by_home(home.id)}
    items = []
    for row in rows:
        type_row = types.get(row.type_key)
        items.append(
            {
                "id": row.id,
                "objectId": row.object_id,
                "name": row.name,
                "typeKey": row.type_key,
                "typeName": type_row.name if type_row else row.type_key,
                "category": type_row.category if type_row else "",
                "roomId": row.room_id,
                "roomName": rooms[row.room_id].name if row.room_id in rooms else None,
                "x": row.x,
                "y": row.y,
                "rotation": row.rotation,
                "width": row.width,
                "height": row.height,
                "depth": row.depth,
                "isDevice": bool(type_row and type_row.capabilities),
            }
        )
    return {"total": len(items), "items": items}


@router.post("")
async def add_furniture(
    obj: dict[str, Any] = Body(...),
    home: Home = Depends(get_current_home),
    user: User = Depends(require_permission("edit")),
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    floorplan, _ = await FloorplanService(session).add_object(home.id, obj, actor=user.username)
    return {
        "revision": floorplan.revision,
        "data": floorplan.data,
        "devices": await device_payload(session, home.id),
    }


@router.put("/{object_id}")
async def update_furniture(
    object_id: str,
    payload: ObjectPatchRequest,
    home: Home = Depends(get_current_home),
    user: User = Depends(require_permission("edit")),
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    floorplan, _ = await FloorplanService(session).patch_object(
        home.id, object_id, payload.updates, actor=user.username
    )
    return {
        "revision": floorplan.revision,
        "data": floorplan.data,
        "devices": await device_payload(session, home.id),
    }


@router.delete("/{object_id}")
async def delete_furniture(
    object_id: str,
    home: Home = Depends(get_current_home),
    user: User = Depends(require_permission("edit")),
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    floorplan, _ = await FloorplanService(session).delete_object(home.id, object_id, actor=user.username)
    return {
        "revision": floorplan.revision,
        "data": floorplan.data,
        "devices": await device_payload(session, home.id),
    }


@router.get("/types")
async def furniture_type_list(session: AsyncSession = Depends(get_session)) -> list[dict[str, Any]]:
    return [serialize_type(item) for item in await FurnitureTypeRepository(session).list_all()]
