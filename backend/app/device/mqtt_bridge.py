"""MQTT bridge: expose entity states and accept service calls over MQTT.

Topic contract (default base ``smarthome``):

- ``smarthome/<entity_id>/state``   retained JSON state
- ``smarthome/<entity_id>/set``     JSON ``{"service":"turn_on","data":{}}``
- ``smarthome/<entity_id>/config``  retained metadata

The bridge is optional; when MQTT is disabled the simulator still works.
"""

import asyncio
import json
import logging
from datetime import datetime
from typing import Any

from app.core.config import settings

try:  # paho is optional for local unit tests
    import paho.mqtt.client as mqtt
except ImportError:  # pragma: no cover - handled at runtime
    mqtt = None

logger = logging.getLogger(__name__)


class MqttBridge:
    def __init__(self) -> None:
        self.client: Any = None
        self.loop: asyncio.AbstractEventLoop | None = None
        self.connected = False
        self.last_error = ""
        self.published = 0

    @property
    def base_topic(self) -> str:
        return settings.mqtt_base_topic.strip("/")

    def start(self, loop: asyncio.AbstractEventLoop) -> None:
        if not settings.mqtt_enabled:
            return
        if mqtt is None:
            self.last_error = "paho-mqtt 未安装"
            logger.warning("MQTT enabled but paho-mqtt is not installed")
            return

        self.loop = loop
        try:
            try:
                client = mqtt.Client(
                    mqtt.CallbackAPIVersion.VERSION2,
                    client_id=f"smart-home-{settings.mqtt_base_topic}",
                )
            except AttributeError:  # paho-mqtt 1.x
                client = mqtt.Client(client_id=f"smart-home-{settings.mqtt_base_topic}")

            if settings.mqtt_username:
                client.username_pw_set(settings.mqtt_username, settings.mqtt_password or "")
            client.on_connect = self._on_connect
            client.on_disconnect = self._on_disconnect
            client.on_message = self._on_message
            client.connect_async(settings.mqtt_host, settings.mqtt_port, keepalive=30)
            client.loop_start()
            self.client = client
        except Exception as exc:  # noqa: BLE001 - MQTT must never block startup
            self.last_error = str(exc)
            logger.warning("MQTT start failed: %s", exc)

    def stop(self) -> None:
        if self.client is not None:
            try:
                self.client.loop_stop()
                self.client.disconnect()
            except Exception:  # noqa: BLE001
                pass
        self.connected = False
        self.client = None

    # ---- callbacks (runs in paho thread) ----
    def _on_connect(self, client, userdata, flags, reason_code, *args) -> None:
        self.connected = True
        self.last_error = ""
        client.subscribe(f"{self.base_topic}/+/set", qos=1)
        if self.loop is not None:
            asyncio.run_coroutine_threadsafe(self._publish_all(), self.loop)

    def _on_disconnect(self, client, userdata, *args) -> None:
        self.connected = False

    def _on_message(self, client, userdata, message) -> None:
        topic = message.topic or ""
        prefix = f"{self.base_topic}/"
        if not topic.startswith(prefix) or not topic.endswith("/set"):
            return
        entity_id = topic[len(prefix) : -len("/set")]
        try:
            payload = json.loads(message.payload.decode("utf-8") or "{}")
        except Exception:  # noqa: BLE001
            payload = {}

        service = payload.get("service")
        if not service:
            service = "turn_on" if payload.get("state") == "on" else "turn_off"
        data = payload.get("data") if isinstance(payload.get("data"), dict) else {}
        if self.loop is not None:
            asyncio.run_coroutine_threadsafe(
                self._handle_command(entity_id, service, data), self.loop
            )

    # ---- publishing ----
    def publish_entity(self, entity: Any, device: Any | None = None) -> None:
        if not self.connected or self.client is None:
            return
        payload = {
            "entity_id": entity.entity_id,
            "state": entity.state,
            "attributes": entity.attributes or {},
            "available": entity.available,
            "last_changed": entity.last_changed.isoformat() if entity.last_changed else None,
            "last_reported": entity.last_reported.isoformat() if entity.last_reported else None,
        }
        try:
            self.client.publish(
                f"{self.base_topic}/{entity.entity_id}/state",
                json.dumps(payload, ensure_ascii=False, default=str),
                qos=1,
                retain=True,
            )
            self.published += 1
        except Exception as exc:  # noqa: BLE001
            self.last_error = str(exc)

    def publish_config(self, entity: Any, device: Any | None = None) -> None:
        if not self.connected or self.client is None:
            return
        payload = {
            "entity_id": entity.entity_id,
            "unique_id": entity.unique_id,
            "name": entity.name,
            "domain": entity.domain,
            "unit": entity.unit,
            "device_class": entity.device_class,
            "state_class": entity.state_class,
            "state_topic": f"{self.base_topic}/{entity.entity_id}/state",
            "command_topic": f"{self.base_topic}/{entity.entity_id}/set",
            "device": {
                "id": device.id if device else None,
                "name": device.name if device else None,
                "type": device.type_key if device else None,
                "area_id": device.room_id if device else None,
                "integration": "simulator",
            },
        }
        try:
            self.client.publish(
                f"{self.base_topic}/{entity.entity_id}/config",
                json.dumps(payload, ensure_ascii=False, default=str),
                qos=1,
                retain=True,
            )
        except Exception as exc:  # noqa: BLE001
            self.last_error = str(exc)

    async def _publish_all(self) -> None:
        from app.data.db import SessionLocal
        from app.data.repositories import DeviceRepository, EntityRepository, HomeRepository

        async with SessionLocal() as session:
            home = await HomeRepository(session).first()
            if home is None:
                return
            entities = await EntityRepository(session).list_all()
            devices = {
                device.id: device
                for device in await DeviceRepository(session).list_by_home(home.id)
            }
            for entity in entities:
                device = devices.get(entity.device_id)
                self.publish_config(entity, device)
                self.publish_entity(entity, device)

    # ---- command handling ----
    async def _handle_command(self, entity_id: str, service: str, data: dict[str, Any]) -> None:
        from app.control.entities import EntityService
        from app.data.db import SessionLocal

        try:
            async with SessionLocal() as session:
                await EntityService(session).command(
                    entity_id, service, data, actor="mqtt"
                )
        except Exception as exc:  # noqa: BLE001
            self.last_error = f"{entity_id}: {exc}"
            logger.warning("MQTT command failed: %s", self.last_error)

    def status(self) -> dict[str, Any]:
        return {
            "enabled": settings.mqtt_enabled,
            "connected": self.connected,
            "host": settings.mqtt_host,
            "port": settings.mqtt_port,
            "baseTopic": self.base_topic,
            "published": self.published,
            "lastError": self.last_error,
        }


mqtt_bridge = MqttBridge()
