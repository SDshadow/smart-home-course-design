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
    AuditRepository,
    AutomationRepository,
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


# E1：冲突仲裁按「房间 + 设备组」而不是「设备 + 能力」。
# 同一房间的空调温度、风速、开关属于同一组 HVAC，高优先级规则一旦接管，
# 低优先级规则就不能再对同组设备指手画脚，避免一条规则关空调、另一条又开。
def _intent_group(device: dict[str, Any] | None, capability: str) -> str:
    type_key = (device or {}).get("type_key") or ""
    if type_key == "ac" or capability in {"target_temp", "fan_speed", "mode"}:
        return "hvac"
    if type_key == "dehumidifier" or capability == "target_humidity":
        return "humidity"
    if type_key == "light":
        return "lighting"
    if type_key == "curtain":
        return "shade"
    return type_key or capability


class AutomationService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.rules = AutomationRepository(session)
        self.devices = DeviceRepository(session)
        self.rooms = RoomRepository(session)
        self.env = EnvRepository(session)
        self.settings = SettingRepository(session)
        self.audit = AuditRepository(session)

    async def _empty_for_s(self, home_id: int, room_id: int) -> float:
        """连续无人的秒数：从最近一条采样往回数，直到遇到「有人」为止。"""

        samples = await self.env.history(home_id, room_id, limit=400)
        if not samples or samples[0].occupancy:
            return 0.0
        oldest = samples[0].ts
        for sample in samples[1:]:
            if sample.occupancy:
                break
            oldest = sample.ts
        if oldest is None:
            return 0.0
        return max(0.0, _elapsed_since(oldest) or 0.0)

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
        processed: set[tuple[int | None, str]] = set()
        devices_by_id = {device["id"]: device for device in devices}
        empty_cache: dict[int, float] = {}

        for rule in rules:
            elapsed = _elapsed_since(rule.last_run_at)
            if elapsed is not None and elapsed < rule.cooldown_s:
                continue

            matched: list[tuple[Any, dict[str, Any]]] = []
            for room in rooms.values():
                sample = await self.env.latest(home.id, room.id)
                if sample is None:
                    continue
                if room.id not in empty_cache:
                    empty_cache[room.id] = await self._empty_for_s(home.id, room.id)
                env = {
                    "temperature": sample.temperature,
                    "humidity": sample.humidity,
                    "illuminance": sample.illuminance,
                    "occupancy": sample.occupancy,
                    "occupied": sample.occupancy,
                    "outdoor_temp": sample.outdoor_temp,
                    "empty_for_s": empty_cache[room.id],
                }
                if evaluate_condition(rule.condition, env):
                    matched.append((room, env))

            if not matched:
                continue

            intents: list[dict[str, Any]] = []
            rule_keys: set[tuple[int | None, str]] = set()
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
                    device = devices_by_id.get(device_id)
                    group = _intent_group(device, intent.get("capability") or "")
                    key = (device.get("room_id"), group) if device else None
                    if device_id in overrides:
                        intent["skip"] = True
                        intent["skipReason"] = "用户手动接管中，自动策略暂时让位"
                    elif key is not None and key in processed:
                        intent["skip"] = True
                        intent["skipReason"] = "同一房间的同类设备已被更高优先级规则接管"
                    elif key is not None:
                        rule_keys.add(key)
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
            # 同一条规则内部的多个动作属于同一意图，执行完再登记，
            # 只拦「后续更低优先级的规则」。
            processed.update(rule_keys)
            reasons = {
                (intent.get("deviceId"), intent.get("capability")): intent.get("skipReason") or ""
                for intent in intents
            }
            # E1：把「哪条规则、什么优先级、动了哪些设备、成功/跳过原因」落审计，
            # 界面据此回答「为什么自动执行 / 为什么没执行」。
            await self.audit.add(
                f"automation:{rule.key}",
                "automation.decision",
                f"rule:{rule.key}",
                {
                    "ruleName": rule.name,
                    "priority": rule.priority,
                    "rooms": [room.name for room, _ in matched],
                    "status": result["status"],
                    "ok": result["ok"],
                    "failed": result["failed"],
                    "skipped": result["skipped"],
                    "items": [
                        {
                            "deviceId": item.get("deviceId"),
                            "deviceName": item.get("deviceName"),
                            "capability": item.get("capability"),
                            "value": item.get("value"),
                            "status": item.get("status"),
                            "skipReason": reasons.get(
                                (item.get("deviceId"), item.get("capability")), ""
                            ),
                            "explanation": item.get("explanation", ""),
                        }
                        for item in result["trace"]
                    ],
                },
            )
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
