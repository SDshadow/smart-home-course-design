from typing import Any

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_home, require_permission
from app.api.schemas import AutomationCreateRequest, AutomationUpdateRequest
from app.api.serializers import iso
from app.core.errors import ConflictError, NotFoundError
from app.data.db import get_session
from app.data.models import Automation, Home, User
from app.data.repositories import AutomationRepository
from app.strategy.automation_engine import automation_engine

router = APIRouter(prefix="/automation", tags=["automation-v2"])


def serialize(automation: Automation) -> dict[str, Any]:
    return {
        "id": automation.id,
        "key": automation.key,
        "name": automation.name,
        "description": automation.description,
        "enabled": automation.enabled,
        "mode": automation.mode,
        "trigger": automation.trigger,
        "conditions": automation.conditions,
        "actions": automation.actions,
        "lastTriggered": iso(automation.last_triggered),
    }


@router.get("")
async def list_automations(
    home: Home = Depends(get_current_home),
    session: AsyncSession = Depends(get_session),
) -> list[dict[str, Any]]:
    return [serialize(item) for item in await AutomationRepository(session).list_by_home(home.id)]


@router.get("/status")
async def engine_status() -> dict[str, Any]:
    return automation_engine.status()


@router.post("")
async def create_automation(
    payload: AutomationCreateRequest,
    home: Home = Depends(get_current_home),
    user: User = Depends(require_permission("edit")),
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    repo = AutomationRepository(session)
    existing = next(
        (item for item in await repo.list_by_home(home.id) if item.key == payload.key), None
    )
    if existing is not None:
        raise ConflictError(f"自动化 {payload.key} 已存在")
    automation = Automation(home_id=home.id, **payload.model_dump())
    session.add(automation)
    await session.commit()
    await session.refresh(automation)
    return serialize(automation)


@router.put("/{automation_id}")
async def update_automation(
    automation_id: int,
    payload: AutomationUpdateRequest,
    user: User = Depends(require_permission("edit")),
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    automation = await AutomationRepository(session).get(automation_id)
    if automation is None:
        raise NotFoundError("自动化不存在")
    for key, value in payload.model_dump(exclude_none=True).items():
        setattr(automation, key, value)
    await session.commit()
    return serialize(automation)


@router.delete("/{automation_id}")
async def delete_automation(
    automation_id: int,
    user: User = Depends(require_permission("edit")),
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    automation = await AutomationRepository(session).get(automation_id)
    if automation is None:
        raise NotFoundError("自动化不存在")
    await session.delete(automation)
    await session.commit()
    return {"ok": True}


@router.post("/{automation_id}/run")
async def run_automation(
    automation_id: int,
    user: User = Depends(require_permission("control")),
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    automation = await AutomationRepository(session).get(automation_id)
    if automation is None:
        raise NotFoundError("自动化不存在")
    run_id = await automation_engine.start_run(
        automation_id, trigger=automation.trigger, actor=user.username
    )
    if run_id is None:
        raise ConflictError("自动化正在运行或已停用")
    return {"runId": run_id, "automationId": automation_id, "status": "running"}


@router.get("/{automation_id}/runs")
async def automation_runs(
    automation_id: int,
    session: AsyncSession = Depends(get_session),
) -> list[dict[str, Any]]:
    runs = await AutomationRepository(session).recent_runs(automation_id)
    return [
        {
            "id": run.id,
            "status": run.status,
            "trigger": run.trigger,
            "trace": run.trace,
            "startedAt": iso(run.started_at),
            "finishedAt": iso(run.finished_at),
        }
        for run in runs
    ]


@router.get("/runs/{run_id}")
async def automation_run_detail(
    run_id: int,
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    run = await AutomationRepository(session).get_run(run_id)
    if run is None:
        raise NotFoundError("执行记录不存在")
    return {
        "id": run.id,
        "automationId": run.automation_id,
        "status": run.status,
        "trigger": run.trigger,
        "trace": run.trace,
        "startedAt": iso(run.started_at),
        "finishedAt": iso(run.finished_at),
    }
