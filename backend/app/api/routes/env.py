from typing import Any

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_home, require_permission
from app.api.schemas import EnvOverrideRequest
from app.api.serializers import iso
from app.data.db import get_session
from app.data.models import Home, User
from app.data.repositories import EnvRepository, RoomRepository, SettingRepository

router = APIRouter(prefix="/env", tags=["environment"])


@router.get("/latest")
async def latest(
    home: Home = Depends(get_current_home),
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    rooms = {room.id: room for room in await RoomRepository(session).list_by_home(home.id)}
    samples = await EnvRepository(session).latest_per_room(home.id)
    items = [
        {
            "roomId": sample.room_id,
            "roomName": rooms[sample.room_id].name if sample.room_id in rooms else None,
            "temperature": sample.temperature,
            "humidity": sample.humidity,
            "illuminance": sample.illuminance,
            "occupancy": sample.occupancy,
            "outdoorTemp": sample.outdoor_temp,
            "ts": iso(sample.ts),
        }
        for sample in samples
    ]
    overall = samples[0] if samples else None
    return {
        "outdoorTemp": overall.outdoor_temp if overall else None,
        "rooms": items,
        "updatedAt": iso(overall.ts) if overall else None,
    }


@router.get("/history")
async def history(
    room_id: int | None = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
    home: Home = Depends(get_current_home),
    session: AsyncSession = Depends(get_session),
) -> list[dict[str, Any]]:
    rows = await EnvRepository(session).history(home.id, room_id, limit)
    return [
        {
            "roomId": row.room_id,
            "temperature": row.temperature,
            "humidity": row.humidity,
            "illuminance": row.illuminance,
            "occupancy": row.occupancy,
            "outdoorTemp": row.outdoor_temp,
            "ts": iso(row.ts),
        }
        for row in reversed(rows)
    ]


@router.post("/simulate")
async def simulate(
    payload: EnvOverrideRequest,
    user: User = Depends(require_permission("edit")),
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    settings = SettingRepository(session)
    environment = await settings.get("environment", {}) or {}
    override = dict(environment.get("override") or {})
    for key, value in payload.model_dump(exclude_none=True).items():
        if key == "month":
            environment["month"] = value
        else:
            override[key] = value
    environment["override"] = override
    await settings.set("environment", environment)
    await session.commit()
    return {"ok": True, "environment": environment}
