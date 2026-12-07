from typing import Any

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_home, require_permission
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
from app.strategy.intents import list_intents

router = APIRouter(prefix="/nl", tags=["natural-language"])


@router.get("/intents")
async def intents() -> dict[str, Any]:
    return {"intents": list_intents()}


@router.post("/parse")
async def parse(payload: NLRequest) -> dict[str, Any]:
    return await nl.parse(payload.text, payload.room)


@router.post("/execute")
async def execute(
    payload: NLRequest,
    home: Home = Depends(get_current_home),
    user: User = Depends(require_permission("control")),
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    parsed = await nl.parse(payload.text, payload.room)
    intent = parsed["intent"]

    if parsed.get("needsConfirmation") and not payload.confirm:
        return {
            "requiresConfirmation": True,
            "parsed": parsed,
            "message": "该操作会影响多个设备，请确认后再次执行",
        }

    devices = await DeviceRepository(session).find(
        home.id, room_name=intent.get("room"), type_key=intent.get("type")
    )
    if not devices:
        return {"ok": False, "parsed": parsed, "message": "没有找到匹配的设备", "results": []}

    types = await FurnitureTypeRepository(session).map_by_keys()
    rooms = {room.id: room for room in await RoomRepository(session).list_by_home(home.id)}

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
        "results": results,
        "devices": [serialize_device(device, types, rooms) for device in devices],
    }
