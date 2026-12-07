"""Floorplan document service.

``floorplans.data`` is the single source of truth for geometry (Home3D schema,
centimetres). The ``furniture`` / ``devices`` tables are projections rebuilt in
the same transaction, so the editor and the management APIs never drift apart.
"""

import uuid
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import ConflictError, NotFoundError, ValidationError
from app.data.db import SessionLocal
from app.data.models import Device, Floorplan, utcnow
from app.data.repositories import (
    AuditRepository,
    DeviceRepository,
    FloorplanRepository,
    FurnitureRepository,
    FurnitureTypeRepository,
    HomeRepository,
    RoomRepository,
)
from app.device.capabilities import build_default_state

ALLOWED_OBJECT_TYPES = {"wall", "furniture", "door", "window"}
GEOMETRY_KEYS = {"x", "y", "width", "height", "depth", "rotation", "start", "end", "color", "name", "roomId"}

# --- F1 批量导入导出 -------------------------------------------------------
IMPORT_MAX_ITEMS = 500
IMPORT_MODES = {"merge", "replace"}
# 替换模式下保留的结构性图元：墙体、门窗不参与「家具」的导入导出
STRUCTURAL_TYPES = {"wall", "door", "window"}
FURNITURE_IMPORT_KEYS = {
    "id", "type", "subType", "name", "roomId", "x", "y", "rotation",
    "width", "height", "depth", "color", "icon", "price", "zIndex",
}


def _finite_number(value: Any) -> float | None:
    """把输入转成有限浮点数，失败返回 None（不抛异常，便于批量收集错误）。"""

    if isinstance(value, bool):
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if number != number or number in (float("inf"), float("-inf")):
        return None
    return number


def _positive_number(value: Any, default: float) -> float | None:
    if value is None:
        return default
    number = _finite_number(value)
    if number is None or number <= 0 or number > 5000:
        return None
    return number


class FloorplanService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.floorplans = FloorplanRepository(session)
        self.furniture = FurnitureRepository(session)
        self.devices = DeviceRepository(session)
        self.types = FurnitureTypeRepository(session)
        self.rooms = RoomRepository(session)
        self.audit = AuditRepository(session)

    async def _home_id(self) -> int:
        home = await HomeRepository(self.session).first()
        if home is None:
            raise NotFoundError("尚未初始化家庭数据")
        return home.id

    async def get(self, home_id: int) -> Floorplan:
        floorplan = await self.floorplans.get_by_home(home_id)
        if floorplan is None:
            floorplan = await self.floorplans.create(home_id)
            await self.session.commit()
        return floorplan

    async def save(
        self, home_id: int, revision: int, data: dict[str, Any], *, actor: str = "user"
    ) -> tuple[Floorplan, list[Device]]:
        floorplan = await self.floorplans.get_by_home(home_id)
        if floorplan is None:
            floorplan = await self.floorplans.create(home_id)
        if floorplan.revision != revision:
            raise ConflictError(
                f"数据版本冲突：服务端 revision={floorplan.revision}，提交 revision={revision}，请刷新后重试"
            )

        self._validate(data)
        devices = await self._sync(home_id, floorplan, data)
        floorplan.data = {"version": data.get("version", 1), "objects": data["objects"]}
        floorplan.revision += 1
        floorplan.updated_at = utcnow()

        await self.audit.add(
            actor,
            "floorplan.save",
            f"home:{home_id}",
            {"revision": floorplan.revision, "objects": len(data["objects"])},
        )
        await self.session.commit()
        return floorplan, devices

    async def add_object(self, home_id: int, obj: dict[str, Any], *, actor: str = "user") -> tuple[Floorplan, list[Device]]:
        floorplan = await self.get(home_id)
        data = {
            "version": floorplan.data.get("version", 1),
            "objects": list(floorplan.data.get("objects", [])),
        }
        obj = dict(obj)
        obj.setdefault("id", uuid.uuid4().hex[:12])
        obj.setdefault("zIndex", len(data["objects"]))
        data["objects"].append(obj)
        return await self.save(home_id, floorplan.revision, data, actor=actor)

    async def patch_object(
        self, home_id: int, object_id: str, updates: dict[str, Any], *, actor: str = "user"
    ) -> tuple[Floorplan, list[Device]]:
        floorplan = await self.get(home_id)
        data = {
            "version": floorplan.data.get("version", 1),
            "objects": list(floorplan.data.get("objects", [])),
        }
        target = next((item for item in data["objects"] if item.get("id") == object_id), None)
        if target is None:
            raise NotFoundError("图元不存在")
        for key, value in updates.items():
            if key in GEOMETRY_KEYS or key in {"subType", "attachedTo"}:
                target[key] = value
        return await self.save(home_id, floorplan.revision, data, actor=actor)

    async def delete_object(self, home_id: int, object_id: str, *, actor: str = "user") -> tuple[Floorplan, list[Device]]:
        floorplan = await self.get(home_id)
        data = {
            "version": floorplan.data.get("version", 1),
            "objects": list(floorplan.data.get("objects", [])),
        }
        before = len(data["objects"])
        data["objects"] = [item for item in data["objects"] if item.get("id") != object_id]
        if len(data["objects"]) == before:
            raise NotFoundError("图元不存在")
        return await self.save(home_id, floorplan.revision, data, actor=actor)

    async def export_objects(self, home_id: int) -> list[dict[str, Any]]:
        """导出家居物品（F1）：把户型文档里的家具/设备压平成带房间名的列表。

        导出结果与 ``import_objects`` 的入参同构，因此「导出 → 改 → 导入」可闭环。
        """

        floorplan = await self.get(home_id)
        rooms = {room.id: room.name for room in await self.rooms.list_by_home(home_id)}
        type_map = await self.types.map_by_keys()
        items: list[dict[str, Any]] = []
        for obj in floorplan.data.get("objects", []):
            if obj.get("type") in STRUCTURAL_TYPES:
                continue
            sub_type = obj.get("subType") or obj.get("type")
            type_row = type_map.get(sub_type)
            room_id = obj.get("roomId")
            items.append(
                {
                    "id": obj.get("id"),
                    "subType": sub_type,
                    "name": obj.get("name") or (type_row.name if type_row else sub_type),
                    "category": type_row.category if type_row else None,
                    "isDevice": bool(type_row and type_row.capabilities),
                    "roomId": room_id if room_id in rooms else None,
                    "roomName": rooms.get(room_id if room_id in rooms else None),
                    "x": obj.get("x", 0),
                    "y": obj.get("y", 0),
                    "rotation": obj.get("rotation", 0),
                    "width": obj.get("width"),
                    "height": obj.get("height"),
                    "depth": obj.get("depth"),
                }
            )
        return items

    async def import_objects(
        self,
        home_id: int,
        items: list[dict[str, Any]],
        *,
        mode: str = "merge",
        actor: str = "user",
    ) -> tuple[Floorplan, list[Device], int]:
        """批量导入家居物品（F1）。

        ``merge`` 追加到现有户型；``replace`` 先清空家具/设备，保留墙体与门窗。
        一次导入只提交一个 revision，避免逐条保存造成版本号暴涨。
        未知类型、非法坐标会被拒绝并在错误信息里指到具体第几项。
        """

        if mode not in IMPORT_MODES:
            raise ValidationError("mode 只能是 merge 或 replace")
        if not isinstance(items, list) or not items:
            raise ValidationError("导入数据为空：需要 items 数组")
        if len(items) > IMPORT_MAX_ITEMS:
            raise ValidationError(f"单次最多导入 {IMPORT_MAX_ITEMS} 件物品")

        floorplan = await self.get(home_id)
        type_map = await self.types.map_by_keys()
        valid_rooms = {room.id for room in await self.rooms.list_by_home(home_id)}

        objects = list(floorplan.data.get("objects", []))
        if mode == "replace":
            objects = [obj for obj in objects if obj.get("type") in STRUCTURAL_TYPES]
        used_ids = {obj.get("id") for obj in objects}

        normalized: list[dict[str, Any]] = []
        errors: list[str] = []
        for index, raw in enumerate(items):
            label = f"第 {index + 1} 项"
            if not isinstance(raw, dict):
                errors.append(f"{label}：不是对象")
                continue
            sub_type = raw.get("subType") or raw.get("type")
            if not isinstance(sub_type, str) or not sub_type or sub_type in STRUCTURAL_TYPES:
                errors.append(f"{label}：缺少 subType")
                continue
            type_row = type_map.get(sub_type)
            if type_row is None:
                errors.append(f"{label}：未注册的类型「{sub_type}」")
                continue

            x = _finite_number(raw.get("x", 0))
            y = _finite_number(raw.get("y", 0))
            rotation = _finite_number(raw.get("rotation", 0))
            width = _positive_number(raw.get("width"), type_row.width)
            height = _positive_number(raw.get("height"), type_row.height)
            depth = _positive_number(raw.get("depth"), type_row.depth)
            if x is None or y is None or abs(x) > 100000 or abs(y) > 100000:
                errors.append(f"{label}：坐标必须是数字（厘米）")
                continue
            if rotation is None:
                errors.append(f"{label}：rotation 必须是数字")
                continue
            if width is None or height is None or depth is None:
                errors.append(f"{label}：尺寸必须是 0~5000 厘米之间的数字")
                continue

            object_id = raw.get("id")
            if not isinstance(object_id, str) or not object_id or object_id in used_ids:
                object_id = uuid.uuid4().hex[:12]
            used_ids.add(object_id)

            room_id = raw.get("roomId")
            if not isinstance(room_id, int) or room_id not in valid_rooms:
                room_id = None

            obj: dict[str, Any] = {
                "id": object_id,
                "type": "furniture",
                "subType": sub_type,
                "name": raw.get("name") or type_row.name,
                "x": x,
                "y": y,
                "rotation": rotation,
                "width": width,
                "height": height,
                "depth": depth,
                "zIndex": len(objects) + len(normalized),
            }
            if room_id is not None:
                obj["roomId"] = room_id
            for extra in ("color", "icon", "price"):
                if extra in raw and raw[extra] is not None:
                    obj[extra] = raw[extra]
            obj = {key: value for key, value in obj.items() if key in FURNITURE_IMPORT_KEYS}
            normalized.append(obj)

        if errors:
            raise ValidationError("导入失败：" + "；".join(errors[:5]))

        data = {"version": floorplan.data.get("version", 1), "objects": objects + normalized}
        saved_plan, devices = await self.save(home_id, floorplan.revision, data, actor=actor)
        return saved_plan, devices, len(normalized)

    def _validate(self, data: dict[str, Any]) -> None:
        if not isinstance(data, dict) or not isinstance(data.get("objects"), list):
            raise ValidationError("户型数据格式错误：需要 {version, objects: []}")
        if len(data["objects"]) > 1000:
            raise ValidationError("单次保存图元数量不能超过 1000")
        seen: set[str] = set()
        allowed_keys = {
            "id", "type", "subType", "name", "x", "y", "zIndex", "width", "height",
            "depth", "rotation", "color", "attachedTo", "start", "end", "roomId",
            "thickness", "icon", "price", "locked", "hidden",
        }
        for index, obj in enumerate(data["objects"]):
            if not isinstance(obj, dict) or not obj.get("id"):
                raise ValidationError("每个图元必须包含 id")
            if obj["id"] in seen:
                raise ValidationError(f"图元 id 重复：{obj['id']}")
            seen.add(obj["id"])
            if obj.get("type") not in ALLOWED_OBJECT_TYPES:
                raise ValidationError(f"未知图元类型：{obj.get('type')}")
            data["objects"][index] = {key: value for key, value in obj.items() if key in allowed_keys}

    async def _sync(self, home_id: int, floorplan: Floorplan, data: dict[str, Any]) -> list[Device]:
        type_map = await self.types.map_by_keys()
        valid_rooms = {room.id for room in await self.rooms.list_by_home(home_id)}

        keep_ids: set[str] = set()
        for obj in data["objects"]:
            if obj.get("type") == "wall":
                continue
            object_id = obj["id"]
            keep_ids.add(object_id)
            type_key = obj.get("subType") or obj.get("type")
            type_row = type_map.get(type_key)
            room_id = obj.get("roomId")
            if room_id is not None and room_id not in valid_rooms:
                room_id = None

            furniture = await self.furniture.upsert(
                home_id,
                object_id,
                {
                    "room_id": room_id,
                    "type_key": type_key,
                    "name": obj.get("name") or (type_row.name if type_row else type_key),
                    "x": float(obj.get("x", 0)),
                    "y": float(obj.get("y", 0)),
                    "rotation": float(obj.get("rotation", 0)),
                    "width": float(obj.get("width", 100)),
                    "height": float(obj.get("height", 100)),
                    "depth": float(obj.get("depth", 80)),
                    "props": {k: v for k, v in obj.items() if k not in GEOMETRY_KEYS},
                },
            )

            capabilities = type_row.capabilities if type_row else None
            device = await self.devices.get_by_object(home_id, object_id)
            if capabilities:
                if device is None:
                    device = Device(
                        home_id=home_id,
                        room_id=room_id,
                        furniture_id=furniture.id,
                        object_id=object_id,
                        type_key=type_key,
                        name=obj.get("name") or (type_row.name if type_row else type_key),
                        online=True,
                        state=build_default_state(capabilities),
                    )
                    self.session.add(device)
                else:
                    device.room_id = room_id
                    device.furniture_id = furniture.id
                    device.name = obj.get("name") or device.name
            elif device is not None:
                await self.session.delete(device)

        existing = {row.object_id for row in await self.furniture.list(home_id)}
        removed = sorted(existing - keep_ids)
        if removed:
            await self.devices.delete_by_object_ids(home_id, removed)
            await self.furniture.delete_missing(home_id, keep_ids)

        await self.session.flush()
        return await self.devices.list_by_home(home_id)


async def load_floorplan(home_id: int) -> tuple[Floorplan, list[Device]]:
    async with SessionLocal() as session:
        service = FloorplanService(session)
        floorplan = await service.get(home_id)
        devices = await service.devices.list_by_home(home_id)
        return floorplan, devices
