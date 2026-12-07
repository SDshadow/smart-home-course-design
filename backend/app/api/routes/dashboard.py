from typing import Any

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_home, require_permission
from app.api.schemas import DashboardLayoutRequest
from app.api.serializers import iso
from app.data.db import get_session
from app.data.models import Home, User
from app.data.repositories import DashboardLayoutRepository

router = APIRouter(prefix="/dashboard", tags=["dashboard"])

SECTION_IDS = ("stats", "scenes", "areas", "automations")


def default_layout() -> dict[str, Any]:
    return {
        "version": 1,
        "sections": [{"id": section, "visible": True} for section in SECTION_IDS],
    }


def normalize_layout(data: dict[str, Any] | None) -> dict[str, Any]:
    """Keep known sections, deduplicate, and append omitted sections.

    Unknown ids are dropped so a stale or hand-edited payload cannot break the
    dashboard renderer.
    """

    order: list[str] = []
    visibility = {section: True for section in SECTION_IDS}
    sections = data.get("sections") if isinstance(data, dict) else None
    if isinstance(sections, list):
        for item in sections:
            if not isinstance(item, dict):
                continue
            section = item.get("id")
            if section not in visibility or section in order:
                continue
            order.append(section)
            visibility[section] = bool(item.get("visible", True))
    for section in SECTION_IDS:
        if section not in order:
            order.append(section)
    return {
        "version": 1,
        "sections": [
            {"id": section, "visible": visibility[section]} for section in order
        ],
    }


@router.get("/layout")
async def get_dashboard_layout(
    home: Home = Depends(get_current_home),
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    layout = await DashboardLayoutRepository(session).get(home.id)
    if layout is None:
        return {"data": default_layout(), "updatedAt": None}
    return {"data": normalize_layout(layout.data), "updatedAt": iso(layout.updated_at)}


@router.put("/layout")
async def save_dashboard_layout(
    payload: DashboardLayoutRequest,
    home: Home = Depends(get_current_home),
    user: User = Depends(require_permission("edit")),
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    data = normalize_layout(payload.data)
    layout = await DashboardLayoutRepository(session).save(home.id, data)
    await session.commit()
    return {"data": data, "updatedAt": iso(layout.updated_at)}
