"""Liveness/readiness endpoint with lightweight runtime metrics.

The endpoint stays public so container orchestrators and uptime probes can use
it without credentials, but it only exposes aggregate counts and timestamps -
never entity states, tokens or user data.
"""

import time
from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.ws import manager
from app.data.db import get_session
from app.device.mqtt_bridge import mqtt_bridge
from app.strategy.automation_engine import automation_engine

router = APIRouter(tags=["health"])

STARTED_AT = time.monotonic()


async def database_check(session: AsyncSession) -> dict[str, Any]:
    started = time.perf_counter()
    try:
        await session.execute(text("SELECT 1"))
        return {
            "status": "ok",
            "latencyMs": round((time.perf_counter() - started) * 1000, 2),
        }
    except Exception as exc:  # noqa: BLE001 - health must report, not raise
        return {
            "status": "error",
            "latencyMs": round((time.perf_counter() - started) * 1000, 2),
            "error": str(exc)[:200],
        }


def summarize_health(
    database: dict[str, Any],
    websocket_clients: int,
    mqtt: dict[str, Any],
    automation: dict[str, Any],
) -> dict[str, Any]:
    running = automation.get("running") or []
    pending = automation.get("pending") or []
    mqtt_enabled = bool(mqtt.get("enabled"))
    mqtt_connected = bool(mqtt.get("connected"))

    reasons: list[str] = []
    if database.get("status") != "ok":
        reasons.append("database")
    if mqtt_enabled and not mqtt_connected:
        reasons.append("mqtt")
    if automation.get("lastError"):
        reasons.append("automation")

    if not mqtt_enabled:
        mqtt_status = "disabled"
    elif mqtt_connected:
        mqtt_status = "connected"
    else:
        mqtt_status = "disconnected"

    if automation.get("lastError"):
        automation_status = "error"
    elif running:
        automation_status = "running"
    else:
        automation_status = "idle"

    return {
        "status": "degraded" if reasons else "ok",
        "app": settings.app_name,
        "version": "0.1.0",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "uptimeSeconds": int(time.monotonic() - STARTED_AT),
        "reasons": reasons,
        "checks": {
            "database": database,
            "websocket": {"status": "ok", "clients": websocket_clients},
            "mqtt": {"status": mqtt_status, "enabled": mqtt_enabled, "connected": mqtt_connected},
            "automation": {
                "status": automation_status,
                "lastTick": automation.get("lastTick"),
                "lastError": automation.get("lastError") or "",
            },
        },
        "metrics": {
            "wsClients": websocket_clients,
            "databaseLatencyMs": database.get("latencyMs"),
            "mqttPublished": int(mqtt.get("published") or 0),
            "mqttReconnects": int(mqtt.get("reconnects") or 0),
            "mqttImportedEntities": int(mqtt.get("importedEntities") or 0),
            "automationRunning": len(running),
            "automationPending": len(pending),
            "automationLastTick": automation.get("lastTick"),
        },
        "queues": {
            "automationPending": len(pending),
            "mqttPendingTriggers": int(mqtt.get("pendingTriggers") or 0),
            "websocketClients": websocket_clients,
        },
    }


@router.get("/health")
async def health(session: AsyncSession = Depends(get_session)) -> dict[str, Any]:
    database = await database_check(session)
    return summarize_health(
        database,
        len(manager._connections),
        mqtt_bridge.status(),
        automation_engine.status(),
    )
