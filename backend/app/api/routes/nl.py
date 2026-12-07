from typing import Any

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_home, require_permission
from app.api.schemas import NLRequest
from app.api.serializers import serialize_device
from app.control.commands import CommandService
from app.core.errors import ValidationError
from app.data.db import get_session
from app.data.models import Home, User
from app.data.repositories import AuditRepository
from app.strategy import nl, safety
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

    decision = safety.evaluate_targets(parsed, devices)
    if not decision.allowed:
        await AuditRepository(session).add(
            user.username,
            "assist.blocked",
            f"intent:{parsed['hassIntent']['name']}",
            {
                "text": payload.text,
                "blockedTypes": sorted({item["typeKey"] for item in decision.blocked}),
                "devices": [item["deviceName"] for item in decision.blocked],
            },
        )
        await session.commit()
        return {
            "ok": False,
            "blockedByWhitelist": True,
            "blocked": decision.blocked,
            "parsed": parsed,
            "resolution": public_resolution(resolution),
            "message": safety.blocked_message(decision),
            "results": [],
        }

    device_ids = [device.id for device in devices]
    if decision.dangerous:
        if not payload.confirm:
            issued = safety.issue_confirmation(user.username, payload.text, device_ids)
            return {
                "requiresConfirmation": True,
                "dangerous": True,
                "dangerousReasons": decision.reasons,
                "targets": safety.confirmation_targets(resolution["candidates"]),
                "parsed": parsed,
                "resolution": public_resolution(resolution),
                "message": "该指令会控制多个设备或涉及高危设备，请确认目标后执行",
                "results": [],
                **issued,
            }
        if not safety.verify_confirmation(
            payload.confirmToken, user.username, payload.text, device_ids
        ):
            raise ValidationError("确认令牌无效或已过期，请重新发起指令")
        await AuditRepository(session).add(
            user.username,
            "assist.confirmed",
            f"intent:{parsed['hassIntent']['name']}",
            {
                "text": payload.text,
                "reasons": decision.reasons,
                "devices": [device.name for device in devices],
            },
        )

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
        "confirmed": bool(decision.dangerous),
        "parsed": parsed,
        "resolution": public_resolution(resolution),
        "results": results,
        "devices": [
            serialize_device(device, inventory.types, inventory.rooms)
            for device in devices
        ],
    }
