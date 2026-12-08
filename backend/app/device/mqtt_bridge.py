"""MQTT bridge: entity states, service calls and Home Assistant discovery.

Custom contract (default base ``smarthome``):

- ``smarthome/<entity_id>/state``   retained JSON state
- ``smarthome/<entity_id>/set``     JSON ``{"service":"turn_on","data":{}}``
- ``smarthome/<entity_id>/config``  retained metadata

HA discovery (when enabled) publishes
``homeassistant/<domain>/smart_home/<object_id>/config`` with per-domain
state/command topics, so a real Home Assistant can auto-discover the entities.
"""

import asyncio
import json
import logging
import re
import threading
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

from app.core.config import settings
from app.core.ha_state import state_dict
from app.core.ws import manager
from app.device.discovery import (
    build_import,
    derive_state,
    parse_discovery_topic,
)

try:  # paho is optional for local unit tests
    import paho.mqtt.client as mqtt
except ImportError:  # pragma: no cover - handled at runtime
    mqtt = None

logger = logging.getLogger(__name__)

COMMAND_SUFFIXES = {
    "set",
    "set_position",
    "mode_set",
    "temperature_set",
    "fan_mode_set",
    "humidity_set",
    "volume_set",
    "source_set",
}


def _topic_slug(value: str) -> str:
    return re.sub(r"[^a-zA-Z0-9_]+", "_", value).strip("_")


@dataclass(frozen=True)
class ImportTarget:
    """One imported entity and how to turn its state payload into a state."""

    entity_id: str
    domain: str
    value_template: str | None
    payload_on: str
    payload_off: str


@dataclass(frozen=True)
class AvailabilityTarget:
    """One imported entity availability topic (device LWT / heartbeat)."""

    entity_id: str
    payload_available: str
    payload_not_available: str


class MqttBridge:
    def __init__(self) -> None:
        self.client: Any = None
        self.loop: asyncio.AbstractEventLoop | None = None
        self.connected = False
        self.last_error = ""
        self.published = 0
        self.imported_entities = 0
        self.imported_messages = 0
        self.reconnects = 0
        self.last_connected_at: str | None = None
        self.last_disconnected_at: str | None = None
        self.last_heartbeat_at: str | None = None
        self._had_connection = False
        self._trigger_events: list[dict[str, Any]] = []
        self._trigger_lock = threading.Lock()
        self._import_targets: dict[str, list[ImportTarget]] = {}
        self._availability_targets: dict[str, list[AvailabilityTarget]] = {}
        self._import_lock = threading.Lock()

    @property
    def base_topic(self) -> str:
        return settings.mqtt_base_topic.strip("/")

    @property
    def availability_topic(self) -> str:
        return f"{self.base_topic}/bridge/availability"

    @property
    def heartbeat_topic(self) -> str:
        return f"{self.base_topic}/bridge/heartbeat"

    @staticmethod
    def _now_iso() -> str:
        return datetime.now(timezone.utc).isoformat()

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
            if settings.mqtt_tls:
                client.tls_set(
                    ca_certs=settings.mqtt_ca_cert or None,
                    certfile=settings.mqtt_certfile or None,
                    keyfile=settings.mqtt_keyfile or None,
                )
            client.will_set(self.availability_topic, "offline", qos=1, retain=True)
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
                self._publish(self.availability_topic, "offline")
                self.client.loop_stop()
                self.client.disconnect()
            except Exception:  # noqa: BLE001
                pass
        self.connected = False
        self.client = None

    def reconnect(self, loop: asyncio.AbstractEventLoop | None = None) -> bool:
        """Tear down and recreate the MQTT client (manual reconnect)."""

        if not settings.mqtt_enabled:
            return False
        target = loop or self.loop
        if target is None:
            return False
        self.stop()
        self.start(target)
        return True

    async def publish_all(self) -> int:
        """Republish entity configs/states; returns the number of messages sent."""

        before = self.published
        await self._publish_all()
        return self.published - before

    # ---- callbacks (runs in paho thread) ----
    def _on_connect(self, client, userdata, flags, reason_code, *args) -> None:
        if self._had_connection:
            self.reconnects += 1
        self._had_connection = True
        self.connected = True
        self.last_error = ""
        self.last_connected_at = self._now_iso()
        self._publish(self.availability_topic, "online")
        for suffix in COMMAND_SUFFIXES:
            client.subscribe(f"{self.base_topic}/+/{suffix}", qos=1)
        client.subscribe(f"{self.base_topic}/trigger/#", qos=1)
        if settings.mqtt_discovery_import:
            prefix = settings.mqtt_discovery_prefix.strip("/")
            client.subscribe(f"{prefix}/+/+/config", qos=1)
            client.subscribe(f"{prefix}/+/+/+/config", qos=1)
        if self.loop is not None:
            asyncio.run_coroutine_threadsafe(self._publish_all(), self.loop)
            if settings.mqtt_discovery_import:
                asyncio.run_coroutine_threadsafe(self._restore_imports(), self.loop)

    def _on_disconnect(self, client, userdata, *args) -> None:
        self.connected = False
        self.last_disconnected_at = self._now_iso()

    def _on_message(self, client, userdata, message) -> None:
        topic = message.topic or ""
        raw = message.payload.decode("utf-8", errors="replace").strip()

        if settings.mqtt_discovery_import and self._handle_discovery(topic, raw):
            return

        with self._import_lock:
            targets = list(self._import_targets.get(topic, ()))
            availability_targets = list(self._availability_targets.get(topic, ()))
        if targets:
            if self.loop is not None:
                asyncio.run_coroutine_threadsafe(
                    self._apply_import_state(targets, raw), self.loop
                )
        if availability_targets and self.loop is not None:
            asyncio.run_coroutine_threadsafe(
                self._apply_import_availability(availability_targets, raw), self.loop
            )
        if targets or availability_targets:
            return

        prefix = f"{self.base_topic}/"
        if not topic.startswith(prefix):
            return
        rest = topic[len(prefix) :]
        if rest.startswith("trigger/"):
            with self._trigger_lock:
                self._trigger_events.append({"topic": topic, "payload": raw})
                self._trigger_events = self._trigger_events[-100:]
            return

        if "/" not in rest:
            return
        entity_id, suffix = rest.rsplit("/", 1)
        if suffix not in COMMAND_SUFFIXES:
            return

        payload: Any = raw
        if raw.startswith("{"):
            try:
                payload = json.loads(raw)
            except Exception:  # noqa: BLE001
                payload = raw

        if self.loop is not None:
            asyncio.run_coroutine_threadsafe(
                self._handle_command(entity_id, suffix, payload), self.loop
            )

    # ---- external discovery import ----
    def _handle_discovery(self, topic: str, raw: str) -> bool:
        """Consume discovery config topics; return False for unrelated topics."""

        prefix = settings.mqtt_discovery_prefix.strip("/") + "/"
        if not topic.startswith(prefix) or not topic.endswith("/config"):
            return False
        parsed = parse_discovery_topic(topic, settings.mqtt_discovery_prefix)
        if parsed is None:
            return True  # our own node or a malformed topic
        try:
            payload = json.loads(raw) if raw else {}
        except json.JSONDecodeError:
            logger.warning("Ignoring invalid discovery payload on %s", topic)
            return True
        if not isinstance(payload, dict):
            return True
        if self.loop is not None:
            asyncio.run_coroutine_threadsafe(self._import_discovery(parsed, payload), self.loop)
        return True

    async def _import_discovery(self, parsed: Any, payload: dict[str, Any]) -> None:
        from app.data.db import SessionLocal
        from app.data.discovery_import import import_discovery_entity

        try:
            spec = build_import(parsed, payload)
            async with SessionLocal() as session:
                await import_discovery_entity(session, spec)
                await session.commit()
            self.imported_messages += 1
            if spec.state_topic:
                self._register_import(
                    spec.state_topic,
                    ImportTarget(
                        entity_id=spec.entity_id,
                        domain=spec.domain,
                        value_template=spec.value_template,
                        payload_on=spec.payload_on,
                        payload_off=spec.payload_off,
                    ),
                )
            if spec.availability_topic:
                self._register_availability(
                    spec.availability_topic,
                    AvailabilityTarget(
                        entity_id=spec.entity_id,
                        payload_available=spec.payload_available,
                        payload_not_available=spec.payload_not_available,
                    ),
                )
            logger.info("Imported discovery entity %s", spec.entity_id)
        except Exception as exc:  # noqa: BLE001 - discovery must never kill the bridge
            self.last_error = f"discovery {parsed.node_id}: {exc}"
            logger.warning("Discovery import failed: %s", self.last_error)

    def _register_import(self, topic: str, target: ImportTarget) -> None:
        with self._import_lock:
            targets = self._import_targets.setdefault(topic, [])
            if any(item.entity_id == target.entity_id for item in targets):
                return
            targets.append(target)
            self.imported_entities = len(
                {item.entity_id for items in self._import_targets.values() for item in items}
            )
        if self.client is not None:
            try:
                self.client.subscribe(topic, qos=1)
            except Exception as exc:  # noqa: BLE001
                self.last_error = str(exc)

    def _register_availability(self, topic: str, target: AvailabilityTarget) -> None:
        with self._import_lock:
            targets = self._availability_targets.setdefault(topic, [])
            if any(item.entity_id == target.entity_id for item in targets):
                return
            targets.append(target)
        if self.client is not None:
            try:
                self.client.subscribe(topic, qos=1)
            except Exception as exc:  # noqa: BLE001
                self.last_error = str(exc)

    def publish_availability(self, entity_id: str, available: bool) -> None:
        self._publish(
            f"{self.base_topic}/{entity_id}/availability",
            "online" if available else "offline",
        )

    async def _restore_imports(self) -> None:
        """Re-subscribe imported state topics after a reconnect."""

        from app.data.db import SessionLocal
        from app.data.discovery_import import EXTERNAL_TYPE_KEY
        from app.data.repositories import EntityRepository

        try:
            async with SessionLocal() as session:
                entities = await EntityRepository(session).list_by_device_type(EXTERNAL_TYPE_KEY)
        except Exception as exc:  # noqa: BLE001
            self.last_error = f"discovery restore: {exc}"
            logger.warning("Discovery restore failed: %s", exc)
            return

        for entity in entities:
            attributes = entity.attributes or {}
            topic = attributes.get("state_topic")
            if topic:
                self._register_import(
                    str(topic),
                    ImportTarget(
                        entity_id=entity.entity_id,
                        domain=entity.domain,
                        value_template=attributes.get("value_template"),
                        payload_on=attributes.get("payload_on") or "ON",
                        payload_off=attributes.get("payload_off") or "OFF",
                    ),
                )
            availability_topic = attributes.get("availability_topic")
            if availability_topic:
                self._register_availability(
                    str(availability_topic),
                    AvailabilityTarget(
                        entity_id=entity.entity_id,
                        payload_available=attributes.get("payload_available") or "online",
                        payload_not_available=attributes.get("payload_not_available") or "offline",
                    ),
                )

    async def _apply_import_state(self, targets: list[ImportTarget], raw: str) -> None:
        from app.data.db import SessionLocal
        from app.data.models import utcnow
        from app.data.repositories import DeviceRepository, EntityRepository

        try:
            async with SessionLocal() as session:
                repo = EntityRepository(session)
                devices = DeviceRepository(session)
                touched = False
                state_events: list[tuple[Any, dict[str, Any]]] = []
                for target in targets:
                    entity = await repo.get(target.entity_id)
                    if entity is None:
                        continue
                    state = derive_state(
                        raw, target.value_template, target.payload_on, target.payload_off
                    )
                    now = utcnow()
                    old_state = state_dict(entity)
                    entity.available = True
                    entity.last_reported = now
                    if entity.state != state:
                        entity.state = state
                        entity.last_changed = now
                        await repo.add_log(entity, source="mqtt_discovery")
                        state_events.append((entity, old_state))
                    device = await devices.get(entity.device_id)
                    if device is not None:
                        device.online = True
                        device.reported_at = now
                    touched = True
                if touched:
                    await session.commit()
                for entity, old_state in state_events:
                    await manager.broadcast_event(
                        "state_changed",
                        {
                            "entity_id": entity.entity_id,
                            "old_state": old_state,
                            "new_state": state_dict(entity),
                        },
                    )
        except Exception as exc:  # noqa: BLE001
            self.last_error = f"discovery state: {exc}"
            logger.warning("Imported state update failed: %s", exc)

    async def _apply_import_availability(
        self, targets: list[AvailabilityTarget], raw: str
    ) -> None:
        from app.data.availability import parse_availability, set_device_availability
        from app.data.db import SessionLocal
        from app.data.repositories import DeviceRepository, EntityRepository

        try:
            async with SessionLocal() as session:
                repo = EntityRepository(session)
                devices = DeviceRepository(session)
                broadcast: dict[int, dict[str, Any]] = {}
                for target in targets:
                    online = parse_availability(
                        raw, target.payload_available, target.payload_not_available
                    )
                    if online is None:
                        continue
                    entity = await repo.get(target.entity_id)
                    if entity is None:
                        continue
                    device = await devices.get(entity.device_id)
                    if device is None:
                        continue
                    await set_device_availability(session, device, online, source="mqtt")
                    broadcast[device.id] = {
                        "type": "device.availability",
                        "deviceId": device.id,
                        "objectId": device.object_id,
                        "online": online,
                        "reason": "mqtt",
                        "reportedAt": (
                            device.reported_at.isoformat() if device.reported_at else None
                        ),
                    }
                if broadcast:
                    await session.commit()
                for message in broadcast.values():
                    await manager.broadcast(message)
        except Exception as exc:  # noqa: BLE001
            self.last_error = f"discovery availability: {exc}"
            logger.warning("Imported availability update failed: %s", exc)

    async def heartbeat_loop(self) -> None:
        """Publish bridge liveness so external supervisors can detect a stall."""

        while True:
            try:
                if self.connected:
                    self.last_heartbeat_at = self._now_iso()
                    self._publish(
                        self.heartbeat_topic,
                        {
                            "ts": self.last_heartbeat_at,
                            "connected": True,
                            "importedEntities": self.imported_entities,
                            "importedMessages": self.imported_messages,
                            "reconnects": self.reconnects,
                        },
                        retain=False,
                    )
            except asyncio.CancelledError:
                raise
            except Exception as exc:  # noqa: BLE001
                self.last_error = f"heartbeat: {exc}"
            await asyncio.sleep(settings.mqtt_bridge_heartbeat_s)

    # ---- publishing ----
    def _publish(self, topic: str, payload: Any, *, retain: bool = True) -> None:
        if not self.connected or self.client is None:
            return
        body = payload if isinstance(payload, str) else json.dumps(payload, ensure_ascii=False, default=str)
        try:
            self.client.publish(topic, body, qos=1, retain=retain)
            self.published += 1
        except Exception as exc:  # noqa: BLE001
            self.last_error = str(exc)

    def publish_entity(self, entity: Any, device: Any | None = None) -> None:
        if not self.connected:
            return
        payload = {
            "entity_id": entity.entity_id,
            "state": entity.state,
            "attributes": entity.attributes or {},
            "available": entity.available,
            "last_changed": entity.last_changed.isoformat() if entity.last_changed else None,
            "last_reported": entity.last_reported.isoformat() if entity.last_reported else None,
        }
        self._publish(f"{self.base_topic}/{entity.entity_id}/state", payload)
        self._publish(
            f"{self.base_topic}/{entity.entity_id}/availability",
            "online" if entity.available else "offline",
        )

        attrs = entity.attributes or {}
        if entity.domain == "climate":
            self._publish(f"{self.base_topic}/{entity.entity_id}/mode_state", entity.state)
            self._publish(f"{self.base_topic}/{entity.entity_id}/temperature_state", attrs.get("temperature"))
            self._publish(
                f"{self.base_topic}/{entity.entity_id}/current_temperature",
                attrs.get("current_temperature"),
            )
            self._publish(f"{self.base_topic}/{entity.entity_id}/fan_mode_state", attrs.get("fan_mode"))
        elif entity.domain == "humidifier":
            self._publish(
                f"{self.base_topic}/{entity.entity_id}/humidity_state", attrs.get("target_humidity")
            )
            self._publish(f"{self.base_topic}/{entity.entity_id}/mode_state", attrs.get("mode"))
        elif entity.domain == "media_player":
            self._publish(
                f"{self.base_topic}/{entity.entity_id}/volume_state", attrs.get("volume_level")
            )
            self._publish(f"{self.base_topic}/{entity.entity_id}/source_state", attrs.get("source"))

    def publish_config(
        self,
        entity: Any,
        device: Any | None = None,
        type_name: str | None = None,
        area_name: str | None = None,
    ) -> None:
        if not self.connected:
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
        self._publish(f"{self.base_topic}/{entity.entity_id}/config", payload)

        if settings.mqtt_ha_discovery:
            self._publish(
                f"{settings.mqtt_discovery_prefix}/{entity.domain}/smart_home/"
                f"{_topic_slug(entity.entity_id)}/config",
                self._ha_discovery_payload(entity, device, type_name, area_name),
            )

    def _ha_discovery_payload(
        self,
        entity: Any,
        device: Any | None,
        type_name: str | None,
        area_name: str | None,
    ) -> dict[str, Any]:
        eid = entity.entity_id
        base = self.base_topic
        state_topic = f"{base}/{eid}/state"
        command_topic = f"{base}/{eid}/set"
        device_info: dict[str, Any] = {
            "identifiers": [f"smart_home_device_{device.id}" if device else f"smart_home_{_topic_slug(eid)}"],
            "name": device.name if device else entity.name,
            "manufacturer": "Smart Home Course",
            "model": type_name or (device.type_key if device else "virtual"),
        }
        if area_name:
            device_info["suggested_area"] = area_name

        payload: dict[str, Any] = {
            "name": entity.name,
            "unique_id": entity.unique_id,
            "availability": [
                {
                    "topic": f"{base}/{eid}/availability",
                    "payload_available": "online",
                    "payload_not_available": "offline",
                },
                {
                    "topic": self.availability_topic,
                    "payload_available": "online",
                    "payload_not_available": "offline",
                },
            ],
            "availability_mode": "all",
            "device": device_info,
            "origin": {"name": "Smart Home", "sw_version": "0.4.0"},
        }

        domain = entity.domain
        if domain == "light":
            payload.update(
                {
                    "schema": "json",
                    "state_topic": state_topic,
                    "command_topic": command_topic,
                    "brightness": True,
                    "brightness_scale": 100,
                    "color_temp_kelvin": True,
                    "min_kelvin": 2700,
                    "max_kelvin": 6500,
                }
            )
        elif domain == "switch":
            payload.update(
                {
                    "state_topic": state_topic,
                    "value_template": "{{ 'ON' if value_json.state == 'on' else 'OFF' }}",
                    "command_topic": command_topic,
                    "payload_on": "ON",
                    "payload_off": "OFF",
                    "state_on": "on",
                    "state_off": "off",
                }
            )
        elif domain == "sensor":
            payload.update(
                {
                    "state_topic": state_topic,
                    "value_template": "{{ value_json.state }}",
                    "unit_of_measurement": entity.unit,
                    "device_class": entity.device_class,
                    "state_class": entity.state_class,
                }
            )
        elif domain == "binary_sensor":
            payload.update(
                {
                    "state_topic": state_topic,
                    "value_template": "{{ 'ON' if value_json.state == 'on' else 'OFF' }}",
                    "device_class": entity.device_class,
                }
            )
        elif domain == "cover":
            payload.update(
                {
                    "state_topic": state_topic,
                    "value_template": "{{ value_json.state }}",
                    "command_topic": command_topic,
                    "payload_open": "OPEN",
                    "payload_close": "CLOSE",
                    "payload_stop": "STOP",
                    "position_topic": state_topic,
                    "position_template": "{{ value_json.attributes.current_position }}",
                    "set_position_topic": f"{base}/{eid}/set_position",
                    "set_position_template": "{{ position }}",
                    "position_open": 100,
                    "position_closed": 0,
                    "device_class": "curtain",
                }
            )
        elif domain == "climate":
            payload.update(
                {
                    "modes": ["off", "cool", "heat", "fan", "dry", "auto"],
                    "mode_state_topic": f"{base}/{eid}/mode_state",
                    "mode_command_topic": f"{base}/{eid}/mode_set",
                    "temperature_state_topic": f"{base}/{eid}/temperature_state",
                    "temperature_command_topic": f"{base}/{eid}/temperature_set",
                    "current_temperature_topic": f"{base}/{eid}/current_temperature",
                    "fan_mode_state_topic": f"{base}/{eid}/fan_mode_state",
                    "fan_mode_command_topic": f"{base}/{eid}/fan_mode_set",
                    "fan_modes": ["low", "mid", "high", "auto"],
                    "temperature_unit": "C",
                    "min_temp": 16,
                    "max_temp": 30,
                    "temp_step": 1,
                }
            )
        elif domain == "humidifier":
            payload.update(
                {
                    "state_topic": state_topic,
                    "value_template": "{{ value_json.state }}",
                    "target_humidity_state_topic": f"{base}/{eid}/humidity_state",
                    "target_humidity_command_topic": f"{base}/{eid}/humidity_set",
                    "mode_state_topic": f"{base}/{eid}/mode_state",
                    "mode_command_topic": f"{base}/{eid}/mode_set",
                    "modes": ["low", "mid", "high", "auto"],
                    "device_class": "dehumidifier",
                    "min_humidity": 30,
                    "max_humidity": 70,
                }
            )
        elif domain == "media_player":
            payload.update(
                {
                    "state_topic": state_topic,
                    "value_template": "{{ value_json.state }}",
                    "volume_state_topic": f"{base}/{eid}/volume_state",
                    "volume_command_topic": f"{base}/{eid}/volume_set",
                    "source_state_topic": f"{base}/{eid}/source_state",
                    "source_command_topic": f"{base}/{eid}/source_set",
                }
            )
        return payload

    async def _publish_all(self) -> None:
        from app.data.db import SessionLocal
        from app.data.repositories import (
            DeviceRepository,
            EntityRepository,
            FurnitureTypeRepository,
            HomeRepository,
            RoomRepository,
        )

        async with SessionLocal() as session:
            home = await HomeRepository(session).first()
            if home is None:
                return
            entities = await EntityRepository(session).list_all()
            devices = {
                device.id: device
                for device in await DeviceRepository(session).list_by_home(home.id)
            }
            types = await FurnitureTypeRepository(session).map_by_keys()
            rooms = {room.id: room for room in await RoomRepository(session).list_by_home(home.id)}
            for entity in entities:
                device = devices.get(entity.device_id)
                type_row = types.get(device.type_key) if device else None
                room = rooms.get(device.room_id) if device and device.room_id else None
                self.publish_config(
                    entity,
                    device,
                    type_row.name if type_row else None,
                    room.name if room else None,
                )
                self.publish_entity(entity, device)

    # ---- command handling ----
    async def _handle_command(self, entity_id: str, suffix: str, payload: Any) -> None:
        from app.control.entities import EntityService
        from app.data.db import SessionLocal

        try:
            async with SessionLocal() as session:
                service = EntityService(session)
                entity = await service.get(entity_id)
                domain = entity.domain

                if suffix == "set":
                    if isinstance(payload, dict) and payload.get("service"):
                        await service.command(
                            entity_id,
                            payload["service"],
                            payload.get("data") or {},
                            actor="mqtt",
                        )
                        return
                    raw_state = payload.get("state") if isinstance(payload, dict) else payload
                    state = str(raw_state or "").upper()
                    if domain == "cover":
                        if state == "OPEN":
                            await service.command(entity_id, "open_cover", {}, actor="mqtt")
                        elif state == "CLOSE":
                            await service.command(entity_id, "close_cover", {}, actor="mqtt")
                        return
                    if state in {"ON", "OFF"}:
                        await service.command(
                            entity_id, "turn_on" if state == "ON" else "turn_off", {}, actor="mqtt"
                        )
                        if domain == "light" and state == "ON" and isinstance(payload, dict):
                            brightness = payload.get("brightness")
                            if brightness is not None:
                                await service.command(
                                    entity_id,
                                    "set_brightness",
                                    {"brightness": brightness},
                                    actor="mqtt",
                                )
                            kelvin = payload.get("color_temp_kelvin")
                            if kelvin is not None:
                                await service.command(
                                    entity_id,
                                    "set_color_temp",
                                    {"color_temp_kelvin": kelvin},
                                    actor="mqtt",
                                )
                    return

                if suffix == "set_position":
                    position = int(float(str(payload)))
                    await service.command(
                        entity_id, "set_cover_position", {"position": position}, actor="mqtt"
                    )
                elif suffix == "temperature_set":
                    await service.command(
                        entity_id,
                        "set_temperature",
                        {"temperature": float(str(payload))},
                        actor="mqtt",
                    )
                elif suffix == "fan_mode_set":
                    await service.command(
                        entity_id, "set_fan_mode", {"fan_mode": str(payload)}, actor="mqtt"
                    )
                elif suffix == "mode_set":
                    if domain == "climate":
                        await service.command(
                            entity_id, "set_hvac_mode", {"hvac_mode": str(payload)}, actor="mqtt"
                        )
                    elif domain == "humidifier":
                        await service.command(
                            entity_id, "set_fan_mode", {"fan_mode": str(payload)}, actor="mqtt"
                        )
                elif suffix == "humidity_set":
                    await service.command(
                        entity_id,
                        "set_humidity",
                        {"humidity": float(str(payload))},
                        actor="mqtt",
                    )
                elif suffix == "volume_set":
                    await service.command(
                        entity_id,
                        "volume_set",
                        {"volume_level": float(str(payload))},
                        actor="mqtt",
                    )
                elif suffix == "source_set":
                    await service.command(
                        entity_id, "select_source", {"source": str(payload)}, actor="mqtt"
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
            "haDiscovery": settings.mqtt_ha_discovery,
            "discoveryPrefix": settings.mqtt_discovery_prefix,
            "published": self.published,
            "lastError": self.last_error,
            "pendingTriggers": len(self._trigger_events),
            "discoveryImport": settings.mqtt_discovery_import,
            "importedEntities": self.imported_entities,
            "importedMessages": self.imported_messages,
            "bridgeAvailabilityTopic": self.availability_topic,
            "heartbeatTopic": self.heartbeat_topic,
            "tls": settings.mqtt_tls,
            "auth": bool(settings.mqtt_username),
            "lastConnectedAt": self.last_connected_at,
            "lastDisconnectedAt": self.last_disconnected_at,
            "lastHeartbeatAt": self.last_heartbeat_at,
            "reconnects": self.reconnects,
            "deviceOfflineTimeout": settings.device_offline_timeout_s,
        }

    def drain_events(self) -> list[dict[str, Any]]:
        with self._trigger_lock:
            events = list(self._trigger_events)
            self._trigger_events.clear()
        return events


mqtt_bridge = MqttBridge()
