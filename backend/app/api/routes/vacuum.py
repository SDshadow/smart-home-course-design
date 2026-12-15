from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_home, require_permission
from app.api.schemas import VacuumRouteRequest, VacuumStartRequest
from app.data.db import get_session
from app.data.models import Home, User
from app.device import vacuum_service

router = APIRouter(prefix="/vacuum", tags=["vacuum"])


async def _state(session: AsyncSession, home: Home) -> dict[str, Any]:
    try:
        return await vacuum_service.state(home, session)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


async def _ensure(session: AsyncSession, home: Home) -> None:
    try:
        await vacuum_service.get_session(session, home)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


async def _after_action(session: AsyncSession, home: Home) -> None:
    """动作后把运行状态写回设备与实体，并广播。"""
    sess = vacuum_service.get_cached_session(home.id)
    if sess is not None:
        await vacuum_service.persist_device_state(session, home.id, sess)
    await vacuum_service.broadcast(home.id)


@router.get("/state")
async def vacuum_state(
    home: Home = Depends(get_current_home),
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    return await _state(session, home)


@router.post("/start")
async def vacuum_start(
    payload: VacuumStartRequest | None = None,
    home: Home = Depends(get_current_home),
    _user: User = Depends(require_permission("control")),
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    await _ensure(session, home)
    vacuum_service.start(home.id, speed=payload.speed if payload else None)
    await _after_action(session, home)
    return await _state(session, home)


@router.post("/pause")
async def vacuum_pause(
    home: Home = Depends(get_current_home),
    _user: User = Depends(require_permission("control")),
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    await _ensure(session, home)
    vacuum_service.pause(home.id)
    await _after_action(session, home)
    return await _state(session, home)


@router.post("/resume")
async def vacuum_resume(
    home: Home = Depends(get_current_home),
    _user: User = Depends(require_permission("control")),
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    await _ensure(session, home)
    vacuum_service.resume(home.id)
    await _after_action(session, home)
    return await _state(session, home)


@router.post("/dock")
async def vacuum_dock(
    home: Home = Depends(get_current_home),
    _user: User = Depends(require_permission("control")),
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    await _ensure(session, home)
    vacuum_service.dock(home.id)
    await _after_action(session, home)
    return await _state(session, home)


@router.get("/route")
async def vacuum_get_route(
    home: Home = Depends(get_current_home),
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    return await vacuum_service.get_route(session, home.id)


@router.put("/route")
async def vacuum_set_route(
    payload: VacuumRouteRequest,
    home: Home = Depends(get_current_home),
    _user: User = Depends(require_permission("control")),
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    await _ensure(session, home)
    try:
        result = await vacuum_service.save_route(
            session, home, payload.model_dump(exclude_none=True)
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return result


@router.delete("/route")
async def vacuum_delete_route(
    home: Home = Depends(get_current_home),
    _user: User = Depends(require_permission("control")),
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    await _ensure(session, home)
    result = await vacuum_service.delete_route(session, home)
    return result
