from typing import Any

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_home
from app.api.serializers import iso
from app.core.errors import NotFoundError
from app.data.db import get_session
from app.data.models import Home, Notification
from app.data.repositories import NotificationRepository

router = APIRouter(prefix="/notifications", tags=["notifications"])


def serialize(notification: Notification) -> dict[str, Any]:
    return {
        "id": notification.id,
        "title": notification.title,
        "message": notification.message,
        "source": notification.source,
        "createdAt": iso(notification.created_at),
        "readAt": iso(notification.read_at),
        "read": notification.read_at is not None,
    }


@router.get("")
async def list_notifications(
    limit: int = Query(default=50, ge=1, le=200),
    unread_only: bool = Query(default=False),
    home: Home = Depends(get_current_home),
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    repo = NotificationRepository(session)
    items = await repo.list_by_home(home.id, limit=limit, unread_only=unread_only)
    return {
        "items": [serialize(item) for item in items],
        "unread": await repo.unread_count(home.id),
    }


@router.post("/read-all")
async def mark_all_read(
    home: Home = Depends(get_current_home),
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    changed = await NotificationRepository(session).mark_all_read(home.id)
    return {"ok": True, "changed": changed, "unread": 0}


@router.post("/{notification_id}/read")
async def mark_read(
    notification_id: int,
    home: Home = Depends(get_current_home),
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    repo = NotificationRepository(session)
    notification = await repo.get(notification_id)
    if notification is None or notification.home_id != home.id:
        raise NotFoundError("通知不存在")
    await repo.mark_read(notification)
    return serialize(notification)
