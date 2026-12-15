"""F1 批量导入导出与卫浴种子数据的回归测试。"""

from fastapi.testclient import TestClient

from app.main import app


def _client_and_headers() -> tuple[TestClient, dict[str, str]]:
    client = TestClient(app)
    client.__enter__()
    login = client.post(
        "/api/auth/login", json={"username": "admin", "password": "admin123"}
    )
    assert login.status_code == 200
    return client, {"Authorization": f"Bearer {login.json()['access_token']}"}


def test_export_json_and_csv_roundtrip():
    client, headers = _client_and_headers()
    try:
        exported = client.get("/api/furniture/export", headers=headers)
        assert exported.status_code == 200
        payload = exported.json()
        assert payload["total"] >= 10
        assert all(item.get("type") != "wall" for item in payload["items"])

        csv_resp = client.get("/api/furniture/export?format=csv", headers=headers)
        assert csv_resp.status_code == 200
        assert csv_resp.content.startswith(b"\xef\xbb\xbf")
        text = csv_resp.content.decode("utf-8-sig")
        header = text.splitlines()[0]
        assert "名称" in header and "房间" in header and "类型" in header

        # 用导出结果回导：把第一件家具改名后 merge，验证数量 +1
        first = dict(payload["items"][0])
        before = payload["total"]
        first.pop("type", None)
        first["name"] = "回导测试沙发"
        imported = client.post(
            "/api/furniture/import",
            headers=headers,
            json={"items": [first], "mode": "merge"},
        )
        assert imported.status_code == 200, imported.text
        body = imported.json()
        assert body["imported"] == 1
        renamed = [item for item in body["data"]["objects"] if item.get("name") == "回导测试沙发"]
        assert len(renamed) == 1
        after = client.get("/api/furniture", headers=headers).json()["total"]
        assert after == before + 1

        # 清理
        for item in renamed:
            assert client.delete(f"/api/furniture/{item['id']}", headers=headers).status_code == 200
        assert client.get("/api/furniture", headers=headers).json()["total"] == before
    finally:
        client.__exit__(None, None, None)


def test_import_csv_and_reject_unknown_type():
    client, headers = _client_and_headers()
    try:
        csv_text = (
            "名称,类型,房间,x,y,宽,高,深,旋转\n"
            "导入测试椅,chair,客厅,300,300,50,50,90,0\n"
            "导入测试灯,light,客厅,320,320,40,40,18,0\n"
        )
        resp = client.post(
            "/api/furniture/import/csv",
            headers=headers,
            json={"content": csv_text, "mode": "merge"},
        )
        assert resp.status_code == 200, resp.text
        body = resp.json()
        assert body["imported"] == 2
        names = {item.get("name") for item in body["data"]["objects"]}
        assert {"导入测试椅", "导入测试灯"}.issubset(names)
        # 灯类型会生成设备，设备数应包含新增的一台
        assert any(device.get("name") == "导入测试灯" for device in body["devices"])

        bad = client.post(
            "/api/furniture/import",
            headers=headers,
            json={"items": [{"type": "furniture", "subType": "spaceship", "name": "X"}], "mode": "merge"},
        )
        assert bad.status_code == 422
        assert "未注册" in bad.text

        missing_auth = client.post("/api/furniture/import", json={"items": []})
        assert missing_auth.status_code == 401

        for item in body["data"]["objects"]:
            if item.get("name") in {"导入测试椅", "导入测试灯"}:
                client.delete(f"/api/furniture/{item['id']}", headers=headers)
    finally:
        client.__exit__(None, None, None)


def test_seed_has_bathroom_furniture():
    client, headers = _client_and_headers()
    try:
        rows = client.get("/api/furniture?category=bathroom", headers=headers).json()
        assert rows["total"] >= 8
        names = {item["name"] for item in rows["items"]}
        assert {
            "卫生间1浴缸",
            "卫生间1马桶",
            "卫生间1洗手台",
            "卫生间1淋浴",
            "卫生间2浴缸",
            "卫生间2马桶",
            "卫生间2洗手台",
            "卫生间2淋浴",
        }.issubset(names)
        assert all(item["roomName"] in {"卫生间1", "卫生间2"} for item in rows["items"])
    finally:
        client.__exit__(None, None, None)


def test_seed_floorplan_matches_reference_layout():
    client, headers = _client_and_headers()
    try:
        rooms = client.get("/api/rooms", headers=headers).json()
        names = {room["name"] for room in rooms}
        assert {
            "设备平台",
            "次卧1",
            "餐厅",
            "厨房",
            "卫生间1",
            "卫生间2",
            "主卧",
            "客厅",
            "玄关",
            "次卧2",
            "阳台",
        } == names

        floorplan = client.get("/api/floorplan", headers=headers).json()
        objects = floorplan["data"]["objects"]
        assert len(objects) == 132  # 131 布局对象 + 客厅扫地机器人
        counts = {
            kind: sum(1 for item in objects if item["type"] == kind)
            for kind in ("wall", "door", "window", "furniture")
        }
        assert counts == {"wall": 25, "door": 9, "window": 9, "furniture": 89}

        for item in objects:
            if item["type"] in {"wall"}:
                continue
            assert 0 <= item["x"] <= 1200
            assert 0 <= item["y"] <= 1500

        devices = client.get("/api/devices", headers=headers).json()
        assert devices["total"] >= 38
    finally:
        client.__exit__(None, None, None)
