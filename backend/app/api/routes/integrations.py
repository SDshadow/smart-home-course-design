import asyncio
import re
from typing import Any

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_home, require_permission
from app.core.config import settings
from app.data.db import get_session
from app.data.models import Home, User
from app.data.repositories import EntityRepository
from app.device.mqtt_bridge import COMMAND_SUFFIXES, mqtt_bridge

router = APIRouter(prefix="/integrations", tags=["integrations"])

CONTROLLABLE_DOMAINS = {"light", "switch", "cover", "climate", "humidifier", "media_player"}


def _topic_slug(value: str) -> str:
    return re.sub(r"[^a-zA-Z0-9_]+", "_", value).strip("_")


@router.get("/mqtt/status")
async def mqtt_status() -> dict[str, Any]:
    return mqtt_bridge.status()


@router.get("/mqtt/topics")
async def mqtt_topics(
    home: Home = Depends(get_current_home),
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    """Topic map used by the integration page."""

    base = settings.mqtt_base_topic.strip("/")
    prefix = settings.mqtt_discovery_prefix.strip("/")
    entities = await EntityRepository(session).list_by_home(home.id)

    items = []
    for entity in entities:
        items.append(
            {
                "entityId": entity.entity_id,
                "name": entity.name,
                "domain": entity.domain,
                "stateTopic": f"{base}/{entity.entity_id}/state",
                "commandTopic": (
                    f"{base}/{entity.entity_id}/set"
                    if entity.domain in CONTROLLABLE_DOMAINS
                    else None
                ),
                "configTopic": f"{base}/{entity.entity_id}/config",
                "availabilityTopic": f"{base}/{entity.entity_id}/availability",
                "discoveryTopic": (
                    f"{prefix}/{entity.domain}/smart_home/"
                    f"{_topic_slug(entity.entity_id)}/config"
                ),
            }
        )

    return {
        "baseTopic": base,
        "discoveryPrefix": prefix,
        "bridgeAvailabilityTopic": mqtt_bridge.availability_topic,
        "heartbeatTopic": mqtt_bridge.heartbeat_topic,
        "subscriptions": sorted(
            [f"{base}/+/{suffix}" for suffix in COMMAND_SUFFIXES]
            + [f"{base}/trigger/#"]
        ),
        "discoveryPatterns": [
            f"{prefix}/+/+/config",
            f"{prefix}/+/+/+/config",
        ],
        "entities": items,
    }


@router.post("/mqtt/republish")
async def mqtt_republish(
    _: User = Depends(require_permission("admin")),
) -> dict[str, Any]:
    """Republish every entity config/state/discovery message."""

    republished = await mqtt_bridge.publish_all()
    return {"republished": republished, **mqtt_bridge.status()}


@router.post("/mqtt/reconnect")
async def mqtt_reconnect(
    _: User = Depends(require_permission("admin")),
) -> dict[str, Any]:
    """Force a broker disconnect/reconnect cycle."""

    requested = mqtt_bridge.reconnect(asyncio.get_running_loop())
    return {"requested": requested, **mqtt_bridge.status()}
