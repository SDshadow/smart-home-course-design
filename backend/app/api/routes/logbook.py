from datetime import datetime, timedelta, timezone
from typing import Any

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_home
from app.api.serializers import iso
from app.data.db import get_session
from app.data.models import Home
from app.data.repositories import AutomationRepository, EntityRepository, SceneRepository

router = APIRouter(prefix="/logbook", tags=["logbook"])


@router.get("")
async def logbook(
    hours: int = Query(default=24, ge=1, le=168),
    limit: int = Query(default=200, ge=1, le=500),
    home: Home = Depends(get_current_home),
    session: AsyncSession = Depends(get_session),
) -> list[dict[str, Any]]:
    since = datetime.now(timezone.utc) - timedelta(hours=hours)
    items: list[dict[str, Any]] = []

    for log, entity, device in await EntityRepository(session).recent_logs_since(
        home.id, since, limit
    ):
        items.append(
            {
                "type": "entity",
                "ts": iso(log.ts),
                "title": entity.name,
                "message": log.state,
                "entityId": entity.entity_id,
                "deviceName": device.name,
                "source": log.source,
            }
        )

    for run, scene in await SceneRepository(session).recent_runs_since(home.id, since, limit):
        items.append(
            {
                "type": "scene",
                "ts": iso(run.started_at),
                "title": scene.name,
                "message": run.status,
                "detail": f"场景执行 {run.status}",
                "source": "scene",
            }
        )

    for run, automation in await AutomationRepository(session).recent_runs_since(
        home.id, since, limit
    ):
        items.append(
            {
                "type": "automation",
                "ts": iso(run.started_at),
                "title": automation.name,
                "message": run.status,
                "detail": f"自动化执行 {run.status}",
                "source": "automation",
            }
        )

    items.sort(key=lambda item: item["ts"] or "", reverse=True)
    return items[:limit]
