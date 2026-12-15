"""扫地机器人：户型栅格建图、避障膨胀、连通性、扫描覆盖规划与回充路径。

纯几何模块，不读写数据库；坐标系与户型文档一致（单位 cm），
rotation 为屏幕坐标下的顺时针角度（deg）。
"""

from __future__ import annotations

import heapq
import math
from collections import deque
from dataclasses import dataclass, field
from typing import Any, Iterable

GRID_CM = 5.0
ROBOT_RADIUS_CM = 17.5
ROW_SPACING_CM = 25.0
DEFAULT_WALL_THICKNESS_CM = 10.0
DOOR_CLEARANCE_CM = 2.0
# 5 格（25 cm）净空 > 机器人半径 17.5 cm，留出安全余量
INFLATE_STEPS = 5
# 灯、插座、传感器、窗帘、地毯、扫地机器人本身不算硬性家具
NON_OBSTACLE_SUBTYPES = {"light", "socket", "sensor", "curtain", "floor", "vacuum"}
# 不参与清扫的房间名称关键词（卫生间/浴室等）
EXCLUDED_ROOM_KEYWORDS = ("卫生间", "浴室", "洗手间", "厕所", "bathroom", "toilet", "restroom", "wc")


@dataclass
class Rect:
    width: float
    height: float
    rotation: float
    cx: float
    cy: float


def rect_from_obj(obj: dict[str, Any]) -> Rect:
    """家具/门/窗在平面上的矩形（width × height，中心 x,y）。"""
    return Rect(
        float(obj.get("width") or 0.0),
        float(obj.get("height") or 0.0),
        float(obj.get("rotation") or 0.0),
        float(obj.get("x") or 0.0),
        float(obj.get("y") or 0.0),
    )


def wall_rect(obj: dict[str, Any]) -> Rect:
    """墙段在平面上的条带矩形（长度 × 厚度）。"""
    x1, y1 = (obj.get("start") or [0.0, 0.0])[:2]
    x2, y2 = (obj.get("end") or [0.0, 0.0])[:2]
    length = math.hypot(x2 - x1, y2 - y1)
    thick = float(obj.get("thickness") or obj.get("depth") or DEFAULT_WALL_THICKNESS_CM)
    angle = math.degrees(math.atan2(y2 - y1, x2 - x1))
    return Rect(length, thick, angle, (x1 + x2) / 2.0, (y1 + y2) / 2.0)


def _to_local(px: float, py: float, rect: Rect) -> tuple[float, float]:
    rad = math.radians(rect.rotation)
    cos, sin = math.cos(rad), math.sin(rad)
    dx, dy = px - rect.cx, py - rect.cy
    return dx * cos + dy * sin, -dx * sin + dy * cos


def point_in_rect(px: float, py: float, rect: Rect, expand: float = 0.0) -> bool:
    if rect.width + 2 * expand <= 0 or rect.height + 2 * expand <= 0:
        return False
    lx, ly = _to_local(px, py, rect)
    return abs(lx) <= rect.width / 2.0 + expand + 1e-9 and abs(ly) <= rect.height / 2.0 + expand + 1e-9


def rect_corners(rect: Rect) -> list[tuple[float, float]]:
    rad = math.radians(rect.rotation)
    cos, sin = math.cos(rad), math.sin(rad)
    hw, hh = rect.width / 2.0, rect.height / 2.0
    out = []
    for lx, ly in ((-hw, -hh), (hw, -hh), (hw, hh), (-hw, hh)):
        out.append((rect.cx + lx * cos - ly * sin, rect.cy + lx * sin + ly * cos))
    return out


def rect_distance(px: float, py: float, rect: Rect) -> float:
    """点到旋转矩形的最短距离（矩形内为 0）。"""
    lx, ly = _to_local(px, py, rect)
    dx = max(abs(lx) - rect.width / 2.0, 0.0)
    dy = max(abs(ly) - rect.height / 2.0, 0.0)
    return math.hypot(dx, dy)


def is_hard_furniture(obj: dict[str, Any]) -> bool:
    return obj.get("type") == "furniture" and obj.get("subType") not in NON_OBSTACLE_SUBTYPES


def closest_point_on_rect(px: float, py: float, rect: Rect) -> tuple[float, float]:
    """点在旋转矩形上的最近点（点在矩形内时返回自身）。"""
    lx, ly = _to_local(px, py, rect)
    hw, hh = rect.width / 2.0, rect.height / 2.0
    lx = min(max(lx, -hw), hw)
    ly = min(max(ly, -hh), hh)
    rad = math.radians(rect.rotation)
    cos, sin = math.cos(rad), math.sin(rad)
    return rect.cx + lx * cos - ly * sin, rect.cy + lx * sin + ly * cos


def obstacle_distance(objects: Iterable[dict[str, Any]], px: float, py: float) -> float:
    """到硬性家具与墙体的最短距离（门洞处墙段视为可通行），用于测试与调试。"""
    objs = list(objects)
    doors = [rect_from_obj(o) for o in objs if o.get("type") == "door"]
    best = math.inf
    for o in objs:
        t = o.get("type")
        if t == "wall":
            r = wall_rect(o)
            nx, ny = closest_point_on_rect(px, py, r)
            if any(point_in_rect(nx, ny, d, expand=DOOR_CLEARANCE_CM + 0.5) for d in doors):
                continue
            d = rect_distance(px, py, r)
        elif is_hard_furniture(o):
            d = rect_distance(px, py, rect_from_obj(o))
        else:
            continue
        if d < best:
            best = d
    return best


@dataclass
class VacuumGrid:
    origin_x: float
    origin_y: float
    cell: float
    cols: int
    rows: int
    blocked: bytearray
    free: bytearray
    reachable: bytearray
    clearance: list[int]
    dock_x: float = 0.0
    dock_y: float = 0.0
    living_bbox: tuple[float, float, float, float] = (0.0, 0.0, 0.0, 0.0)
    total_cells: int = 0
    path: list[tuple[float, float]] = field(default_factory=list)

    def index(self, ix: int, iy: int) -> int:
        return iy * self.cols + ix

    def cell_of(self, x: float, y: float) -> tuple[int, int]:
        ix = int((x - self.origin_x) // self.cell)
        iy = int((y - self.origin_y) // self.cell)
        ix = min(max(ix, 0), self.cols - 1)
        iy = min(max(iy, 0), self.rows - 1)
        return ix, iy

    def center_of(self, ix: int, iy: int) -> tuple[float, float]:
        return (
            self.origin_x + (ix + 0.5) * self.cell,
            self.origin_y + (iy + 0.5) * self.cell,
        )

    def is_free(self, ix: int, iy: int) -> bool:
        if not (0 <= ix < self.cols and 0 <= iy < self.rows):
            return False
        return bool(self.free[self.index(ix, iy)])

    def is_reachable(self, ix: int, iy: int) -> bool:
        if not (0 <= ix < self.cols and 0 <= iy < self.rows):
            return False
        return bool(self.reachable[self.index(ix, iy)])

    def reachable_at(self, x: float, y: float) -> bool:
        ix, iy = self.cell_of(x, y)
        return self.is_reachable(ix, iy)

    @property
    def cell_area_cm2(self) -> float:
        return self.cell * self.cell

    def to_dict(self) -> dict[str, Any]:
        return {
            "originX": round(self.origin_x, 2),
            "originY": round(self.origin_y, 2),
            "cellCm": self.cell,
            "cols": self.cols,
            "rows": self.rows,
        }


def _mark_rect(
    blocked: bytearray,
    cols: int,
    rows: int,
    origin_x: float,
    origin_y: float,
    cell: float,
    rect: Rect,
    *,
    expand: float = 0.0,
    value: int = 1,
) -> None:
    if rect.width + 2 * expand <= 0 or rect.height + 2 * expand <= 0:
        return
    corners = rect_corners(Rect(rect.width + 2 * expand, rect.height + 2 * expand, rect.rotation, rect.cx, rect.cy))
    min_x = min(c[0] for c in corners)
    max_x = max(c[0] for c in corners)
    min_y = min(c[1] for c in corners)
    max_y = max(c[1] for c in corners)
    ix0 = max(0, int(math.floor((min_x - origin_x) / cell)))
    ix1 = min(cols - 1, int(math.floor((max_x - origin_x) / cell)))
    iy0 = max(0, int(math.floor((min_y - origin_y) / cell)))
    iy1 = min(rows - 1, int(math.floor((max_y - origin_y) / cell)))
    r = Rect(rect.width + 2 * expand, rect.height + 2 * expand, rect.rotation, rect.cx, rect.cy)
    for iy in range(iy0, iy1 + 1):
        cy = origin_y + (iy + 0.5) * cell
        for ix in range(ix0, ix1 + 1):
            cx = origin_x + (ix + 0.5) * cell
            if point_in_rect(cx, cy, r):
                blocked[iy * cols + ix] = value


def _clearance(blocked: bytearray, cols: int, rows: int) -> list[int]:
    """8 邻域多源 BFS：每个格子到最近障碍格子的步数。"""
    inf = 10 ** 9
    dist = [inf] * (cols * rows)
    dq: deque[int] = deque()
    for i, b in enumerate(blocked):
        if b:
            dist[i] = 0
            dq.append(i)
    while dq:
        i = dq.popleft()
        d = dist[i]
        ix = i % cols
        iy = i // cols
        for dy in (-1, 0, 1):
            ny = iy + dy
            if ny < 0 or ny >= rows:
                continue
            for dx in (-1, 0, 1):
                if dx == 0 and dy == 0:
                    continue
                nx = ix + dx
                if nx < 0 or nx >= cols:
                    continue
                j = ny * cols + nx
                if dist[j] > d + 1:
                    dist[j] = d + 1
                    dq.append(j)
    return dist


def _components(free: bytearray, cols: int, rows: int) -> tuple[list[int], list[int]]:
    """8 邻域连通分量：返回每格分量编号（-1 表示非空闲）与各分量大小。"""
    labels = [-1] * (cols * rows)
    sizes: list[int] = []
    for start in range(cols * rows):
        if not free[start] or labels[start] != -1:
            continue
        cid = len(sizes)
        count = 0
        dq = deque([start])
        labels[start] = cid
        while dq:
            i = dq.popleft()
            count += 1
            ix = i % cols
            iy = i // cols
            for dy in (-1, 0, 1):
                ny = iy + dy
                if ny < 0 or ny >= rows:
                    continue
                for dx in (-1, 0, 1):
                    if dx == 0 and dy == 0:
                        continue
                    nx = ix + dx
                    if nx < 0 or nx >= cols:
                        continue
                    j = ny * cols + nx
                    if free[j] and labels[j] == -1:
                        labels[j] = cid
                        dq.append(j)
        sizes.append(count)
    return labels, sizes


def _bbox_of(rects: Iterable[Rect]) -> tuple[float, float, float, float] | None:
    xs: list[float] = []
    ys: list[float] = []
    for r in rects:
        for cx, cy in rect_corners(r):
            xs.append(cx)
            ys.append(cy)
    if not xs:
        return None
    return min(xs), min(ys), max(xs), max(ys)


def _is_excluded_room_name(name: str) -> bool:
    """按名称判断房间是否不参与清扫（卫生间、浴室等）。"""
    text = str(name or "").strip().lower()
    if not text:
        return False
    if any(keyword in str(name or "") for keyword in EXCLUDED_ROOM_KEYWORDS):
        return True
    return any(keyword in text for keyword in ("bathroom", "toilet", "restroom", "wc"))


def _flood_outside(blocked: bytearray, cols: int, rows: int) -> bytearray:
    """从栅格四边向内 BFS，返回与屋外连通的空格（不在白色墙壁围合范围内）。"""
    outside = bytearray(cols * rows)
    queue: deque[int] = deque()
    for ix in range(cols):
        for iy in (0, rows - 1):
            i = iy * cols + ix
            if not blocked[i] and not outside[i]:
                outside[i] = 1
                queue.append(i)
    for iy in range(rows):
        for ix in (0, cols - 1):
            i = iy * cols + ix
            if not blocked[i] and not outside[i]:
                outside[i] = 1
                queue.append(i)
    while queue:
        i = queue.popleft()
        ix, iy = i % cols, i // cols
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            nx, ny = ix + dx, iy + dy
            if not (0 <= nx < cols and 0 <= ny < rows):
                continue
            j = ny * cols + nx
            if not blocked[j] and not outside[j]:
                outside[j] = 1
                queue.append(j)
    return outside


def _door_side_is_outside(
    door: Rect,
    closed: bytearray,
    outside: bytearray,
    cols: int,
    rows: int,
    origin_x: float,
    origin_y: float,
    cell: float,
) -> tuple[bool | None, bool | None]:
    """判断门的两侧是否有一侧属于屋外；无法判断返回 None。"""
    rad = math.radians(door.rotation)
    # 门矩形的局部 +y 轴（厚度方向）即穿越门洞的方向
    nx, ny = -math.sin(rad), math.cos(rad)
    results: list[bool | None] = []
    for sign in (-1.0, 1.0):
        found: bool | None = None
        for step in range(12):
            dist = door.height / 2.0 + 10.0 + step * 10.0
            px = door.cx + sign * nx * dist
            py = door.cy + sign * ny * dist
            ix = int(math.floor((px - origin_x) / cell))
            iy = int(math.floor((py - origin_y) / cell))
            if not (0 <= ix < cols and 0 <= iy < rows):
                found = True
                break
            i = iy * cols + ix
            if closed[i]:
                continue
            found = bool(outside[i])
            break
        results.append(found)
    return results[0], results[1]


def build_vacuum_map(
    floorplan: dict[str, Any],
    living_room_id: int | None,
    room_names: dict[int, str] | None = None,
) -> VacuumGrid:
    """从户型文档构建导航栅格、起始点（充电座）与覆盖路径。

    - 只清扫白色墙壁围合的室内区域，通向外部的门保持封闭；
    - 卫生间/浴室等房间（按 room_names 关键词识别）不参与清扫；
    - 起始点（充电座）优先跟随户型里的扫地机器人对象位置。
    """
    objects = list(floorplan.get("objects") or [])
    walls = [o for o in objects if o.get("type") == "wall"]
    doors = [o for o in objects if o.get("type") == "door"]
    living_objs = [
        o for o in objects
        if living_room_id is not None and o.get("roomId") == living_room_id and o.get("type") != "wall"
    ]

    wall_rects = [wall_rect(w) for w in walls]
    furniture_rects = [rect_from_obj(o) for o in objects if is_hard_furniture(o)]
    door_rects = [rect_from_obj(o) for o in doors]
    living_bbox = _bbox_of(rect_from_obj(o) for o in living_objs)

    all_bbox = _bbox_of(wall_rects + furniture_rects + [rect_from_obj(o) for o in living_objs])
    if all_bbox is None:
        all_bbox = (0.0, 0.0, 1200.0, 1500.0)
    min_x, min_y, max_x, max_y = all_bbox
    if living_bbox is None:
        living_bbox = (min_x, min_y, max_x, max_y)

    pad = 70.0
    origin_x = min_x - pad
    origin_y = min_y - pad
    world_w = (max_x - min_x) + 2 * pad
    world_h = (max_y - min_y) + 2 * pad
    cell = GRID_CM
    cols = int(math.ceil(world_w / cell))
    rows = int(math.ceil(world_h / cell))

    # 需要排除的房间（卫生间/浴室等）：其门保持封闭，房间区域整体不参与清扫
    excluded_room_ids = {
        rid for rid, name in (room_names or {}).items() if _is_excluded_room_name(name)
    }
    excluded_boxes: list[tuple[float, float, float, float]] = []
    if excluded_room_ids:
        by_room: dict[int, list[Rect]] = {}
        for o in objects:
            if o.get("type") == "wall":
                continue
            rid = o.get("roomId")
            if rid not in excluded_room_ids or "x" not in o or "y" not in o:
                continue
            by_room.setdefault(rid, []).append(rect_from_obj(o))
        for rects in by_room.values():
            box = _bbox_of(rects)
            if box is not None:
                excluded_boxes.append(box)

    # 用“墙 + 硬家具 + 全部门都关闭”的栅格判断哪些格子属于屋外
    closed = bytearray(cols * rows)
    for r in wall_rects:
        _mark_rect(closed, cols, rows, origin_x, origin_y, cell, r)
    for r in door_rects:
        _mark_rect(closed, cols, rows, origin_x, origin_y, cell, r)
    for r in furniture_rects:
        _mark_rect(closed, cols, rows, origin_x, origin_y, cell, r)
    outside = _flood_outside(closed, cols, rows)

    exterior_doors: set[int] = set()
    sealed_doors: set[int] = set()
    for idx, (door_obj, door_rect) in enumerate(zip(doors, door_rects)):
        side_a, side_b = _door_side_is_outside(
            door_rect, closed, outside, cols, rows, origin_x, origin_y, cell
        )
        if side_a is True or side_b is True:
            exterior_doors.add(idx)
        elif door_obj.get("roomId") in excluded_room_ids:
            sealed_doors.add(idx)

    blocked = bytearray(cols * rows)
    for r in wall_rects:
        _mark_rect(blocked, cols, rows, origin_x, origin_y, cell, r)
    # 虚拟围栏，防止机器人从墙缝跑到屋外
    fence_thick = 15.0
    fence_off = 14.0
    cx0 = (min_x + max_x) / 2.0
    cy0 = (min_y + max_y) / 2.0
    span_w = (max_x - min_x) + 2 * fence_off + fence_thick
    span_h = (max_y - min_y) + 2 * fence_off + fence_thick
    for r in (
        Rect(span_w, fence_thick, 0.0, cx0, min_y - fence_off),
        Rect(span_w, fence_thick, 0.0, cx0, max_y + fence_off),
        Rect(fence_thick, span_h, 0.0, min_x - fence_off, cy0),
        Rect(fence_thick, span_h, 0.0, max_x + fence_off, cy0),
    ):
        _mark_rect(blocked, cols, rows, origin_x, origin_y, cell, r)
    # 门洞只清除墙体障碍，绝不覆盖硬性家具；
    # 通向外部的门与卫生间等排除房间的门保持封闭，不清墙
    for idx, r in enumerate(door_rects):
        if idx in exterior_doors or idx in sealed_doors:
            _mark_rect(blocked, cols, rows, origin_x, origin_y, cell, r, expand=DOOR_CLEARANCE_CM, value=1)
        else:
            _mark_rect(blocked, cols, rows, origin_x, origin_y, cell, r, expand=DOOR_CLEARANCE_CM, value=0)
    for r in furniture_rects:
        _mark_rect(blocked, cols, rows, origin_x, origin_y, cell, r)

    # 屋外区域与排除房间整体标记为障碍
    for i, flag in enumerate(outside):
        if flag:
            blocked[i] = 1
    for box in excluded_boxes:
        bx0, by0, bx1, by1 = box
        ix0 = max(0, int(math.floor((bx0 - origin_x) / cell)))
        ix1 = min(cols - 1, int(math.floor((bx1 - origin_x) / cell)))
        iy0 = max(0, int(math.floor((by0 - origin_y) / cell)))
        iy1 = min(rows - 1, int(math.floor((by1 - origin_y) / cell)))
        for iy in range(iy0, iy1 + 1):
            cy = origin_y + (iy + 0.5) * cell
            if cy < by0 or cy > by1:
                continue
            row = iy * cols
            for ix in range(ix0, ix1 + 1):
                cx = origin_x + (ix + 0.5) * cell
                if bx0 <= cx <= bx1:
                    blocked[row + ix] = 1

    dist = _clearance(blocked, cols, rows)
    free = bytearray(1 if (not blocked[i] and dist[i] >= INFLATE_STEPS) else 0 for i in range(cols * rows))
    labels, sizes = _components(free, cols, rows)
    if not sizes:
        raise ValueError("户型中没有可通行的区域")

    grid = VacuumGrid(
        origin_x=origin_x,
        origin_y=origin_y,
        cell=cell,
        cols=cols,
        rows=rows,
        blocked=blocked,
        free=free,
        reachable=bytearray(cols * rows),
        clearance=dist,
        living_bbox=living_bbox,
    )

    main_cid = max(range(len(sizes)), key=lambda i: sizes[i])
    lx0, ly0, lx1, ly1 = living_bbox
    bbox_cx = (lx0 + lx1) / 2.0
    bbox_cy = (ly0 + ly1) / 2.0

    def candidates(cid: int | None) -> list[tuple[int, int, int, float]]:
        out = []
        for iy in range(rows):
            cy = origin_y + (iy + 0.5) * cell
            if cy < ly0 or cy > ly1:
                continue
            for ix in range(cols):
                i = iy * cols + ix
                if not free[i] or labels[i] != (main_cid if cid is None else cid):
                    continue
                cx = origin_x + (ix + 0.5) * cell
                if cx < lx0 or cx > lx1:
                    continue
                out.append((ix, iy, dist[i], math.hypot(cx - bbox_cx, cy - bbox_cy)))
        return out

    # 起始点优先取户型中扫地机器人对象（vacuum 家具）所在位置附近的可达格，
    # 使户型编辑里移动扫地机器人后初始位置跟着变化
    vacuum_obj = next(
        (o for o in objects if o.get("type") == "furniture" and o.get("subType") == "vacuum"),
        None,
    )
    pick = None
    if vacuum_obj is not None and vacuum_obj.get("x") is not None and vacuum_obj.get("y") is not None:
        tx, ty = float(vacuum_obj["x"]), float(vacuum_obj["y"])
        search_radius = 150.0
        ix0s = max(0, int(math.floor((tx - search_radius - origin_x) / cell)))
        ix1s = min(cols - 1, int(math.floor((tx + search_radius - origin_x) / cell)))
        iy0s = max(0, int(math.floor((ty - search_radius - origin_y) / cell)))
        iy1s = min(rows - 1, int(math.floor((ty + search_radius - origin_y) / cell)))
        best: tuple[float, int, int, int] | None = None
        for iy in range(iy0s, iy1s + 1):
            row = iy * cols
            for ix in range(ix0s, ix1s + 1):
                i = row + ix
                if labels[i] != main_cid:
                    continue
                cx, cy = grid.center_of(ix, iy)
                d = math.hypot(cx - tx, cy - ty)
                if d <= search_radius and (best is None or d < best[0]):
                    best = (d, ix, iy, i)
        if best is not None:
            pick = (best[1], best[2], dist[best[3]], best[0])

    if pick is None:
        # 起始点优先选客厅内最大净空处（离障碍最远），平局取靠近客厅中心
        living_in_main = candidates(None)
        if living_in_main:
            pick = min(living_in_main, key=lambda c: (-c[2], c[3]))
        else:
            # 客厅区域不在最大连通分量内：退回到最大连通分量中离客厅中心最近的点
            pick = None
            best_d = math.inf
            for iy in range(rows):
                for ix in range(cols):
                    if labels[iy * cols + ix] != main_cid:
                        continue
                    cx, cy = grid.center_of(ix, iy)
                    d = math.hypot(cx - bbox_cx, cy - bbox_cy)
                    if d < best_d:
                        best_d = d
                        pick = (ix, iy, dist[iy * cols + ix], d)
            if pick is None:
                raise ValueError("客厅区域不可达")
    dock_x, dock_y = grid.center_of(pick[0], pick[1])
    grid.dock_x = dock_x
    grid.dock_y = dock_y

    for i, lab in enumerate(labels):
        if lab == main_cid:
            grid.reachable[i] = 1
    grid.total_cells = sum(grid.reachable)
    grid.path = plan_coverage(grid)
    return grid


def _line_cells(grid: VacuumGrid, x1: float, y1: float, x2: float, y2: float, step: float = 2.0) -> bool:
    """线段采样点是否全部落在可通行（reachable）格内。"""
    length = math.hypot(x2 - x1, y2 - y1)
    count = max(1, int(length / step))
    for k in range(count + 1):
        t = k / count
        x = x1 + (x2 - x1) * t
        y = y1 + (y2 - y1) * t
        if not grid.reachable_at(x, y):
            return False
    return True


def _neighbors(grid: VacuumGrid, ix: int, iy: int) -> list[tuple[int, int, float]]:
    """8 邻域可通行格；对角线移动要求两侧正交格也可通行（不切角）。"""
    out: list[tuple[int, int, float]] = []
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1):
            if dx == 0 and dy == 0:
                continue
            nx, ny = ix + dx, iy + dy
            if not grid.is_reachable(nx, ny):
                continue
            if dx != 0 and dy != 0:
                if not (grid.is_reachable(ix + dx, iy) and grid.is_reachable(ix, iy + dy)):
                    continue
            out.append((nx, ny, math.hypot(dx, dy)))
    return out


def astar(
    grid: VacuumGrid,
    start: tuple[int, int],
    goal: tuple[int, int],
) -> list[tuple[int, int]]:
    """8 邻域 A*（返回网格坐标路径，含起点终点；不可达返回 []）。"""
    sx, sy = start
    gx, gy = goal
    if not grid.is_reachable(sx, sy) or not grid.is_reachable(gx, gy):
        return []
    if start == goal:
        return [start]

    def heuristic(x: int, y: int) -> float:
        dx = abs(x - gx)
        dy = abs(y - gy)
        return max(dx, dy) + (math.sqrt(2.0) - 1.0) * min(dx, dy)

    open_heap: list[tuple[float, float, tuple[int, int]]] = [(heuristic(sx, sy), 0.0, start)]
    came: dict[tuple[int, int], tuple[int, int]] = {}
    g_score: dict[tuple[int, int], float] = {start: 0.0}
    while open_heap:
        _, g_cur, current = heapq.heappop(open_heap)
        if current == goal:
            out = [current]
            while current in came:
                current = came[current]
                out.append(current)
            out.reverse()
            return out
        if g_cur > g_score.get(current, math.inf) + 1e-9:
            continue
        cx, cy = current
        for nx, ny, cost in _neighbors(grid, cx, cy):
            tentative = g_cur + cost
            nxt = (nx, ny)
            if tentative < g_score.get(nxt, math.inf) - 1e-9:
                g_score[nxt] = tentative
                came[nxt] = current
                heapq.heappush(open_heap, (tentative + heuristic(nx, ny), tentative, nxt))
    return []


def _append_route(path: list[tuple[float, float]], grid: VacuumGrid, target: tuple[float, float]) -> None:
    current = path[-1]
    if math.hypot(target[0] - current[0], target[1] - current[1]) <= 0.05:
        return
    if _line_cells(grid, current[0], current[1], target[0], target[1]):
        path.append(target)
        return
    cells = astar(grid, grid.cell_of(*current), grid.cell_of(*target))
    if not cells:
        path.append(target)
        return
    for cx, cy in cells[1:]:
        pt = grid.center_of(cx, cy)
        if math.hypot(pt[0] - path[-1][0], pt[1] - path[-1][1]) > 0.05:
            path.append(pt)


def _simplify_path(points: list[tuple[float, float]]) -> list[tuple[float, float]]:
    if len(points) <= 2:
        return points
    out: list[tuple[float, float]] = [points[0]]
    for i in range(1, len(points) - 1):
        ax, ay = out[-1]
        bx, by = points[i]
        cx, cy = points[i + 1]
        cross = (bx - ax) * (cy - ay) - (by - ay) * (cx - ax)
        if abs(cross) > 1e-6:
            out.append((bx, by))
    out.append(points[-1])
    return out


def _row_runs(grid: VacuumGrid, iy: int) -> list[tuple[int, int]]:
    runs: list[tuple[int, int]] = []
    start = -1
    for ix in range(grid.cols):
        if grid.is_reachable(ix, iy):
            if start < 0:
                start = ix
        elif start >= 0:
            runs.append((start, ix - 1))
            start = -1
    if start >= 0:
        runs.append((start, grid.cols - 1))
    return runs


def plan_coverage(grid: VacuumGrid) -> list[tuple[float, float]]:
    """蛇形扫描规划：每 25 cm 一条水平扫描行，行内按可达连续段清扫，段间 A* 连接，最终回充电座。"""
    path: list[tuple[float, float]] = [(grid.dock_x, grid.dock_y)]
    row_step = max(1, int(round(ROW_SPACING_CM / grid.cell)))
    row_indices = [iy for iy in range(row_step // 2, grid.rows, row_step) if _row_runs(grid, iy)]
    if not row_indices:
        return path
    lx0, ly0, lx1, ly1 = grid.living_bbox
    bbox_cy = (ly0 + ly1) / 2.0
    if grid.dock_y > bbox_cy:
        row_indices.reverse()
    direction = 1
    for iy in row_indices:
        runs = _row_runs(grid, iy)
        if direction < 0:
            runs.reverse()
        for ix0, ix1 in runs:
            a = grid.center_of(ix0, iy)
            b = grid.center_of(ix1, iy)
            start_pt, end_pt = (a, b) if direction > 0 else (b, a)
            _append_route(path, grid, start_pt)
            _append_route(path, grid, end_pt)
        direction = -direction
    _append_route(path, grid, (grid.dock_x, grid.dock_y))
    # 去掉完全重复的相邻点
    cleaned: list[tuple[float, float]] = []
    for pt in path:
        if not cleaned or math.hypot(pt[0] - cleaned[-1][0], pt[1] - cleaned[-1][1]) > 0.05:
            cleaned.append(pt)
    if len(cleaned) > 1 and math.hypot(cleaned[-1][0] - cleaned[0][0], cleaned[-1][1] - cleaned[0][1]) > 0.05:
        cleaned.append(cleaned[0])
    return _simplify_path(cleaned)


def path_length_cm(points: list[tuple[float, float]]) -> float:
    total = 0.0
    for i in range(1, len(points)):
        total += math.hypot(points[i][0] - points[i - 1][0], points[i][1] - points[i - 1][1])
    return total


def route_to_dock(grid: VacuumGrid, x: float, y: float) -> list[tuple[float, float]]:
    """从当前位置回到充电座的路径。"""
    path: list[tuple[float, float]] = [(x, y)]
    if math.hypot(x - grid.dock_x, y - grid.dock_y) <= 0.5:
        return [(grid.dock_x, grid.dock_y)]
    _append_route(path, grid, (grid.dock_x, grid.dock_y))
    cleaned: list[tuple[float, float]] = []
    for pt in path:
        if not cleaned or math.hypot(pt[0] - cleaned[-1][0], pt[1] - cleaned[-1][1]) > 0.05:
            cleaned.append(pt)
    return cleaned


def validate_route_points(grid: VacuumGrid, points: list[tuple[float, float]]) -> None:
    """校验导入路线点：至少 2 个、最多 2000 个、在户型范围内且位于可通行区域。"""
    if len(points) < 2:
        raise ValueError("路线至少需要 2 个点")
    if len(points) > 2000:
        raise ValueError("路线点过多（最多 2000 个）")
    max_x = grid.origin_x + grid.cols * grid.cell
    max_y = grid.origin_y + grid.rows * grid.cell
    for idx, (x, y) in enumerate(points):
        if not (math.isfinite(x) and math.isfinite(y)):
            raise ValueError(f"第 {idx + 1} 个点坐标无效")
        if not (grid.origin_x <= x <= max_x and grid.origin_y <= y <= max_y):
            raise ValueError(f"第 {idx + 1} 个点超出户型范围")
        if not grid.reachable_at(x, y):
            raise ValueError(f"第 {idx + 1} 个点不可通行（落在墙体/家具/卫生间或屋外）")


def build_route_path(grid: VacuumGrid, points: list[tuple[float, float]]) -> list[tuple[float, float]]:
    """把导入的路线点连接成可执行路径：从充电座出发，经过各路线点，遇障碍自动绕行。"""
    validate_route_points(grid, points)
    path: list[tuple[float, float]] = [(grid.dock_x, grid.dock_y)]
    for x, y in points:
        _append_route(path, grid, (float(x), float(y)))
    cleaned: list[tuple[float, float]] = []
    for pt in path:
        if not cleaned or math.hypot(pt[0] - cleaned[-1][0], pt[1] - cleaned[-1][1]) > 0.05:
            cleaned.append(pt)
    if len(cleaned) < 2:
        raise ValueError("路线点与充电座重合，无法形成清扫路径")
    return _simplify_path(cleaned)
