from datetime import datetime
from typing import Any

from app.core.config import settings
from app.data.models import Device, DeviceStateLog, Entity, FurnitureType, Room
from app.device.capabilities import public_capabilities


def iso(value: datetime | None) -> str | None:
    return value.isoformat() if value else None


def serialize_type(item: FurnitureType) -> dict[str, Any]:
    return {
        "id": item.id,
        "key": item.key,
        "name": item.name,
        "category": item.category,
        "subType": item.sub_type,
        "icon": item.icon,
        "width": item.width,
        "height": item.height,
        "depth": item.depth,
        "color": item.color,
        "price": item.price,
        "capabilities": public_capabilities(item.capabilities),
        "model": item.model or {},
        "isDevice": bool(item.capabilities),
    }


def serialize_device(
    device: Device,
    types: dict[str, FurnitureType],
    rooms: dict[int, Room],
    entities: list[Entity] | None = None,
) -> dict[str, Any]:
    type_row = types.get(device.type_key)
    room = rooms.get(device.room_id) if device.room_id else None
    return {
        "id": device.id,
        "name": device.name,
        "typeKey": device.type_key,
        "typeName": type_row.name if type_row else device.type_key,
        "category": type_row.category if type_row else "",
        "roomId": device.room_id,
        "roomName": room.name if room else None,
        "objectId": device.object_id,
        "online": device.online,
        "state": device.state or {},
        "capabilities": public_capabilities(type_row.capabilities if type_row else None),
        "reportedAt": iso(device.reported_at),
        "entities": [
            {
                "entityId": entity.entity_id,
                "name": entity.name,
                "domain": entity.domain,
                "state": entity.state,
                "unit": entity.unit,
            }
            for entity in (entities or [])
        ],
    }


def serialize_entity(
    entity: Entity,
    device: Device | None,
    type_row: FurnitureType | None,
    room: Room | None,
) -> dict[str, Any]:
    base = settings.mqtt_base_topic.strip("/")
    return {
        "id": entity.id,
        "entityId": entity.entity_id,
        "uniqueId": entity.unique_id,
        "name": entity.name,
        "domain": entity.domain,
        "key": entity.key,
        "state": entity.state,
        "attributes": entity.attributes or {},
        "unit": entity.unit,
        "deviceClass": entity.device_class,
        "stateClass": entity.state_class,
        "available": entity.available,
        "lastChanged": iso(entity.last_changed),
        "lastReported": iso(entity.last_reported),
        "device": {
            "id": device.id if device else None,
            "name": device.name if device else None,
            "typeKey": device.type_key if device else None,
            "typeName": type_row.name if type_row else None,
            "areaId": device.room_id if device else None,
            "areaName": room.name if room else None,
            "online": device.online if device else False,
        },
        "topics": {
            "state": f"{base}/{entity.entity_id}/state",
            "command": f"{base}/{entity.entity_id}/set",
            "config": f"{base}/{entity.entity_id}/config",
        },
    }


def serialize_log(log: DeviceStateLog) -> dict[str, Any]:
    return {
        "id": log.id,
        "capability": log.capability,
        "value": log.value,
        "source": log.source,
        "requestId": log.request_id,
        "ts": iso(log.ts),
    }
