"""In-process device + environment simulator.

Every tick it evolves device state (temperature/humidity inertia), produces
environment samples, and broadcasts changes over WebSocket.
"""

import asyncio
import random
from datetime import datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.ws import manager
from app.data.db import SessionLocal
from app.data.models import Device, EnvSample, Room, utcnow
from app.data.repositories import DeviceRepository, SettingRepository

_tick = 0

# E1：人体存在用「停留状态机」而不是每个 tick 独立掷骰子，
# 这样「有人/无人」会成段出现，自动策略才能根据连续无人时长做判断。
# 单位是 tick（默认 3 秒一个 tick）。
PRESENCE_OCCUPIED_TICKS = (400, 1200)  # 有人在房间停留 20~60 分钟
PRESENCE_EMPTY_TICKS = (60, 240)  # 离开 3~12 分钟后可能回来

_presence: dict[int, bool] = {}
_presence_until: dict[int, int] = {}


def _next_occupancy(room_id: int, tick: int, rng: random.Random) -> bool:
    """Return whether the room is occupied now, keeping each state for a while."""

    until = _presence_until.get(room_id)
    if until is None or tick >= until:
        current = _presence.get(room_id)
        if current is None:
            state = rng.random() > 0.4
        else:
            state = not current
        _presence[room_id] = state
        low, high = PRESENCE_OCCUPIED_TICKS if state else PRESENCE_EMPTY_TICKS
        _presence_until[room_id] = tick + rng.randint(low, high)
    return bool(_presence.get(room_id, True))



def _round(value: float | None, digits: int = 2) -> float | None:
    return None if value is None else round(value, digits)


def _drift(current: float, target: float, step: float) -> float:
    if abs(target - current) <= step:
        return target
    return current + step if target > current else current - step


async def simulate_devices(session: AsyncSession) -> None:
    devices = list(await session.scalars(select(Device)))
    settings_repo = SettingRepository(session)
    environment = await settings_repo.get("environment", {}) or {}
    outdoor = float(environment.get("outdoor_temp", 30.0))
    changed: list[Device] = []

    for device in devices:
        state: dict[str, Any] = dict(device.state or {})
        before = dict(state)

        if device.type_key == "ac":
            target = float(state.get("target_temp", 26))
            current = float(state.get("current_temp", 29.0))
            if state.get("power"):
                current = _drift(current, target, 0.25)
                state["status"] = "cooling" if current > target else "maintain"
            else:
                current = _drift(current, outdoor, 0.05)
                state["status"] = "off"
            state["current_temp"] = _round(current)
            humidity = float(state.get("indoor_humidity", 60))
            state["indoor_humidity"] = _round(_drift(humidity, outdoor * 1.8, 0.4))

        elif device.type_key == "dehumidifier":
            target_h = float(state.get("target_humidity", 55))
            current_h = float(state.get("current_humidity", 68))
            if state.get("power"):
                current_h = _drift(current_h, target_h, 0.8)
                state["status"] = "dehumidifying" if current_h > target_h else "maintain"
            else:
                current_h = _drift(current_h, outdoor * 1.8, 0.2)
                state["status"] = "off"
            state["current_humidity"] = _round(current_h)

        elif device.type_key == "light":
            state["status"] = "on" if state.get("power") else "off"

        elif device.type_key == "curtain":
            opening = int(state.get("opening", 0))
            state["power"] = opening > 0
            state["status"] = "open" if opening >= 80 else ("closed" if opening <= 0 else "opening")

        if state != before:
            device.state = state
            device.reported_at = utcnow()
            changed.append(device)

            if _tick % 5 == 0:
                await DeviceRepository(session).add_log(
                    device.id, "status", state.get("status"), source="device"
                )

    await session.commit()

    for device in changed:
        await manager.broadcast(
            {
                "type": "device.state",
                "deviceId": device.id,
                "objectId": device.object_id,
                "state": device.state,
                "online": device.online,
                "reportedAt": device.reported_at.isoformat() if device.reported_at else None,
            }
        )


async def simulate_environment(session: AsyncSession, tick: int) -> None:
    settings_repo = SettingRepository(session)
    environment = await settings_repo.get("environment", {}) or {}
    override = environment.get("override", {}) if isinstance(environment.get("override"), dict) else {}

    rooms = list(await session.scalars(select(Room).order_by(Room.id)))
    devices = list(await session.scalars(select(Device)))
    devices_by_room: dict[int, list[Device]] = {}
    for device in devices:
        if device.room_id is not None:
            devices_by_room.setdefault(device.room_id, []).append(device)

    outdoor = float(override.get("outdoor_temp", environment.get("outdoor_temp", 30.0)))
    hour = datetime.now().hour
    base_light = 650.0 if 7 <= hour <= 18 else 35.0
    seed = int(environment.get("seed", 42))
    rng = random.Random(seed + tick // 6)

    for room in rooms:
        room_devices = devices_by_room.get(room.id, [])
        ac = next((d for d in room_devices if d.type_key == "ac"), None)
        dehumidifier = next((d for d in room_devices if d.type_key == "dehumidifier"), None)
        lights = [d for d in room_devices if d.type_key == "light"]

        previous = await session.scalar(
            select(EnvSample)
            .where(EnvSample.home_id == room.home_id, EnvSample.room_id == room.id)
            .order_by(EnvSample.ts.desc())
            .limit(1)
        )

        indoor = previous.temperature if previous and previous.temperature is not None else 29.0
        humidity = previous.humidity if previous and previous.humidity is not None else 65.0
        illuminance = previous.illuminance if previous and previous.illuminance is not None else base_light
        occupancy = previous.occupancy if previous and previous.occupancy is not None else True

        if override.get("temperature") is not None:
            indoor = float(override["temperature"])
        elif ac and ac.state.get("power"):
            indoor = _drift(float(indoor), float(ac.state.get("target_temp", 26)), 0.2)
        else:
            indoor = _drift(float(indoor), outdoor - 2.0, 0.06)

        if override.get("humidity") is not None:
            humidity = float(override["humidity"])
        elif dehumidifier and dehumidifier.state.get("power"):
            humidity = _drift(float(humidity), float(dehumidifier.state.get("target_humidity", 55)), 0.7)
        else:
            humidity = _drift(float(humidity), outdoor * 1.8, 0.15)

        if override.get("illuminance") is not None:
            illuminance = float(override["illuminance"])
        else:
            lights_on = any(light.state.get("power") for light in lights)
            illuminance = _drift(float(illuminance), base_light + (220 if lights_on else 0), 40)

        if override.get("occupancy") is not None:
            occupancy = bool(override["occupancy"])
        elif environment.get("auto_occupancy", True):
            occupancy = _next_occupancy(room.id, tick, rng)

        session.add(
            EnvSample(
                home_id=room.home_id,
                room_id=room.id,
                temperature=_round(indoor, 1),
                humidity=_round(humidity, 1),
                illuminance=_round(illuminance, 0),
                occupancy=occupancy,
                outdoor_temp=outdoor,
            )
        )

        # Read-only sensor devices mirror the room environment.
        for device in room_devices:
            if device.type_key == "sensor":
                device.state = {
                    **device.state,
                    "temperature": _round(indoor, 1),
                    "humidity": _round(humidity, 1),
                    "illuminance": _round(illuminance, 0),
                    "occupancy": occupancy,
                }
                device.reported_at = utcnow()

        await manager.broadcast(
            {
                "type": "env.latest",
                "roomId": room.id,
                "roomName": room.name,
                "temperature": _round(indoor, 1),
                "humidity": _round(humidity, 1),
                "illuminance": _round(illuminance, 0),
                "occupancy": occupancy,
                "outdoorTemp": outdoor,
                "ts": utcnow().isoformat(),
            }
        )

    await session.commit()


async def simulator_loop() -> None:
    global _tick
    while True:
        try:
            async with SessionLocal() as session:
                await simulate_devices(session)
                await simulate_environment(session, _tick)
            _tick += 1
        except asyncio.CancelledError:
            raise
        except Exception:  # noqa: BLE001 - keep the simulator alive
            pass
        await asyncio.sleep(settings.simulator_tick_s)
