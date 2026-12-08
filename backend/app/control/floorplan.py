"""Floorplan document service.

``floorplans.data`` is the single source of truth for geometry (Home3D schema,
centimetres). The ``furniture`` / ``devices`` tables are projections rebuilt in
the same transaction, so the editor and the management APIs never drift apart.
"""

import copy
import uuid
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import ConflictError, NotFoundError, ValidationError
from app.data.db import SessionLocal
from app.data.models import Device, Entity, Floorplan, utcnow
from app.data.repositories import (
    AuditRepository,
    DeviceRepository,
    FloorplanRepository,
    FurnitureRepository,
    FurnitureTypeRepository,
    HomeRepository,
    RoomRepository,
)
from app.data.entities import sync_device_entities
from app.device.capabilities import build_default_state
from app.device.mqtt_bridge import mqtt_bridge

ALLOWED_OBJECT_TYPES = {"wall", "furniture", "door", "window"}
GEOMETRY_KEYS = {"x", "y", "width", "height", "depth", "rotation", "start", "end", "color", "name", "roomId"}

# 批量导入导出的边界与字段白名单（与前端导入模板保持一致）
IMPORT_MAX_ITEMS = 200
IMPORT_MODES = {"merge", "replace"}
IMPORT_CLEAR_TYPES = {"furniture", "door", "window"}
IMPORT_FIELDS = (
    "type", "subType", "name", "x", "y", "width", "height", "depth",
    "rotation", "color", "roomId", "attachedTo", "zIndex", "locked", "hidden",
)
IMPORT_NUMBER_DEFAULTS = {
    "x": 0.0, "y": 0.0, "width": 60.0, "height": 60.0, "depth": 80.0, "rotation": 0.0,
}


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
        devices, entities = await self._sync(home_id, floorplan, data)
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
        device_map = {device.id: device for device in devices}
        for entity in entities:
            device = device_map.get(entity.device_id)
            mqtt_bridge.publish_config(entity, device)
            mqtt_bridge.publish_entity(entity, device)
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
            # 深拷贝：浅拷贝会让 target[key] 直接改到已提交的 JSON 上，
            # flush 时新旧值相等导致 UPDATE 被跳过，接口返回新值但库里没变。
            "objects": copy.deepcopy(floorplan.data.get("objects", [])),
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
        """导出全部非墙体图元（家具/门窗），与 import_objects 的入参同构。"""
        floorplan = await self.get(home_id)
        return [
            dict(item)
            for item in floorplan.data.get("objects", [])
            if item.get("type") != "wall"
        ]

    async def import_objects(
        self,
        home_id: int,
        items: list[Any],
        *,
        mode: str = "merge",
        actor: str = "user",
    ) -> tuple[Floorplan, list[Device], int]:
        """把外部对象批量并入户型（一次 save、一次 revision 递增）。

        mode="merge" 追加到现有图元后；mode="replace" 先清空家具/门窗再导入。
        id 冲突时自动换新 id，房间名/类型在接口层已解析为 id，这里只做最终校验。
        """
        if not isinstance(items, list) or not items:
            raise ValidationError("导入内容为空：至少需要 1 个对象")
        if len(items) > IMPORT_MAX_ITEMS:
            raise ValidationError(f"单次导入对象不能超过 {IMPORT_MAX_ITEMS} 个")
        if mode not in IMPORT_MODES:
            raise ValidationError("mode 只能是 merge 或 replace")

        floorplan = await self.get(home_id)
        type_map = await self.types.map_by_keys()
        room_ids = {room.id for room in await self.rooms.list_by_home(home_id)}
        objects = copy.deepcopy(floorplan.data.get("objects", []))
        if mode == "replace":
            objects = [item for item in objects if item.get("type") not in IMPORT_CLEAR_TYPES]
        occupied = {item.get("id") for item in objects}
        next_z = max((int(item.get("zIndex") or 0) for item in objects), default=0) + 1
        added = 0

        for index, raw in enumerate(items, start=1):
            if not isinstance(raw, dict):
                raise ValidationError(f"第 {index} 项不是对象")
            item = {key: raw[key] for key in IMPORT_FIELDS if key in raw}
            item.setdefault("type", "furniture")
            if item["type"] not in ALLOWED_OBJECT_TYPES:
                raise ValidationError(f"第 {index} 项：未知图元类型 {item['type']}")
            if item["type"] != "wall":
                sub_type = item.get("subType") or item["type"]
                if item["type"] == "furniture" and sub_type not in type_map:
                    raise ValidationError(f"第 {index} 项：未注册的家具类型 {sub_type}")
                item["subType"] = sub_type
                for key, default in IMPORT_NUMBER_DEFAULTS.items():
                    if key in item and item[key] is not None:
                        try:
                            item[key] = float(item[key])
                        except (TypeError, ValueError):
                            raise ValidationError(f"第 {index} 项：{key} 必须是数字") from None
                    elif key in {"width", "height", "depth", "rotation"}:
                        item[key] = default
                if "roomId" in item and item["roomId"] is not None:
                    try:
                        item["roomId"] = int(item["roomId"])
                    except (TypeError, ValueError):
                        item["roomId"] = None
                if item.get("roomId") not in room_ids:
                    item.pop("roomId", None)

            object_id = str(item.get("id") or "").strip() or f"imp-{uuid.uuid4().hex[:8]}"
            while object_id in occupied:
                object_id = f"{object_id}-{uuid.uuid4().hex[:4]}"
            item["id"] = object_id
            item["zIndex"] = next_z
            next_z += 1
            objects.append({key: value for key, value in item.items() if value is not None})
            occupied.add(object_id)
            added += 1

        if len(objects) > 1000:
            raise ValidationError("导入后图元总数超过 1000，请分批导入或先清理")
        data = {"version": floorplan.data.get("version", 1), "objects": objects}
        saved, devices = await self.save(home_id, floorplan.revision, data, actor=actor)
        return saved, devices, added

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

    async def _sync(self, home_id: int, floorplan: Floorplan, data: dict[str, Any]) -> tuple[list[Device], list[Entity]]:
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
        devices = await self.devices.list_by_home(home_id)
        changed_entities: list[Entity] = []
        for device in devices:
            changed_entities.extend(
                await sync_device_entities(self.session, device, source="floorplan")
            )
        return devices, changed_entities


async def load_floorplan(home_id: int) -> tuple[Floorplan, list[Device]]:
    async with SessionLocal() as session:
        service = FloorplanService(session)
        floorplan = await service.get(home_id)
        devices = await service.devices.list_by_home(home_id)
        return floorplan, devices
