import csv
import io
import json
from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, Body, Depends, Query, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_home, get_current_user
from app.api.routes.floorplan import device_payload
from app.api.schemas import ObjectPatchRequest
from app.api.serializers import serialize_type
from app.control.floorplan import FloorplanService
from app.data.db import get_session
from app.data.models import Home, User
from app.data.repositories import FurnitureRepository, FurnitureTypeRepository, RoomRepository

router = APIRouter(prefix="/furniture", tags=["furniture"])

CSV_COLUMNS = [
    ("id", "编号"),
    ("name", "名称"),
    ("subType", "类型"),
    ("category", "类别"),
    ("roomName", "房间"),
    ("x", "X(cm)"),
    ("y", "Y(cm)"),
    ("rotation", "旋转(度)"),
    ("width", "宽(cm)"),
    ("height", "高(cm)"),
    ("depth", "深(cm)"),
    ("isDevice", "是否设备"),
]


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
    user: User = Depends(get_current_user),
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
    user: User = Depends(get_current_user),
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
    user: User = Depends(get_current_user),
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


@router.get("/export")
async def export_furniture(
    format: str = Query(default="json", pattern="^(json|csv)$"),
    home: Home = Depends(get_current_home),
    session: AsyncSession = Depends(get_session),
) -> Response:
    """F1：批量导出家居物品（JSON 可原样导回，CSV 便于在 Excel 里改）。"""

    items = await FloorplanService(session).export_objects(home.id)
    if format == "csv":
        buffer = io.StringIO()
        # BOM 让 Excel 直接按 UTF-8 打开，不出现乱码
        buffer.write("\ufeff")
        writer = csv.writer(buffer)
        writer.writerow([label for _, label in CSV_COLUMNS])
        for item in items:
            writer.writerow([item.get(key, "") for key, _ in CSV_COLUMNS])
        return Response(
            content=buffer.getvalue(),
            media_type="text/csv; charset=utf-8",
            headers={"Content-Disposition": 'attachment; filename="furniture.csv"'},
        )

    payload = json.dumps(
        {
            "exportedAt": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "count": len(items),
            "items": items,
        },
        ensure_ascii=False,
        indent=2,
    )
    return Response(
        content=payload,
        media_type="application/json; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="furniture.json"'},
    )


@router.post("/import")
async def import_furniture(
    payload: dict[str, Any] = Body(...),
    home: Home = Depends(get_current_home),
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    """F1：批量导入家居物品，支持 merge（追加）与 replace（清空家具后重建）。"""

    raw_items = payload.get("items")
    if raw_items is None and isinstance(payload.get("data"), dict):
        raw_items = payload["data"].get("items")
    if raw_items is None:
        raw_items = []
    mode = payload.get("mode") or "merge"
    floorplan, _, imported = await FloorplanService(session).import_objects(
        home.id, raw_items, mode=mode, actor=user.username
    )
    return {
        "imported": imported,
        "mode": mode,
        "revision": floorplan.revision,
        "data": floorplan.data,
        "devices": await device_payload(session, home.id),
    }

