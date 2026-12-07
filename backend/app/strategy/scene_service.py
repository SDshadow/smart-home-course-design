"""Scene orchestration: plan with the strategy layer, execute with the control layer."""

import asyncio
import uuid
from datetime import datetime, timezone
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.control.executor import execute_plan
from app.core.errors import ConflictError, NotFoundError
from app.core.ws import manager
from app.data.db import SessionLocal
from app.data.models import Device, Scene, SceneRun, utcnow
from app.data.repositories import (
    AuditRepository,
    DeviceRepository,
    EnvRepository,
    HomeRepository,
    RoomRepository,
    SceneRepository,
    SettingRepository,
)
from app.strategy.planner import plan_actions
from app.strategy.rules import evaluate_condition

_background_tasks: set[asyncio.Task[Any]] = set()


def _check_scene_condition(
    condition: dict[str, Any] | None,
    rooms: dict[int, str],
    env_by_room: dict[int, dict[str, Any]],
) -> tuple[bool, str]:
    """场景条件（F5「条件 + 动作集」）：任一房间满足即放行，并说明命中的房间。"""

    if not condition:
        return True, "场景未设置前置条件"
    if not env_by_room:
        return False, "暂无环境采样，无法判断场景条件"
    for room_id, env in env_by_room.items():
        if evaluate_condition(condition, env):
            return True, f"{rooms.get(room_id, '房间')} 已满足场景条件"
    return False, "当前环境未满足场景条件（温度/湿度/光照/有人）"


def _as_naive_utc(value: datetime | None) -> datetime | None:
    if value is None:
        return None
    if value.tzinfo is not None:
        return value.astimezone(timezone.utc).replace(tzinfo=None)
    return value


def _device_dict(device: Device, room_name: str | None) -> dict[str, Any]:
    return {
        "id": device.id,
        "name": device.name,
        "room_id": device.room_id,
        "room_name": room_name,
        "type_key": device.type_key,
        "state": device.state,
        "online": device.online,
    }


class SceneService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.scenes = SceneRepository(session)
        self.devices = DeviceRepository(session)
        self.rooms = RoomRepository(session)
        self.env = EnvRepository(session)
        self.settings = SettingRepository(session)
        self.audit = AuditRepository(session)

    async def start(self, scene_id: int, *, actor: str = "user") -> tuple[SceneRun, list[dict[str, Any]]]:
        scene = await self.scenes.get(scene_id)
        if scene is None:
            raise NotFoundError("场景不存在")
        if not scene.enabled:
            raise ConflictError("场景已停用")

        if scene.cooldown_s and scene.last_run_at:
            elapsed = (
                datetime.now(timezone.utc).replace(tzinfo=None) - _as_naive_utc(scene.last_run_at)
            ).total_seconds()
            if elapsed < scene.cooldown_s:
                raise ConflictError(f"场景冷却中，请 {int(scene.cooldown_s - elapsed)} 秒后再试")

        home = await HomeRepository(self.session).first()
        if home is None:
            raise NotFoundError("尚未初始化家庭数据")

        rooms = {room.id: room.name for room in await self.rooms.list_by_home(home.id)}
        devices = [
            _device_dict(device, rooms.get(device.room_id))
            for device in await self.devices.list_by_home(home.id)
        ]
        env_by_room: dict[int, dict[str, Any]] = {}
        for sample in await self.env.latest_per_room(home.id):
            if sample.room_id is not None:
                env_by_room[sample.room_id] = {
                    "temperature": sample.temperature,
                    "humidity": sample.humidity,
                    "illuminance": sample.illuminance,
                    "occupancy": sample.occupancy,
                    "outdoor_temp": sample.outdoor_temp,
                }

        comfort_cfg = await self.settings.get("comfort", {})
        environment = await self.settings.get("environment", {}) or {}
        month = int(environment.get("month") or datetime.now().month)

        satisfied, condition_note = _check_scene_condition(scene.condition, rooms, env_by_room)
        if not satisfied:
            # 条件不满足：仍然留一条执行记录，便于前端解释「为什么没动作」。
            run = await self.scenes.create_run(
                scene.id, request_id=f"scene-{scene.key}-{uuid.uuid4().hex[:12]}"
            )
            run.status = "skipped"
            run.trace = [
                {
                    "step": 0,
                    "deviceId": None,
                    "deviceName": "",
                    "capability": None,
                    "value": None,
                    "status": "skipped",
                    "message": f"条件不满足，未执行任何动作：{condition_note}",
                    "explanation": condition_note,
                    "ts": utcnow().isoformat(),
                }
            ]
            run.finished_at = utcnow()
            scene.last_run_at = utcnow()
            await self.audit.add(
                actor, "scene.skipped", f"scene:{scene.key}", {"reason": condition_note}
            )
            await self.session.commit()
            return run, []

        intents = plan_actions(
            scene.actions or [],
            devices,
            env_by_room,
            comfort_cfg if isinstance(comfort_cfg, dict) else {},
            month,
        )

        run = await self.scenes.create_run(scene.id, request_id=f"scene-{scene.key}-{uuid.uuid4().hex[:12]}")
        scene.last_run_at = utcnow()
        await self.audit.add(actor, "scene.run", f"scene:{scene.key}", {"steps": len(intents)})
        await self.session.commit()

        task = asyncio.create_task(_run_scene_background(run.id, scene.id, intents, actor, scene.name))
        _background_tasks.add(task)
        task.add_done_callback(_background_tasks.discard)
        return run, intents


async def _run_scene_background(
    run_id: int,
    scene_id: int,
    intents: list[dict[str, Any]],
    actor: str,
    scene_name: str,
) -> None:
    async with SessionLocal() as session:
        scenes = SceneRepository(session)
        run = await scenes.get_run(run_id)
        if run is None:
            return

        await manager.broadcast(
            {
                "type": "scene.progress",
                "runId": run_id,
                "sceneName": scene_name,
                "step": 0,
                "total": len(intents),
                "status": "running",
                "message": f"开始执行「{scene_name}」",
            }
        )

        result = await execute_plan(
            session,
            intents,
            actor=actor,
            source="scene",
            progress_type="scene.progress",
            run_id=run_id,
            scene_name=scene_name,
        )

        run = await scenes.get_run(run_id)
        if run is not None:
            run.status = result["status"]
            run.trace = result["trace"]
            run.finished_at = utcnow()
            await session.commit()
