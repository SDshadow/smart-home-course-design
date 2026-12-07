from typing import Any

from fastapi import APIRouter

from app.device.mqtt_bridge import mqtt_bridge

router = APIRouter(prefix="/integrations", tags=["integrations"])


@router.get("/mqtt/status")
async def mqtt_status() -> dict[str, Any]:
    return mqtt_bridge.status()
