"""F1 批量导入导出：导出结构与导入入参同构，未知类型/非法坐标被拒。"""

from fastapi.testclient import TestClient

from app.main import app


def _login(client: TestClient) -> dict[str, str]:
    response = client.post(
        "/api/auth/login", json={"username": "admin", "password": "admin123"}
    )
    assert response.status_code == 200
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def test_furniture_export_import_roundtrip():
    with TestClient(app) as client:
        headers = _login(client)

        exported = client.get("/api/furniture/export", headers=headers)
        assert exported.status_code == 200
        payload = exported.json()
        assert payload["count"] >= 5
        sample = payload["items"][0]
        assert {"subType", "name", "roomName", "x", "y", "rotation"}.issubset(sample)
        # 导出的 id 必须能在户型文档里找到，才能原样导回
        floorplan = client.get("/api/floorplan", headers=headers).json()
        object_ids = {obj["id"] for obj in floorplan["data"]["objects"]}
        assert {item["id"] for item in payload["items"]} <= object_ids

        csv_export = client.get("/api/furniture/export?format=csv", headers=headers)
        assert csv_export.status_code == 200
        assert csv_export.headers["content-type"].startswith("text/csv")
        assert "名称" in csv_export.text and "房间" in csv_export.text

        rejected = client.post(
            "/api/furniture/import",
            headers=headers,
            json={"items": [{"subType": "no-such-type", "x": 10, "y": 10}]},
        )
        assert rejected.status_code == 422
        assert "第 1 项" in rejected.json()["detail"]

        bad_coords = client.post(
            "/api/furniture/import",
            headers=headers,
            json={"items": [{"subType": "chair", "x": "左边", "y": 10}]},
        )
        assert bad_coords.status_code == 422

        imported = client.post(
            "/api/furniture/import",
            headers=headers,
            json={
                "mode": "merge",
                "items": [
                    {"subType": "chair", "name": "导入测试椅A", "x": 120, "y": 340, "rotation": 90},
                    {"subType": "light", "name": "导入测试灯B", "x": 400, "y": 200, "roomId": 1},
                ],
            },
        )
        assert imported.status_code == 200, imported.text
        body = imported.json()
        assert body["imported"] == 2
        created = {
            obj["name"]: obj["id"]
            for obj in body["data"]["objects"]
            if str(obj.get("name", "")).startswith("导入测试")
        }
        assert set(created) == {"导入测试椅A", "导入测试灯B"}

        listed = client.get("/api/furniture?q=导入测试", headers=headers).json()
        assert listed["total"] == 2
        light = next(item for item in listed["items"] if item["name"] == "导入测试灯B")
        assert light["roomId"] == 1 and light["isDevice"] is True

        devices = client.get("/api/devices", headers=headers).json()
        # 灯是设备：导入后应自动生成设备实例
        assert any(device["name"] == "导入测试灯B" for device in devices["items"])

        for object_id in created.values():
            assert client.delete(f"/api/furniture/{object_id}", headers=headers).status_code == 200

        assert client.get("/api/furniture?q=导入测试", headers=headers).json()["total"] == 0
