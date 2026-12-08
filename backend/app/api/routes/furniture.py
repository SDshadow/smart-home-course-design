from typing import Any

from fastapi import APIRouter, Body, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_home, require_permission
from app.api.routes.floorplan import device_payload
from app.api.schemas import ObjectPatchRequest
from app.api.serializers import serialize_type
from app.control.floorplan import FloorplanService
from app.core.errors import ValidationError
from app.data.db import get_session
from app.data.models import Home, User
from app.data.repositories import FurnitureRepository, FurnitureTypeRepository, RoomRepository

router = APIRouter(prefix="/furniture", tags=["furniture"])

# CSV 导入导出列定义（中文表头，方便直接用 Excel 打开编辑）
CSV_COLUMNS = ["id", "名称", "类型", "类别", "房间", "x", "y", "宽", "高", "深", "旋转"]
CSV_FIELD_BY_HEADER = {
    "id": "id", "名称": "name", "name": "name", "类型": "subType", "subtype": "subType",
    "type": "subType", "类别": "category", "category": "category", "房间": "roomName",
    "room": "roomName", "roomname": "roomName", "x": "x", "y": "y", "宽": "width",
    "width": "width", "高": "height", "height": "height", "深": "depth", "depth": "depth",
    "旋转": "rotation", "rotation": "rotation",
}


async def _room_names(session: AsyncSession, home_id: int) -> tuple[dict[int, str], dict[str, int]]:
    rooms = await RoomRepository(session).list_by_home(home_id)
    return {room.id: room.name for room in rooms}, {room.name: room.id for room in rooms}


def _objects_to_csv(objects: list[dict[str, Any]], room_names: dict[int, str], type_names: dict[str, str]) -> str:
    import csv
    import io

    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\r\n")
    writer.writerow(CSV_COLUMNS)
    for obj in objects:
        type_key = obj.get("subType") or obj.get("type") or ""
        writer.writerow([
            obj.get("id", ""),
            obj.get("name", ""),
            type_key,
            type_names.get(type_key, ""),
            room_names.get(obj.get("roomId"), ""),
            obj.get("x", ""), obj.get("y", ""),
            obj.get("width", ""), obj.get("height", ""), obj.get("depth", ""),
            obj.get("rotation", ""),
        ])
    return buffer.getvalue()


def _csv_to_items(content: str, room_ids: dict[str, int]) -> list[dict[str, Any]]:
    import csv
    import io

    text = (content or "").lstrip("\ufeff")
    if not text.strip():
        raise ValidationError("CSV 内容为空")
    reader = csv.reader(io.StringIO(text))
    rows = [row for row in reader if any(cell.strip() for cell in row)]
    if not rows:
        raise ValidationError("CSV 内容为空")
    header = [cell.strip() for cell in rows[0]]
    mapping = [CSV_FIELD_BY_HEADER.get(cell.lower(), CSV_FIELD_BY_HEADER.get(cell)) for cell in header]
    if "名称" not in header and "name" not in [h.lower() for h in header]:
        raise ValidationError("CSV 表头缺少「名称」列")
    items: list[dict[str, Any]] = []
    for index, row in enumerate(rows[1:], start=2):
        item: dict[str, Any] = {"type": "furniture"}
        for column, field in zip(row, mapping):
            if not field:
                continue
            value = column.strip()
            if not value:
                continue
            if field == "roomName":
                room_id = room_ids.get(value)
                if room_id is not None:
                    item["roomId"] = room_id
                continue
            if field in {"category"}:
                continue
            if field in {"x", "y", "width", "height", "depth", "rotation"}:
                try:
                    item[field] = float(value)
                except ValueError:
                    raise ValidationError(f"第 {index} 行：{field} 必须是数字（当前值 {value}）") from None
            else:
                item[field] = value
        if not item.get("subType"):
            raise ValidationError(f"第 {index} 行：缺少「类型」列")
        items.append(item)
    if not items:
        raise ValidationError("CSV 里没有可导入的数据行")
    return items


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


@router.get("/export")
async def export_furniture(
    format: str = Query(default="json", pattern="^(json|csv)$"),
    home: Home = Depends(get_current_home),
    session: AsyncSession = Depends(get_session),
) -> Any:
    """导出家具与门窗图元：?format=json 返回结构化数据，?format=csv 返回可编辑表格。"""
    objects = await FloorplanService(session).export_objects(home.id)
    if format == "csv":
        from fastapi.responses import Response

        room_names, _ = await _room_names(session, home.id)
        type_names = {
            item.key: item.name for item in await FurnitureTypeRepository(session).list_all()
        }
        csv_text = _objects_to_csv(objects, room_names, type_names)
        return Response(
            content="\ufeff" + csv_text,
            media_type="text/csv; charset=utf-8",
            headers={"Content-Disposition": 'attachment; filename="furniture-export.csv"'},
        )
    return {"total": len(objects), "items": objects}


@router.post("/import")
async def import_furniture(
    payload: dict[str, Any] = Body(...),
    home: Home = Depends(get_current_home),
    user: User = Depends(require_permission("edit")),
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    """JSON 批量导入：{"items": [...], "mode": "merge" | "replace"}。"""
    floorplan, _, added = await FloorplanService(session).import_objects(
        home.id,
        payload.get("items"),
        mode=str(payload.get("mode") or "merge"),
        actor=user.username,
    )
    return {
        "imported": added,
        "mode": str(payload.get("mode") or "merge"),
        "revision": floorplan.revision,
        "data": floorplan.data,
        "devices": await device_payload(session, home.id),
    }


@router.post("/import/csv")
async def import_furniture_csv(
    payload: dict[str, Any] = Body(...),
    home: Home = Depends(get_current_home),
    user: User = Depends(require_permission("edit")),
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    """CSV 批量导入：{"content": "<csv 文本>", "mode": "merge" | "replace"}。"""
    _, room_ids = await _room_names(session, home.id)
    items = _csv_to_items(str(payload.get("content") or ""), room_ids)
    floorplan, _, added = await FloorplanService(session).import_objects(
        home.id,
        items,
        mode=str(payload.get("mode") or "merge"),
        actor=user.username,
    )
    return {
        "imported": added,
        "mode": str(payload.get("mode") or "merge"),
        "revision": floorplan.revision,
        "data": floorplan.data,
        "devices": await device_payload(session, home.id),
    }
