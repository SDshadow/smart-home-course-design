"""Entity aliases and room/device disambiguation for Assist commands.

Aliases are derived from the device name plus its room-prefix suffix, e.g.
``客厅主灯`` also accepts ``主灯``. The longest alias present in the utterance
wins, so "打开客厅主灯" is not confused with the other rooms' ``主灯`` devices.
When several devices remain and the user did not say 所有/全部, callers should
ask for a room/device instead of silently controlling every match.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.data.models import Device, Entity, FurnitureType, Room
from app.data.repositories import (
    DeviceRepository,
    EntityRepository,
    FurnitureTypeRepository,
    RoomRepository,
)

GLOBAL_WORDS = ("所有", "全部")


@dataclass
class Inventory:
    devices: list[Device]
    rooms: dict[int, Room]
    types: dict[str, FurnitureType]
    entities_by_device: dict[int, list[Entity]]


async def load_inventory(session: AsyncSession, home_id: int) -> Inventory:
    devices = await DeviceRepository(session).list_by_home(home_id)
    rooms = {room.id: room for room in await RoomRepository(session).list_by_home(home_id)}
    types = await FurnitureTypeRepository(session).map_by_keys()
    entities_by_device: dict[int, list[Entity]] = {}
    for entity in await EntityRepository(session).list_by_home(home_id):
        entities_by_device.setdefault(entity.device_id, []).append(entity)
    return Inventory(
        devices=devices,
        rooms=rooms,
        types=types,
        entities_by_device=entities_by_device,
    )


def device_aliases(device: Device, room: Room | None) -> list[str]:
    aliases = {device.name.strip()}
    if room and device.name.startswith(room.name):
        suffix = device.name[len(room.name) :].strip()
        if len(suffix) >= 2:
            aliases.add(suffix)
    return sorted(alias for alias in aliases if len(alias) >= 2)


def match_alias_devices(
    text: str,
    inventory: Inventory,
    *,
    room_name: str | None = None,
) -> list[tuple[Device, str]]:
    """Return devices whose longest alias occurs in the utterance."""

    matches: list[tuple[int, Device, str]] = []
    for device in inventory.devices:
        room = inventory.rooms.get(device.room_id) if device.room_id else None
        if room_name and (room is None or room.name != room_name):
            continue
        matched = [alias for alias in device_aliases(device, room) if alias in text]
        if matched:
            best = max(matched, key=len)
            matches.append((len(best), device, best))

    if not matches:
        return []
    longest = max(length for length, _, _ in matches)
    return [(device, alias) for length, device, alias in matches if length == longest]


def _type_name(inventory: Inventory, device: Device) -> str:
    type_row = inventory.types.get(device.type_key)
    return type_row.name if type_row else device.type_key


def candidate_payload(inventory: Inventory, device: Device) -> dict[str, Any]:
    room = inventory.rooms.get(device.room_id) if device.room_id else None
    return {
        "deviceId": device.id,
        "deviceName": device.name,
        "roomId": device.room_id,
        "roomName": room.name if room else None,
        "typeKey": device.type_key,
        "typeName": _type_name(inventory, device),
        "aliases": device_aliases(device, room),
        "entityIds": [
            entity.entity_id for entity in inventory.entities_by_device.get(device.id, [])
        ],
    }


def resolve_targets(
    text: str,
    intent: dict[str, Any],
    inventory: Inventory,
) -> dict[str, Any]:
    """Resolve an intent to devices, flagging ambiguous room/device matches."""

    room_name = intent.get("room")
    type_key = intent.get("type")

    alias_matches = match_alias_devices(text, inventory, room_name=room_name)
    if alias_matches:
        devices = [device for device, _ in alias_matches]
        source = "alias"
    else:
        devices = [
            device
            for device in inventory.devices
            if (not type_key or device.type_key == type_key)
            and (
                not room_name
                or (
                    device.room_id is not None
                    and inventory.rooms.get(device.room_id) is not None
                    and inventory.rooms[device.room_id].name == room_name
                )
            )
        ]
        source = "filter"

    global_request = any(word in text for word in GLOBAL_WORDS)
    candidates = [candidate_payload(inventory, device) for device in devices]
    rooms = sorted(
        {
            candidate["roomName"]
            for candidate in candidates
            if candidate.get("roomName")
        }
    )

    if not devices:
        return {
            "devices": [],
            "candidates": [],
            "rooms": [],
            "requiresDisambiguation": False,
            "ambiguous": False,
            "source": source,
            "reason": "not_found",
        }

    ambiguous = len(devices) > 1 and not global_request
    return {
        "devices": devices,
        "candidates": candidates,
        "rooms": rooms,
        "requiresDisambiguation": ambiguous,
        "ambiguous": ambiguous,
        "source": source,
        "reason": "ambiguous" if ambiguous else "resolved",
    }


def public_resolution(resolution: dict[str, Any]) -> dict[str, Any]:
    """Drop ORM objects so a resolution can be embedded in an API response."""

    return {key: value for key, value in resolution.items() if key != "devices"}


def aliases_payload(inventory: Inventory) -> list[dict[str, Any]]:
    return [
        {
            "deviceId": device.id,
            "deviceName": device.name,
            "roomId": device.room_id,
            "roomName": (
                inventory.rooms[device.room_id].name
                if device.room_id is not None and device.room_id in inventory.rooms
                else None
            ),
            "typeKey": device.type_key,
            "typeName": _type_name(inventory, device),
            "aliases": device_aliases(
                device,
                inventory.rooms.get(device.room_id) if device.room_id else None,
            ),
        }
        for device in inventory.devices
    ]
