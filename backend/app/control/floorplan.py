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
