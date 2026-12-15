"""扫地机器人运行时状态机与模拟清扫循环。

- 初始位置固定在客厅（由户型与房间名自动计算）；
- 清扫过程在服务端按路径推进，记录轨迹、覆盖面积、电量与耗时；
- 前端通过 RAG 接口轮询 / WebSocket 广播观察状态。
"""

from __future__ import annotations

import asyncio
import math
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import ws
from app.core.config import settings
from app.data.models import Device, Home, utcnow
from app.data.repositories import FloorplanRepository, RoomRepository, SettingRepository
from app.device import vacuum as planner
from app.device.mqtt_bridge import mqtt_bridge

ACTIVE_STATUSES = ("cleaning", "returning")
STATUS_LABELS = {
    "idle": "待机",
    "cleaning": "清扫中",
    "paused": "已暂停",
    "returning": "回充中",
    "docked": "已回到起始位",
    "error": "故障",
}
LOW_BATTERY_PERCENT = 15.0
BATTERY_PER_METER = 0.03
TRAIL_POINT_GAP_CM = 18.0
MAX_TRAIL_POINTS = 3000


@dataclass
class VacuumSession:
    home_id: int
    revision: int
    grid: planner.VacuumGrid
    living_room: str = "客厅"
    status: str = "idle"
    position: tuple[float, float] = (0.0, 0.0)
    heading: float = 0.0
    battery: float = 100.0
    speed: float = 300.0
    planned_path: list[tuple[float, float]] = field(default_factory=list)
    path: list[tuple[float, float]] = field(default_factory=list)
    path_index: int = 1
    traveled: float = 0.0
    cleaned: bytearray = field(default_factory=bytearray)
    cleaned_cells: int = 0
    trail: list[tuple[float, float]] = field(default_factory=list)
    started_at: datetime | None = None
    finished_at: datetime | None = None
    paused_from: str | None = None
    completed: bool = False
    error: str | None = None
    route_source: str = "auto"
    route_name: str | None = None
    route_points: int = 0
    route_error: str | None = None
    updated_at: datetime | None = None


_sessions: dict[int, VacuumSession] = {}


def now() -> datetime:
    return datetime.now(timezone.utc)


def _route_key(home_id: int) -> str:
    return f"vacuum_route:{home_id}"


def _normalize_route(raw: Any) -> tuple[str | None, list[tuple[float, float]]]:
    """解析路线图数据（{name, points} 或 GeoJSON LineString 的 coordinates）。"""
    if not isinstance(raw, dict):
        raise ValueError("路线数据格式不正确")
    points = raw.get("points")
    if points is None and raw.get("type") == "LineString":
        points = raw.get("coordinates")
    if not isinstance(points, list) or not points:
        raise ValueError("路线至少需要 2 个点")
    if len(points) > 2000:
        raise ValueError("路线点过多（最多 2000 个）")
    out: list[tuple[float, float]] = []
    for p in points:
        if isinstance(p, dict):
            x, y = p.get("x"), p.get("y")
        elif isinstance(p, (list, tuple)) and len(p) >= 2:
            x, y = p[0], p[1]
        else:
            raise ValueError("路线点格式应为 [x, y]")
        try:
            fx, fy = float(x), float(y)
        except (TypeError, ValueError) as exc:
            raise ValueError("路线点坐标必须是数字") from exc
        if not (math.isfinite(fx) and math.isfinite(fy)):
            raise ValueError("路线点坐标无效")
        out.append((fx, fy))
    if len(out) < 2:
        raise ValueError("路线至少需要 2 个点")
    name = raw.get("name")
    name = str(name).strip()[:64] if name else None
    return name or None, out


async def _build_session(server_session: AsyncSession, home: Home) -> VacuumSession:
    floorplan = await FloorplanRepository(server_session).get_by_home(home.id)
    if floorplan is None:
        raise ValueError("该家庭还没有户型平面图")
    rooms = await RoomRepository(server_session).list_by_home(home.id)
    living = next((r for r in rooms if r.name == "客厅"), rooms[0] if rooms else None)
    living_id = living.id if living else None
    room_names = {room.id: room.name for room in rooms}
    objects = list((floorplan.data or {}).get("objects") or [])
    vacuum_obj = next(
        (o for o in objects if o.get("type") == "furniture" and o.get("subType") == "vacuum"),
        None,
    )
    living_name = living.name if living else "客厅"
    if vacuum_obj is not None:
        room_id = vacuum_obj.get("roomId")
        if room_id is not None:
            room = next((r for r in rooms if r.id == room_id), None)
            if room is not None:
                living_name = room.name
    grid = await asyncio.to_thread(planner.build_vacuum_map, floorplan.data, living_id, room_names)

    auto_path = list(grid.path) if len(grid.path) >= 2 else [(grid.dock_x, grid.dock_y)]
    chosen_path = auto_path
    route_source = "auto"
    route_name: str | None = None
    route_points = 0
    route_error: str | None = None
    route_setting = await SettingRepository(server_session).get(_route_key(home.id))
    if isinstance(route_setting, dict) and route_setting.get("points"):
        try:
            stored_name, stored_points = _normalize_route(route_setting)
            custom_path = planner.build_route_path(grid, stored_points)
            if len(custom_path) >= 2:
                chosen_path = custom_path
                route_source = "custom"
                route_name = stored_name or "自定义路线"
                route_points = len(stored_points)
        except ValueError as exc:
            route_error = str(exc)

    sess = VacuumSession(
        home_id=home.id,
        revision=int(floorplan.revision or 0),
        grid=grid,
        living_room=living_name,
        status="idle",
        position=(grid.dock_x, grid.dock_y),
        heading=0.0,
        battery=100.0,
        speed=float(settings.vacuum_speed_cm_s),
        planned_path=list(chosen_path),
        path=list(chosen_path),
        path_index=1 if len(chosen_path) >= 2 else 0,
        cleaned=bytearray(len(grid.reachable)),
        trail=[(grid.dock_x, grid.dock_y)],
        route_source=route_source,
        route_name=route_name,
        route_points=route_points,
        route_error=route_error,
    )
    sess.updated_at = now()
    return sess


async def get_session(server_session: AsyncSession, home: Home) -> VacuumSession:
    """获取家庭当前扫地机会话；户型修改（revision 变化）后自动重建。"""
    current = _sessions.get(home.id)
    floorplan = await FloorplanRepository(server_session).get_by_home(home.id)
    if floorplan is None:
        raise ValueError("该家庭还没有户型平面图")
    if current is not None and current.revision == int(floorplan.revision or 0):
        return current
    new_session = await _build_session(server_session, home)
    _sessions[home.id] = new_session
    return new_session


def get_cached_session(home_id: int) -> VacuumSession | None:
    return _sessions.get(home_id)


def _mark_disk(sess: VacuumSession, x: float, y: float) -> None:
    grid = sess.grid
    r_cells = int(math.ceil(planner.ROBOT_RADIUS_CM / grid.cell)) + 1
    ix0, iy0 = grid.cell_of(x, y)
    for iy in range(max(0, iy0 - r_cells), min(grid.rows, iy0 + r_cells + 1)):
        cy = grid.origin_y + (iy + 0.5) * grid.cell
        for ix in range(max(0, ix0 - r_cells), min(grid.cols, ix0 + r_cells + 1)):
            i = iy * grid.cols + ix
            if not grid.reachable[i] or sess.cleaned[i]:
                continue
            cx = grid.origin_x + (ix + 0.5) * grid.cell
            if math.hypot(cx - x, cy - y) <= planner.ROBOT_RADIUS_CM:
                sess.cleaned[i] = 1
                sess.cleaned_cells += 1


def _record_trail(sess: VacuumSession, x: float, y: float) -> None:
    if not sess.trail:
        sess.trail.append((x, y))
        return
    lx, ly = sess.trail[-1]
    if math.hypot(x - lx, y - ly) >= TRAIL_POINT_GAP_CM:
        sess.trail.append((x, y))
        if len(sess.trail) > MAX_TRAIL_POINTS:
            del sess.trail[: len(sess.trail) - MAX_TRAIL_POINTS]


def _move_to(sess: VacuumSession, x: float, y: float) -> None:
    """从当前位置沿直线移动到 (x, y)，沿途标记清扫与轨迹。"""
    px, py = sess.position
    dist = math.hypot(x - px, y - py)
    if dist <= 1e-9:
        return
    samples = max(1, int(math.ceil(dist / 2.0)))
    for k in range(1, samples + 1):
        t = k / samples
        sx = px + (x - px) * t
        sy = py + (y - py) * t
        _mark_disk(sess, sx, sy)
        _record_trail(sess, sx, sy)
    sess.heading = math.degrees(math.atan2(y - py, x - px))
    sess.position = (x, y)
    sess.traveled += dist
    sess.battery = max(0.0, sess.battery - dist / 100.0 * BATTERY_PER_METER)
    sess.updated_at = now()


def _begin_return(sess: VacuumSession) -> None:
    route = planner.route_to_dock(sess.grid, sess.position[0], sess.position[1])
    sess.path = route if len(route) >= 1 else [(sess.grid.dock_x, sess.grid.dock_y)]
    sess.path_index = 1 if len(sess.path) > 1 else 0
    sess.status = "returning"
    sess.paused_from = None
    if len(sess.path) <= 1:
        sess.position = (sess.grid.dock_x, sess.grid.dock_y)
        sess.status = "docked"
        sess.finished_at = now()


def _finish_path(sess: VacuumSession) -> None:
    if sess.status == "cleaning":
        sess.completed = True
        if math.hypot(sess.position[0] - sess.grid.dock_x, sess.position[1] - sess.grid.dock_y) <= 1.0:
            sess.status = "docked"
            sess.finished_at = now()
        else:
            _begin_return(sess)
    elif sess.status in ("returning", "paused"):
        was_paused = sess.status == "paused"
        sess.status = "docked"
        sess.finished_at = now()
        if was_paused:
            sess.paused_from = None
    sess.updated_at = now()


def advance(home_id: int, dt_seconds: float) -> bool:
    """推进清扫模拟 dt 秒（同步、供循环与单测使用）。仍在运动中返回 True。"""
    sess = _sessions.get(home_id)
    if sess is None or sess.status not in ACTIVE_STATUSES:
        return False
    if dt_seconds <= 0:
        return True
    remaining = float(sess.speed) * dt_seconds
    while remaining > 1e-9 and sess.path_index < len(sess.path):
        tx, ty = sess.path[sess.path_index]
        px, py = sess.position
        d = math.hypot(tx - px, ty - py)
        if d <= 1e-9:
            sess.path_index += 1
            continue
        step = min(remaining, d)
        ux, uy = (tx - px) / d, (ty - py) / d
        nx, ny = px + ux * step, py + uy * step
        _move_to(sess, nx, ny)
        remaining -= step
        if step >= d - 1e-9:
            sess.path_index += 1
        if sess.status == "cleaning" and sess.battery <= LOW_BATTERY_PERCENT:
            sess.error = "电量低，已自动回充"
            _begin_return(sess)
            break
    if sess.status in ACTIVE_STATUSES and sess.path_index >= len(sess.path):
        _finish_path(sess)
    return sess.status in ACTIVE_STATUSES


def start(home_id: int, speed: float | None = None) -> VacuumSession:
    sess = _sessions.get(home_id)
    if sess is None:
        raise ValueError("扫地机尚未初始化")
    if speed is not None:
        sess.speed = min(max(float(speed), 50.0), 800.0)
    grid = sess.grid
    sess.cleaned = bytearray(len(grid.reachable))
    sess.cleaned_cells = 0
    sess.trail = [(grid.dock_x, grid.dock_y)]
    sess.position = (grid.dock_x, grid.dock_y)
    sess.heading = 0.0
    sess.battery = 100.0
    sess.traveled = 0.0
    sess.started_at = now()
    sess.finished_at = None
    sess.paused_from = None
    sess.completed = False
    sess.error = None
    base_path = sess.planned_path if len(sess.planned_path) >= 2 else grid.path
    sess.path = list(base_path) if len(base_path) >= 2 else [(grid.dock_x, grid.dock_y)]
    sess.path_index = 1 if len(sess.path) > 1 else 0
    sess.status = "cleaning" if len(sess.path) > 1 else "docked"
    if sess.status == "docked":
        sess.finished_at = now()
        sess.completed = True
    sess.updated_at = now()
    return sess


def pause(home_id: int) -> VacuumSession:
    sess = _sessions.get(home_id)
    if sess is None:
        raise ValueError("扫地机尚未初始化")
    if sess.status in ACTIVE_STATUSES:
        sess.paused_from = sess.status
        sess.status = "paused"
        sess.updated_at = now()
    return sess


def resume(home_id: int) -> VacuumSession:
    sess = _sessions.get(home_id)
    if sess is None:
        raise ValueError("扫地机尚未初始化")
    if sess.status == "paused":
        sess.status = sess.paused_from or "cleaning"
        sess.paused_from = None
        sess.updated_at = now()
    return sess


def dock(home_id: int) -> VacuumSession:
    sess = _sessions.get(home_id)
    if sess is None:
        raise ValueError("扫地机尚未初始化")
    if sess.status in ("cleaning", "paused", "returning"):
        sess.paused_from = None
        if math.hypot(sess.position[0] - sess.grid.dock_x, sess.position[1] - sess.grid.dock_y) <= 1.0:
            sess.path = [(sess.grid.dock_x, sess.grid.dock_y)]
            sess.path_index = 0
            sess.status = "docked"
            sess.finished_at = now()
        else:
            _begin_return(sess)
        sess.updated_at = now()
    return sess


def _iso(value: datetime | None) -> str | None:
    if value is None:
        return None
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def serialize(sess: VacuumSession, details: bool = True) -> dict[str, Any]:
    grid = sess.grid
    total = max(1, int(grid.total_cells))
    coverage = min(1.0, sess.cleaned_cells / total)
    cell_area = grid.cell_area_cm2
    duration = 0.0
    if sess.started_at is not None:
        end = sess.finished_at or now()
        start_at = sess.started_at
        if start_at.tzinfo is None:
            start_at = start_at.replace(tzinfo=timezone.utc)
        duration = max(0.0, (end - start_at).total_seconds())
    path_length = planner.path_length_cm(sess.path)
    walked = 0.0
    for i in range(1, min(sess.path_index, len(sess.path))):
        walked += math.hypot(
            sess.path[i][0] - sess.path[i - 1][0],
            sess.path[i][1] - sess.path[i - 1][1],
        )
    progress = 1.0 if path_length <= 0 else min(1.0, walked / path_length)
    data: dict[str, Any] = {
        "homeId": sess.home_id,
        "status": sess.status,
        "statusLabel": STATUS_LABELS.get(sess.status, sess.status),
        "livingRoom": sess.living_room,
        "position": {"x": round(sess.position[0], 2), "y": round(sess.position[1], 2)},
        "heading": round(sess.heading, 2),
        "battery": round(sess.battery, 1),
        "coverage": round(coverage, 4),
        "cleanedCells": int(sess.cleaned_cells),
        "totalCells": int(grid.total_cells),
        "cleanedAreaM2": round(sess.cleaned_cells * cell_area / 10000.0, 2),
        "totalAreaM2": round(grid.total_cells * cell_area / 10000.0, 2),
        "distanceM": round(sess.traveled / 100.0, 2),
        "durationS": round(duration, 1),
        "progress": round(progress, 4),
        "speedCmS": round(sess.speed, 1),
        "dock": {"x": round(grid.dock_x, 2), "y": round(grid.dock_y, 2)},
        "route": {
            "source": sess.route_source,
            "name": sess.route_name,
            "points": int(sess.route_points),
            "error": sess.route_error,
        },
        "grid": grid.to_dict(),
        "completed": bool(sess.completed),
        "error": sess.error,
        "startedAt": _iso(sess.started_at),
        "finishedAt": _iso(sess.finished_at),
        "updatedAt": _iso(sess.updated_at),
    }
    if details:
        data["trail"] = [[round(x, 1), round(y, 1)] for x, y in sess.trail]
        data["path"] = [[round(x, 1), round(y, 1)] for x, y in sess.path]
    return data


async def state(home: Home, server_session: AsyncSession) -> dict[str, Any]:
    sess = await get_session(server_session, home)
    return serialize(sess, details=True)


async def get_route(server_session: AsyncSession, home_id: int) -> dict[str, Any]:
    raw = await SettingRepository(server_session).get(_route_key(home_id))
    if not isinstance(raw, dict) or not raw.get("points"):
        return {"name": None, "points": [], "active": False}
    return {
        "name": raw.get("name") or "自定义路线",
        "points": raw.get("points") or [],
        "active": True,
    }


async def save_route(
    server_session: AsyncSession, home: Home, payload: dict[str, Any]
) -> dict[str, Any]:
    """导入路线图：校验后保存到 AppSetting，并重建会话使路线立即生效。"""
    name, points = _normalize_route(payload)
    sess = await get_session(server_session, home)
    grid = sess.grid
    planner.build_route_path(grid, points)  # 校验可达性并确认能生成可行路径
    store = {
        "name": name or "自定义路线",
        "points": [[round(x, 2), round(y, 2)] for x, y in points],
    }
    await SettingRepository(server_session).set(_route_key(home.id), store)
    await server_session.commit()
    _sessions.pop(home.id, None)
    return {"name": store["name"], "points": store["points"], "active": True}


async def delete_route(server_session: AsyncSession, home: Home) -> dict[str, Any]:
    await SettingRepository(server_session).delete(_route_key(home.id))
    await server_session.commit()
    _sessions.pop(home.id, None)
    return {"name": None, "points": [], "active": False}


def device_state(sess: VacuumSession) -> dict[str, Any]:
    """把运行会话压缩成 Device.state / 实体属性使用的扁平字典。"""
    data = serialize(sess, details=False)
    data.pop("homeId", None)
    data.pop("grid", None)
    return data


async def persist_device_state(
    server_session: AsyncSession, home_id: int, sess: VacuumSession
) -> Device | None:
    """把扫地机状态写回 Device 行并同步到实体，供实体页/3D 全景展示。"""
    from app.data.entities import sync_device_entities

    device = await server_session.scalar(
        select(Device).where(Device.home_id == home_id, Device.type_key == "vacuum").limit(1)
    )
    if device is None:
        return None
    device.state = device_state(sess)
    device.online = True
    device.reported_at = utcnow()
    entities = await sync_device_entities(server_session, device, source="vacuum")
    await server_session.commit()
    for entity in entities:
        try:
            mqtt_bridge.publish_entity(entity, device)
        except Exception:
            pass
    await ws.manager.broadcast(
        {
            "type": "device.state",
            "deviceId": device.id,
            "objectId": device.object_id,
            "state": device.state,
            "online": device.online,
            "reportedAt": _iso(device.reported_at),
        }
    )
    return device


async def broadcast(home_id: int, details: bool = False) -> None:
    sess = _sessions.get(home_id)
    if sess is None:
        return
    try:
        await ws.manager.broadcast({"type": "vacuum.state", "state": serialize(sess, details=details)})
    except Exception:
        # 广播失败不影响控制接口
        pass


async def vacuum_loop() -> None:
    """清扫循环：每 vacuum_tick_s 秒推进一次并广播（可由配置关闭）。"""
    from app.data.db import SessionLocal

    interval = max(0.05, float(settings.vacuum_tick_s))
    loop = asyncio.get_running_loop()
    last_persist: dict[int, float] = {}
    while True:
        await asyncio.sleep(interval)
        for home_id, sess in list(_sessions.items()):
            if sess.status not in ACTIVE_STATUSES:
                continue
            try:
                advance(home_id, interval)
            except Exception:
                sess.status = "error"
                sess.error = "模拟推进失败"
                sess.updated_at = now()
            await broadcast(home_id, details=False)
            mono = loop.time()
            if mono - last_persist.get(home_id, 0.0) >= 1.0 or sess.status not in ACTIVE_STATUSES:
                last_persist[home_id] = mono
                try:
                    async with SessionLocal() as db:
                        await persist_device_state(db, home_id, sess)
                except Exception:
                    pass
