import math

import pytest
from fastapi.testclient import TestClient

from app.device import vacuum as planner
from app.device import vacuum_service
from app.main import app


@pytest.fixture(autouse=True)
def _fresh_vacuum_sessions():
    vacuum_service._sessions.clear()
    yield
    vacuum_service._sessions.clear()


def _login(client: TestClient, username: str = "admin", password: str = "admin123") -> dict[str, str]:
    response = client.post("/api/auth/login", json={"username": username, "password": password})
    assert response.status_code == 200
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def _living_bbox(objects: list[dict], living_id: int) -> tuple[float, float, float, float]:
    xs: list[float] = []
    ys: list[float] = []
    for obj in objects:
        if obj.get("type") == "wall" or obj.get("roomId") != living_id:
            continue
        if "x" not in obj or "y" not in obj:
            continue
        for cx, cy in planner.rect_corners(planner.rect_from_obj(obj)):
            xs.append(cx)
            ys.append(cy)
    assert xs, "客厅没有家具对象"
    return min(xs), min(ys), max(xs), max(ys)


def test_vacuum_starts_in_living_room_and_avoids_furniture():
    with TestClient(app) as client:
        headers = _login(client)
        floorplan = client.get("/api/floorplan", headers=headers).json()
        rooms = client.get("/api/rooms", headers=headers).json()
        living = next(room for room in rooms if room["name"] == "客厅")
        objects = floorplan["data"]["objects"]

        response = client.get("/api/vacuum/state", headers=headers)
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "idle"
        assert data["livingRoom"] == "客厅"
        dock = data["dock"]
        lx0, ly0, lx1, ly1 = _living_bbox(objects, living["id"])
        assert lx0 <= dock["x"] <= lx1
        assert ly0 <= dock["y"] <= ly1
        # 初始位置即客厅内的充电座
        assert data["position"] == dock
        assert data["trail"] == [[dock["x"], dock["y"]]]

        # 规划路径：每段采样都与硬性家具/墙体保持机器人半径以上的距离
        path = data["path"]
        assert len(path) > 50
        assert path[0] == [dock["x"], dock["y"]]
        assert path[-1] == [dock["x"], dock["y"]]
        for i in range(1, len(path)):
            x1, y1 = path[i - 1]
            x2, y2 = path[i]
            distance = math.hypot(x2 - x1, y2 - y1)
            samples = max(1, int(distance / 3.0))
            for k in range(samples + 1):
                t = k / samples
                x = x1 + (x2 - x1) * t
                y = y1 + (y2 - y1) * t
                clearance = planner.obstacle_distance(objects, x, y)
                assert clearance >= planner.ROBOT_RADIUS_CM - 0.5, f"路径点过近: ({x:.1f},{y:.1f}) = {clearance:.1f}cm"

        # 覆盖路径要进入客厅之外的房间，而不是只在客厅打转
        outside = 0
        for x, y in path:
            if not (lx0 <= x <= lx1 and ly0 <= y <= ly1):
                outside += 1
        assert outside > 100


def test_vacuum_cleans_home_and_returns_to_dock():
    with TestClient(app) as client:
        headers = _login(client)
        initial = client.get("/api/vacuum/state", headers=headers).json()
        home_id = initial["homeId"]

        started = client.post("/api/vacuum/start", headers=headers, json={"speed": 800})
        assert started.status_code == 200
        body = started.json()
        assert body["status"] == "cleaning"
        assert body["position"] == initial["dock"]
        assert body["coverage"] == 0

        session = vacuum_service.get_cached_session(home_id)
        assert session is not None
        for _ in range(20000):
            if session.status == "docked":
                break
            vacuum_service.advance(home_id, 0.5)
        assert session.status == "docked"

        final = client.get("/api/vacuum/state", headers=headers).json()
        assert final["status"] == "docked"
        assert final["completed"] is True
        assert final["coverage"] >= 0.9
        assert final["position"] == final["dock"]
        assert final["distanceM"] > 50
        assert final["durationS"] > 0
        assert final["battery"] < 100
        assert final["cleanedAreaM2"] > 50
        assert len(final["trail"]) > 10
        # 清扫过程中没有进入硬性家具/墙体（门洞除外）
        objects = client.get("/api/floorplan", headers=headers).json()["data"]["objects"]
        for x, y in final["trail"]:
            assert planner.obstacle_distance(objects, x, y) >= planner.ROBOT_RADIUS_CM - 1.5


def test_vacuum_pause_resume_and_dock():
    with TestClient(app) as client:
        headers = _login(client)
        initial = client.get("/api/vacuum/state", headers=headers).json()
        home_id = initial["homeId"]
        client.post("/api/vacuum/start", headers=headers, json={"speed": 300})
        session = vacuum_service.get_cached_session(home_id)
        assert session is not None

        vacuum_service.advance(home_id, 1.0)
        position_before_pause = session.position
        paused = client.post("/api/vacuum/pause", headers=headers)
        assert paused.status_code == 200
        assert paused.json()["status"] == "paused"
        vacuum_service.advance(home_id, 2.0)
        assert session.position == position_before_pause

        resumed = client.post("/api/vacuum/resume", headers=headers)
        assert resumed.status_code == 200
        assert resumed.json()["status"] == "cleaning"
        vacuum_service.advance(home_id, 1.0)
        assert session.position != position_before_pause

        dock = client.post("/api/vacuum/dock", headers=headers)
        assert dock.status_code == 200
        assert dock.json()["status"] in ("returning", "docked")
        for _ in range(10000):
            if session.status == "docked":
                break
            vacuum_service.advance(home_id, 0.5)
        assert session.status == "docked"
        assert math.hypot(
            session.position[0] - initial["dock"]["x"],
            session.position[1] - initial["dock"]["y"],
        ) <= 1.0


def test_guest_cannot_control_vacuum():
    with TestClient(app) as client:
        headers = _login(client, "guest", "guest123")
        state = client.get("/api/vacuum/state", headers=headers)
        assert state.status_code == 200
        started = client.post("/api/vacuum/start", headers=headers, json={})
        assert started.status_code == 403
        paused = client.post("/api/vacuum/pause", headers=headers)
        assert paused.status_code == 403


def test_vacuum_entity_and_device_state_follow_session():
    with TestClient(app) as client:
        headers = _login(client)

        listing = client.get("/api/entities", params={"domain": "vacuum"}, headers=headers).json()
        entity = next(item for item in listing["items"] if item["entityId"] == "vacuum.vacuum_1")
        assert entity["domain"] == "vacuum"
        assert entity["name"] == "扫地机器人"

        devices = client.get("/api/devices", headers=headers).json()["items"]
        device = next(item for item in devices if item.get("typeKey") == "vacuum")
        assert device["objectId"] == "vacuum-1"
        assert device["roomName"] == "客厅"

        started = client.post(
            "/api/entities/vacuum.vacuum_1/commands",
            headers=headers,
            json={"service": "start", "data": {}},
        )
        assert started.status_code == 200, started.text
        body = started.json()
        assert body["command"]["status"] == "ok"
        assert body["entity"]["state"] == "cleaning"

        refreshed = client.get("/api/entities/vacuum.vacuum_1", headers=headers).json()
        assert refreshed["state"] == "cleaning"
        assert refreshed["attributes"]["status_label"] == "清扫中"
        assert refreshed["attributes"]["living_room"] == "客厅"

        device_after = next(
            item
            for item in client.get("/api/devices", headers=headers).json()["items"]
            if item.get("typeKey") == "vacuum"
        )
        assert device_after["state"]["status"] == "cleaning"

        paused = client.post(
            "/api/entities/vacuum.vacuum_1/commands",
            headers=headers,
            json={"service": "pause", "data": {}},
        )
        assert paused.status_code == 200
        assert paused.json()["entity"]["state"] == "paused"

        resumed = client.post(
            "/api/entities/vacuum.vacuum_1/commands",
            headers=headers,
            json={"service": "resume", "data": {}},
        )
        assert resumed.status_code == 200
        assert resumed.json()["entity"]["state"] == "cleaning"

        docked = client.post(
            "/api/entities/vacuum.vacuum_1/commands",
            headers=headers,
            json={"service": "dock", "data": {}},
        )
        assert docked.status_code == 200
        assert docked.json()["entity"]["state"] in ("returning", "docked")


def test_vacuum_page_action_updates_entity_state():
    with TestClient(app) as client:
        headers = _login(client)
        client.get("/api/vacuum/state", headers=headers)
        started = client.post("/api/vacuum/start", headers=headers, json={"speed": 300})
        assert started.status_code == 200
        entity = client.get("/api/entities/vacuum.vacuum_1", headers=headers).json()
        assert entity["state"] == "cleaning"
        assert entity["attributes"]["battery"] == 100.0
        assert entity["attributes"]["living_room"] == "客厅"

        paused = client.post("/api/vacuum/pause", headers=headers)
        assert paused.status_code == 200
        entity = client.get("/api/entities/vacuum.vacuum_1", headers=headers).json()
        assert entity["state"] == "paused"


def test_vacuum_route_stays_inside_home_and_skips_bathrooms():
    with TestClient(app) as client:
        headers = _login(client)
        floorplan = client.get("/api/floorplan", headers=headers).json()
        rooms = client.get("/api/rooms", headers=headers).json()
        objects = floorplan["data"]["objects"]
        names = {room["id"]: room["name"] for room in rooms}
        living = next(room for room in rooms if room["name"] == "客厅")
        grid = planner.build_vacuum_map(floorplan["data"], living["id"], names)

        # 白色外墙之外（厨房上方、右侧外部）不应是可通行区域
        for x, y in ((900, 50), (820, 30), (1150, 200), (1150, 350)):
            assert not grid.reachable_at(x, y), f"屋外点不应可达: ({x},{y})"

        # 卫生间整体不参与清扫
        bath_rooms = [room for room in rooms if "卫生间" in room["name"]]
        assert bath_rooms
        bath_ids = {room["id"] for room in bath_rooms}
        for room in bath_rooms:
            xs: list[float] = []
            ys: list[float] = []
            for obj in objects:
                if obj.get("type") == "wall" or obj.get("roomId") != room["id"]:
                    continue
                if "x" not in obj or "y" not in obj:
                    continue
                for cx, cy in planner.rect_corners(planner.rect_from_obj(obj)):
                    xs.append(cx)
                    ys.append(cy)
            if not xs:
                continue
            for y in range(int(min(ys)), int(max(ys)) + 1, 10):
                for x in range(int(min(xs)), int(max(xs)) + 1, 10):
                    assert not grid.reachable_at(x, y), f"卫生间区域不应可达: ({x},{y})"

        # 规划路径不出家门、不进入卫生间
        bath_objs = [
            obj for obj in objects
            if obj.get("roomId") in bath_ids and obj.get("type") != "wall" and "x" in obj
        ]
        corner_xs: list[float] = []
        corner_ys: list[float] = []
        for obj in bath_objs:
            for cx, cy in planner.rect_corners(planner.rect_from_obj(obj)):
                corner_xs.append(cx)
                corner_ys.append(cy)
        bx0 = min(corner_xs) if corner_xs else 0
        bx1 = max(corner_xs) if corner_xs else 0
        by0 = min(corner_ys) if corner_ys else 0
        by1 = max(corner_ys) if corner_ys else 0
        for x, y in grid.path:
            assert not (x > 800 and y < 100), f"路径出了家门（右上）: ({x},{y})"
            assert not (x > 1092 and y < 380), f"路径出了家门（右侧）: ({x},{y})"
            if bath_objs:
                assert not (bx0 <= x <= bx1 and by0 <= y <= by1), f"路径进入了卫生间: ({x},{y})"

        # 仍然覆盖大部分室内空间并回到充电座
        assert len(grid.path) > 50
        assert grid.path[0] == pytest.approx([grid.dock_x, grid.dock_y])
        assert grid.path[-1] == pytest.approx([grid.dock_x, grid.dock_y])
        assert planner.path_length_cm(grid.path) > 5000


def test_vacuum_dock_follows_vacuum_object_position():
    with TestClient(app) as client:
        headers = _login(client)
        floorplan = client.get("/api/floorplan", headers=headers).json()
        rooms = client.get("/api/rooms", headers=headers).json()
        names = {room["id"]: room["name"] for room in rooms}
        living = next(room for room in rooms if room["name"] == "客厅")

        data = floorplan["data"]
        vacuum_obj = next(
            obj for obj in data["objects"]
            if obj.get("type") == "furniture" and obj.get("subType") == "vacuum"
        )
        grid_before = planner.build_vacuum_map(data, living["id"], names)
        assert grid_before.dock_x == pytest.approx(vacuum_obj["x"], abs=1.0)
        assert grid_before.dock_y == pytest.approx(vacuum_obj["y"], abs=1.0)

        vacuum_obj["x"] = vacuum_obj["x"] + 40.0
        grid_after = planner.build_vacuum_map(data, living["id"], names)
        assert grid_after.dock_x != pytest.approx(grid_before.dock_x, abs=1.0)
        assert grid_after.dock_x == pytest.approx(vacuum_obj["x"], abs=8.0)
        assert grid_after.dock_y == pytest.approx(vacuum_obj["y"], abs=8.0)
        # 路径从新的起始点出发并回到新的起始点
        assert grid_after.path[0] == pytest.approx([grid_after.dock_x, grid_after.dock_y])
        assert grid_after.path[-1] == pytest.approx([grid_after.dock_x, grid_after.dock_y])


def test_vacuum_import_and_clear_route():
    with TestClient(app) as client:
        headers = _login(client)
        try:
            state = client.get("/api/vacuum/state", headers=headers).json()
            assert state["route"]["source"] == "auto"
            path = state["path"]
            waypoints = [path[5], path[len(path) // 2], path[-5]]
            payload = {"name": "测试路线", "points": waypoints}

            saved = client.put("/api/vacuum/route", headers=headers, json=payload)
            assert saved.status_code == 200, saved.text
            body = saved.json()
            assert body["name"] == "测试路线"
            assert len(body["points"]) == len(waypoints)

            fetched = client.get("/api/vacuum/route", headers=headers)
            assert fetched.status_code == 200
            assert fetched.json()["active"] is True

            custom = client.get("/api/vacuum/state", headers=headers).json()
            assert custom["route"]["source"] == "custom"
            assert custom["route"]["name"] == "测试路线"
            assert custom["route"]["points"] == len(waypoints)
            assert custom["path"][0] == pytest.approx([custom["dock"]["x"], custom["dock"]["y"]])
            for x, y in waypoints:
                assert any(
                    abs(px - x) <= 0.1 and abs(py - y) <= 0.1 for px, py in custom["path"]
                ), f"导入路线点未被采用: ({x},{y})"

            started = client.post("/api/vacuum/start", headers=headers, json={"speed": 800})
            assert started.status_code == 200
            running = started.json()
            assert running["route"]["source"] == "custom"
            assert running["path"][0] == pytest.approx([running["dock"]["x"], running["dock"]["y"]])

            cleared = client.delete("/api/vacuum/route", headers=headers)
            assert cleared.status_code == 200
            after = client.get("/api/vacuum/state", headers=headers).json()
            assert after["route"]["source"] == "auto"

            # 非法路线：落在屋外/不可通行点应被拒绝
            invalid = client.put(
                "/api/vacuum/route",
                headers=headers,
                json={"name": "非法", "points": [[900, 50], [600, 600]]},
            )
            assert invalid.status_code == 400
            too_few = client.put(
                "/api/vacuum/route",
                headers=headers,
                json={"name": "非法", "points": [[600, 600]]},
            )
            assert too_few.status_code == 400

            guest = _login(client, "guest", "guest123")
            forbidden = client.put("/api/vacuum/route", headers=guest, json=payload)
            assert forbidden.status_code == 403
        finally:
            client.delete("/api/vacuum/route", headers=headers)
