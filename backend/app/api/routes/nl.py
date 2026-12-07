from typing import Any

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_home, get_current_user
from app.api.schemas import NLRequest
from app.api.serializers import serialize_device
from app.control.commands import CommandService
from app.data.db import get_session
from app.data.models import Home, User
from app.data.repositories import (
    DeviceRepository,
    FurnitureTypeRepository,
    RoomRepository,
)
from app.strategy import nl

router = APIRouter(prefix="/nl", tags=["natural-language"])


@router.post("/parse")
async def parse(payload: NLRequest) -> dict[str, Any]:
    return await nl.parse(payload.text, payload.room)


@router.post("/execute")
async def execute(
    payload: NLRequest,
    home: Home = Depends(get_current_home),
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    parsed = await nl.parse(payload.text, payload.room)
    intent = dict(parsed["intent"])

    types = await FurnitureTypeRepository(session).map_by_keys()
    rooms = {room.id: room for room in await RoomRepository(session).list_by_home(home.id)}

    devices = await DeviceRepository(session).find(
        home.id, room_name=intent.get("room"), type_key=intent.get("type")
    )

    # 多轮上下文：本轮没识别出房间/类型时，沿用上一轮的目标（"它/那个再调高一点"）。
    context = payload.context or {}
    used_context = False
    if not devices and not intent.get("room") and not intent.get("type"):
        last_room, last_type = context.get("room"), context.get("type")
        if last_room or last_type:
            devices = await DeviceRepository(session).find(
                home.id, room_name=last_room, type_key=last_type
            )
            if devices:
                intent["room"], intent["type"] = last_room, last_type
                used_context = True

    if not devices:
        return {"ok": False, "parsed": parsed, "intent": intent, "message": "没有找到匹配的设备", "results": []}

    matched = [
        {
            "deviceId": device.id,
            "deviceName": device.name,
            "roomName": rooms[device.room_id].name if device.room_id in rooms else None,
            "typeKey": device.type_key,
        }
        for device in devices
    ]

    # E3：命中多台设备、批量/全域操作、插座断电等危险动作都要二次确认。
    destructive = (
        intent.get("capability") == "power"
        and intent.get("value") is False
        and intent.get("type") == "socket"
    )
    needs_confirmation = bool(parsed.get("needsConfirmation")) or len(devices) > 1 or destructive
    if needs_confirmation and not payload.confirm:
        return {
            "requiresConfirmation": True,
            "parsed": parsed,
            "intent": intent,
            "matchedDevices": matched,
            "usedContext": used_context,
            "message": f"该指令将影响 {len(devices)} 台设备，请确认后再次执行",
        }

    results: list[dict[str, Any]] = []
    for device in devices:
        command = await CommandService(session).execute(
            device,
            intent["capability"],
            intent["value"],
            actor=user.username,
            source="nl",
            manual=True,
        )
        results.append(
            {
                "deviceId": device.id,
                "deviceName": device.name,
                "status": command.status,
                "error": command.error,
                "state": device.state,
            }
        )

    return {
        "ok": all(item["status"] == "ok" for item in results),
        "parsed": parsed,
        "intent": intent,
        "matchedDevices": matched,
        "usedContext": used_context,
        "context": {"room": intent.get("room"), "type": intent.get("type")},
        "results": results,
        "devices": [serialize_device(device, types, rooms) for device in devices],
    }
