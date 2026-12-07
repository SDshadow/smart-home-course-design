from typing import Any

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_home, get_current_user
from app.api.schemas import RuleToggleRequest, SettingUpdateRequest
from app.api.serializers import iso
from app.core.errors import NotFoundError
from app.data.db import get_session
from app.data.models import Home, User
from app.data.repositories import AuditRepository, AutomationRepository, SettingRepository

router = APIRouter(tags=["automation"])


@router.get("/automations/decisions")
async def list_decisions(
    limit: int = 50,
    session: AsyncSession = Depends(get_session),
) -> list[dict[str, Any]]:
    """最近的自动决策记录（E1：谁优先、为什么执行/跳过）。"""

    bound = min(max(limit, 1), 200)
    rows = await AuditRepository(session).recent("automation.decision", bound)
    return [
        {
            "id": row.id,
            "ruleKey": row.target.removeprefix("rule:"),
            "detail": row.detail,
            "ts": iso(row.ts),
        }
        for row in rows
    ]


@router.get("/automations")
async def list_rules(
    home: Home = Depends(get_current_home),
    session: AsyncSession = Depends(get_session),
) -> list[dict[str, Any]]:
    rules = await AutomationRepository(session).list_all(home.id)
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
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    rule = await AutomationRepository(session).get(rule_id)
    if rule is None:
        raise NotFoundError("规则不存在")
    rule = await AutomationRepository(session).set_enabled(rule, payload.enabled)
    return {"id": rule.id, "enabled": rule.enabled}


@router.get("/settings")
async def get_settings(session: AsyncSession = Depends(get_session)) -> dict[str, Any]:
    return await SettingRepository(session).all()


@router.put("/settings/{key}")
async def update_setting(
    key: str,
    payload: SettingUpdateRequest,
    user: User = Depends(get_current_user),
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
