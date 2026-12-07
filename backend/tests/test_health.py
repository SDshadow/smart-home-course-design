from fastapi.testclient import TestClient

from app.api.routes.health import summarize_health
from app.main import app


def test_health_reports_database_ws_mqtt_and_queue_metrics():
    with TestClient(app) as client:
        response = client.get("/api/health")
        assert response.status_code == 200, response.text
        body = response.json()

        assert body["status"] == "ok"
        assert body["app"]
        assert body["version"] == "0.1.0"
        assert body["timestamp"]
        assert body["uptimeSeconds"] >= 0
        assert body["reasons"] == []

        assert body["checks"]["database"]["status"] == "ok"
        assert body["checks"]["database"]["latencyMs"] >= 0
        assert body["checks"]["websocket"]["clients"] >= 0
        assert body["checks"]["mqtt"]["enabled"] is False
        assert body["checks"]["mqtt"]["status"] == "disabled"
        assert body["checks"]["automation"]["status"] in {"idle", "running", "error"}

        metrics = body["metrics"]
        assert metrics["wsClients"] >= 0
        assert metrics["mqttPublished"] >= 0
        assert metrics["mqttReconnects"] >= 0
        assert metrics["automationRunning"] >= 0
        assert metrics["automationPending"] >= 0

        queues = body["queues"]
        assert queues["automationPending"] >= 0
        assert queues["mqttPendingTriggers"] >= 0
        assert queues["websocketClients"] >= 0


def test_health_summary_marks_degraded_dependencies_and_automation_errors():
    healthy_db = {"status": "ok", "latencyMs": 1.2}
    offline_mqtt = {
        "enabled": True,
        "connected": False,
        "published": 4,
        "reconnects": 1,
        "importedEntities": 2,
        "pendingTriggers": 3,
    }
    idle_automation = {"running": [], "pending": [], "lastTick": "2026-12-07T10:00:00"}

    degraded = summarize_health(healthy_db, 2, offline_mqtt, idle_automation)
    assert degraded["status"] == "degraded"
    assert degraded["reasons"] == ["mqtt"]
    assert degraded["checks"]["mqtt"]["status"] == "disconnected"
    assert degraded["queues"] == {
        "automationPending": 0,
        "mqttPendingTriggers": 3,
        "websocketClients": 2,
    }

    failed_db = {"status": "error", "latencyMs": 5.0, "error": "connection refused"}
    broken_automation = {
        "running": [1],
        "pending": [{"automationId": 1, "key": "high_temp_ac"}],
        "lastTick": None,
        "lastError": "tick failed",
    }
    payload = summarize_health(failed_db, 0, {"enabled": False}, broken_automation)
    assert payload["status"] == "degraded"
    assert payload["reasons"] == ["database", "automation"]
    assert payload["checks"]["automation"]["status"] == "error"
    assert payload["metrics"]["automationRunning"] == 1
    assert payload["metrics"]["automationPending"] == 1
