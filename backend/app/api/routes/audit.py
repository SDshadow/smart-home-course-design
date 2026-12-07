from datetime import datetime, timedelta, timezone
from typing import Any

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import require_permission
from app.api.serializers import iso
from app.data.db import get_session
from app.data.models import AuditLog, User
from app.data.repositories import AuditRepository

router = APIRouter(prefix="/audit", tags=["audit"])


def serialize(log: AuditLog) -> dict[str, Any]:
    return {
        "id": log.id,
        "actor": log.actor,
        "action": log.action,
        "target": log.target,
        "detail": log.detail or {},
        "ts": iso(log.ts),
    }


@router.get("/actions")
async def audit_actions(
    user: User = Depends(require_permission("admin")),
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    return {"items": await AuditRepository(session).list_actions()}


@router.get("")
async def list_audit_logs(
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    hours: int = Query(default=24, ge=1, le=2160),
    actor: str | None = Query(default=None, max_length=64),
    action: str | None = Query(default=None, max_length=64),
    target: str | None = Query(default=None, max_length=128),
    user: User = Depends(require_permission("admin")),
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    since = datetime.now(timezone.utc) - timedelta(hours=hours)
    logs, total = await AuditRepository(session).list_logs(
        limit=limit,
        offset=offset,
        actor=actor,
        action=action,
        target=target,
        since=since,
    )
    return {
        "items": [serialize(item) for item in logs],
        "total": total,
        "limit": limit,
        "offset": offset,
    }
