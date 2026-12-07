from typing import Any

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_home, require_permission
from app.api.schemas import NLRequest
from app.api.serializers import serialize_device
from app.control.commands import CommandService
from app.data.db import get_session
from app.data.models import Home, User
from app.strategy import nl
from app.strategy.disambiguation import (
    load_inventory,
    public_resolution,
    resolve_targets,
)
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

    inventory = await load_inventory(session, home.id)
    resolution = resolve_targets(payload.text, intent, inventory)
    devices = resolution["devices"]

    if resolution["requiresDisambiguation"]:
        return {
            "ok": False,
            "requiresDisambiguation": True,
            "parsed": parsed,
            "message": "找到多个匹配设备，请指定房间或设备名称",
            "candidates": resolution["candidates"],
            "rooms": resolution["rooms"],
            "resolution": public_resolution(resolution),
            "results": [],
        }
    if not devices:
        return {
            "ok": False,
            "parsed": parsed,
            "message": "没有找到匹配的设备",
            "resolution": public_resolution(resolution),
            "results": [],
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
        "resolution": public_resolution(resolution),
        "results": results,
        "devices": [
            serialize_device(device, inventory.types, inventory.rooms)
            for device in devices
        ],
    }
