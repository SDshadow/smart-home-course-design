from typing import Any

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_home, require_permission
from app.api.schemas import RuleToggleRequest, SettingUpdateRequest
from app.core.errors import NotFoundError
from app.data.db import get_session
from app.data.models import Home, User
from app.data.repositories import LegacyAutomationRepository, SettingRepository

router = APIRouter(tags=["automation"])


@router.get("/automations")
async def list_rules(
    home: Home = Depends(get_current_home),
    session: AsyncSession = Depends(get_session),
) -> list[dict[str, Any]]:
    rules = await LegacyAutomationRepository(session).list_all(home.id)
    return [
        {
            "id": rule.id,
            "key": rule.key,
            "name": rule.name,
            "enabled": rule.enabled,
            "priority": rule.priority,
            "condition": rule.condition,
            "actions": rule.actions,
            "cooldownS": rule.cooldown_s,
            "overrideTtlS": rule.override_ttl_s,
        }
        for rule in rules
    ]


@router.put("/automations/{rule_id}")
async def toggle_rule(
    rule_id: int,
    payload: RuleToggleRequest,
    user: User = Depends(require_permission("edit")),
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    rule = await LegacyAutomationRepository(session).get(rule_id)
    if rule is None:
        raise NotFoundError("规则不存在")
    rule.enabled = payload.enabled
    await session.commit()
    return {"id": rule.id, "enabled": rule.enabled}


@router.get("/settings")
async def get_settings(session: AsyncSession = Depends(get_session)) -> dict[str, Any]:
    return await SettingRepository(session).all()


@router.put("/settings/{key}")
async def update_setting(
    key: str,
    payload: SettingUpdateRequest,
    user: User = Depends(require_permission("edit")),
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    repo = SettingRepository(session)
    current = await repo.get(key)
    if current is None:
        raise NotFoundError("配置项不存在")
    value = payload.value
    if isinstance(current, dict) and isinstance(value, dict):
        value = {**current, **value}
    await repo.set(key, value)
    await session.commit()
    return {"key": key, "value": value}
