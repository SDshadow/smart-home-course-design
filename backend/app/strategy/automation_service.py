"""E1: environment-driven automation with priority, cooldown and manual override."""

import asyncio
from datetime import datetime, timezone
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.control.executor import execute_plan
from app.core.config import settings
from app.core.ws import manager
from app.data.db import SessionLocal
from app.data.models import utcnow
from app.data.repositories import (
    LegacyAutomationRepository,
    DeviceRepository,
    EnvRepository,
    HomeRepository,
    RoomRepository,
    SettingRepository,
)
from app.strategy.planner import plan_actions
from app.strategy.rules import evaluate_condition


def _elapsed_since(value: datetime | None) -> float | None:
    if value is None:
        return None
    if value.tzinfo is not None:
        value = value.astimezone(timezone.utc).replace(tzinfo=None)
    return (datetime.now(timezone.utc).replace(tzinfo=None) - value).total_seconds()


class AutomationService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.rules = LegacyAutomationRepository(session)
        self.devices = DeviceRepository(session)
        self.rooms = RoomRepository(session)
        self.env = EnvRepository(session)
        self.settings = SettingRepository(session)

    async def run_once(self) -> list[dict[str, Any]]:
        home = await HomeRepository(self.session).first()
        if home is None:
            return []

        rules = await self.rules.list_enabled(home.id)
        if not rules:
            return []

        rooms = {room.id: room for room in await self.rooms.list_by_home(home.id)}
        devices = [
            {
                "id": device.id,
                "name": device.name,
                "room_id": device.room_id,
                "room_name": rooms[device.room_id].name if device.room_id in rooms else None,
                "type_key": device.type_key,
                "state": device.state,
                "online": device.online,
            }
            for device in await self.devices.list_by_home(home.id)
        ]

        comfort_cfg = await self.settings.get("comfort", {})
        environment = await self.settings.get("environment", {}) or {}
        month = int(environment.get("month") or datetime.now().month)

        overrides = {
            override.device_id
            for device in devices
            if (override := await self.devices.active_override(device["id"])) is not None
        }

        summaries: list[dict[str, Any]] = []
        processed: set[tuple[int, str]] = set()

        for rule in rules:
            elapsed = _elapsed_since(rule.last_run_at)
            if elapsed is not None and elapsed < rule.cooldown_s:
                continue

            matched: list[tuple[Any, dict[str, Any]]] = []
            for room in rooms.values():
                sample = await self.env.latest(home.id, room.id)
                if sample is None:
                    continue
                env = {
                    "temperature": sample.temperature,
                    "humidity": sample.humidity,
                    "illuminance": sample.illuminance,
                    "occupancy": sample.occupancy,
                    "outdoor_temp": sample.outdoor_temp,
                }
                if evaluate_condition(rule.condition, env):
                    matched.append((room, env))

            if not matched:
                continue

            intents: list[dict[str, Any]] = []
            for room, env in matched:
                planned = plan_actions(
                    rule.actions or [],
                    devices,
                    {room.id: env},
                    comfort_cfg if isinstance(comfort_cfg, dict) else {},
                    month,
                    room_context=room.name,
                )
                for intent in planned:
                    device_id = intent.get("deviceId")
                    key = (device_id, intent.get("capability")) if device_id else None
                    if device_id in overrides:
                        intent["skip"] = True
                        intent["skipReason"] = "用户手动接管中，自动策略暂时让位"
                    elif key is not None and key in processed:
                        intent["skip"] = True
                        intent["skipReason"] = "已被更高优先级规则处理"
                    elif key is not None:
                        processed.add(key)
                    intents.append(intent)

            if not intents:
                continue

            result = await execute_plan(
                self.session,
                intents,
                actor=f"automation:{rule.key}",
                source="automation",
                progress_type="automation.event",
            )
            rule.last_run_at = utcnow()
            await self.session.commit()

            summary = {
                "type": "automation.summary",
                "ruleKey": rule.key,
                "ruleName": rule.name,
                "priority": rule.priority,
                "rooms": [room.name for room, _ in matched],
                "status": result["status"],
                "ok": result["ok"],
                "failed": result["failed"],
                "skipped": result["skipped"],
                "ts": utcnow().isoformat(),
            }
            summaries.append(summary)
            await manager.broadcast(summary)

        return summaries


async def automation_loop() -> None:
    """Background loop started from the application lifespan."""

    while True:
        try:
            async with SessionLocal() as session:
                await AutomationService(session).run_once()
        except asyncio.CancelledError:
            raise
        except Exception:  # noqa: BLE001 - keep the loop alive
            pass
        await asyncio.sleep(settings.automation_tick_s)
