"""Home Assistant compatible registry endpoints.

Read-only projections of the existing Area → Device → Entity model. They
complement ``/api/entities`` and ``/api/states`` without changing them.
"""

from typing import Any

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_home, get_current_user
from app.control.registry import list_areas, list_devices, list_registry_entities
from app.data.db import get_session
from app.data.models import Home, User

router = APIRouter(prefix="/config", tags=["config"])


@router.get("/areas")
async def config_areas(
    _: User = Depends(get_current_user),
    home: Home = Depends(get_current_home),
    session: AsyncSession = Depends(get_session),
) -> list[dict[str, Any]]:
    return await list_areas(session, home.id)


@router.get("/devices")
async def config_devices(
    area_id: str | None = Query(default=None),
    platform: str | None = Query(default=None),
    _: User = Depends(get_current_user),
    home: Home = Depends(get_current_home),
    session: AsyncSession = Depends(get_session),
) -> list[dict[str, Any]]:
    return await list_devices(session, home.id, area_id=area_id, platform=platform)


@router.get("/entities")
async def config_entities(
    domain: str | None = Query(default=None),
    area_id: str | None = Query(default=None),
    device_id: str | None = Query(default=None),
    platform: str | None = Query(default=None),
    _: User = Depends(get_current_user),
    home: Home = Depends(get_current_home),
    session: AsyncSession = Depends(get_session),
) -> list[dict[str, Any]]:
    return await list_registry_entities(
        session,
        home.id,
        domain=domain,
        area_id=area_id,
        device_id=device_id,
        platform=platform,
    )
