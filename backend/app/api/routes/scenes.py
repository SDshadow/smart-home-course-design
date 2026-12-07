from typing import Any

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_home, get_current_user
from app.api.serializers import iso
from app.api.schemas import SceneCreateRequest, SceneToggleRequest
from app.core.errors import ConflictError, NotFoundError
from app.data.db import get_session
from app.data.models import Home, Scene, User
from app.data.repositories import SceneRepository
from app.strategy.scene_service import SceneService

router = APIRouter(prefix="/scenes", tags=["scenes"])


def _serialize(scene: Scene) -> dict[str, Any]:
    return {
        "id": scene.id,
        "key": scene.key,
        "name": scene.name,
        "icon": scene.icon,
        "description": scene.description,
        "enabled": scene.enabled,
        "priority": scene.priority,
        "actions": scene.actions,
        "condition": scene.condition or {},
        "cooldownS": scene.cooldown_s,
        "lastRunAt": iso(scene.last_run_at),
    }


@router.get("")
async def list_scenes(
    home: Home = Depends(get_current_home),
    session: AsyncSession = Depends(get_session),
) -> list[dict[str, Any]]:
    return [_serialize(scene) for scene in await SceneRepository(session).list_by_home(home.id)]


@router.post("")
async def create_scene(
    payload: SceneCreateRequest,
    home: Home = Depends(get_current_home),
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    existing = await SceneRepository(session).find_by_key(home.id, payload.key)
    if existing is not None:
        raise ConflictError(f"场景标识 {payload.key} 已存在")
    scene = await SceneRepository(session).create(
        home.id,
        key=payload.key,
        name=payload.name,
        icon=payload.icon,
        description=payload.description,
        priority=payload.priority,
        cooldown_s=payload.cooldown_s,
        actions=[action.model_dump(exclude_none=True) for action in payload.actions],
        condition=payload.condition,
    )
    await session.commit()
    await session.refresh(scene)
    return _serialize(scene)


@router.post("/{scene_id}/run")
async def run_scene(
    scene_id: int,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    run, intents = await SceneService(session).start(scene_id, actor=user.username)
    payload: dict[str, Any] = {
        "runId": run.id,
        "status": run.status,
        "total": len(intents),
        "sceneId": scene_id,
    }
    if run.status == "skipped":
        trace = run.trace or []
        payload["message"] = trace[0].get("message") if trace else "场景条件不满足"
    return payload


@router.get("/runs/{run_id}")
async def get_run(
    run_id: int,
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    run = await SceneRepository(session).get_run(run_id)
    if run is None:
        raise NotFoundError("执行记录不存在")
    return {
        "id": run.id,
        "sceneId": run.scene_id,
        "status": run.status,
        "trace": run.trace,
        "startedAt": iso(run.started_at),
        "finishedAt": iso(run.finished_at),
    }


@router.put("/{scene_id}/enabled")
async def toggle_scene(
    scene_id: int,
    payload: SceneToggleRequest,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    scene = await SceneRepository(session).get(scene_id)
    if scene is None:
        raise NotFoundError("场景不存在")
    scene.enabled = payload.enabled
    await session.commit()
    return _serialize(scene)
