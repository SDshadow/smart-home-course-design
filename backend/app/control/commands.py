"""Command chain: validate -> persist -> execute -> retry -> log -> broadcast."""

import asyncio
import random
import uuid
from datetime import datetime
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.errors import (
    CommandTimeoutError,
    DeviceOfflineError,
    DomainError,
    NotFoundError,
)
from app.core.ws import manager
from app.data.models import Command, Device, utcnow
from app.data.repositories import (
    AuditRepository,
    CommandRepository,
    DeviceRepository,
    FurnitureTypeRepository,
    SettingRepository,
)
from app.data.entities import sync_device_entities
from app.device.adapter import CommandFailure, SimulatedDeviceAdapter
from app.device.base import DeviceAdapter
from app.device.capabilities import validate_command
from app.device.mqtt_bridge import mqtt_bridge


def _iso(value: datetime | None) -> str | None:
    return value.isoformat() if value else None


class CommandService:
    def __init__(self, session: AsyncSession, adapter: DeviceAdapter | None = None) -> None:
        self.session = session
        self.adapter = adapter or SimulatedDeviceAdapter()
        self.devices = DeviceRepository(session)
        self.commands = CommandRepository(session)
        self.types = FurnitureTypeRepository(session)
        self.settings = SettingRepository(session)
        self.audit = AuditRepository(session)

    async def _capabilities(self, type_key: str) -> dict[str, Any] | None:
        type_row = await self.types.get_by_key(type_key)
        return type_row.capabilities if type_row else None

    async def _execute_vacuum(self, device: Device, value: Any) -> dict[str, Any]:
        """扫地机器人：把 action 枚举转成清扫状态机操作。"""
        from app.data.models import Home
        from app.device import vacuum_service

        home = await self.session.get(Home, device.home_id)
        if home is None:
            raise NotFoundError("家庭不存在")
        try:
            await vacuum_service.get_session(self.session, home)
        except ValueError as exc:
            raise CommandFailure(str(exc)) from exc
        if value == "start":
            sess = vacuum_service.start(device.home_id)
        elif value == "pause":
            sess = vacuum_service.pause(device.home_id)
        elif value == "resume":
            sess = vacuum_service.resume(device.home_id)
        elif value == "dock":
            sess = vacuum_service.dock(device.home_id)
        else:
            raise CommandFailure("不支持的扫地机器人指令")
        device.state = vacuum_service.device_state(sess)
        await vacuum_service.broadcast(device.home_id)
        return device.state

    async def execute(
        self,
        device: Device,
        capability: str,
        value: Any,
        *,
        actor: str = "user",
        request_id: str | None = None,
        source: str = "command",
        manual: bool = False,
        commit: bool = True,
    ) -> Command:
        capabilities = await self._capabilities(device.type_key)
        normalized = validate_command(capabilities, capability, value)

        request_id = request_id or uuid.uuid4().hex

        existing = await self.commands.by_request_id(request_id)
        if existing is not None:
            return existing

        command = await self.commands.create(
            device_id=device.id,
            request_id=request_id,
            capability=capability,
            value=normalized,
            issued_by=actor,
            payload={"source": source},
        )

        last_error: Exception | None = None
        attempts = max(1, settings.command_retries + 1)
        for attempt in range(attempts):
            command.retries = attempt
            try:
                if device.type_key == "vacuum" and capability == "action":
                    await self._execute_vacuum(device, normalized)
                else:
                    await asyncio.wait_for(
                        self.adapter.execute(device, capability, normalized),
                        timeout=settings.command_timeout_s,
                    )
                command.status = "ok"
                command.error = None
                command.finished_at = utcnow()
                device.online = True
                device.reported_at = utcnow()

                await self.devices.add_log(
                    device.id,
                    capability,
                    normalized,
                    source=source,
                    request_id=request_id,
                )
                if manual:
                    ttl = 1800
                    override_cfg = await self.settings.get("override", {})
                    if isinstance(override_cfg, dict):
                        ttl = int(override_cfg.get("ttl_s", ttl))
                    await self.devices.set_override(device.id, ttl_s=ttl, by_user=actor)
                await self.audit.add(
                    actor, "device.command", f"device:{device.id}", {"capability": capability, "value": normalized}
                )
                changed_entities = await sync_device_entities(self.session, device, source=source)
                if commit:
                    await self.session.commit()
                for entity in changed_entities:
                    mqtt_bridge.publish_entity(entity, device)
                await self._broadcast_state(device)
                await self._broadcast_result(command)
                return command
            except (CommandTimeoutError, asyncio.TimeoutError) as exc:
                last_error = exc
                command.status = "timeout"
                command.error = str(exc) or "设备响应超时"
            except DeviceOfflineError as exc:
                last_error = exc
                command.status = "failed"
                command.error = str(exc)
                device.online = False
                break
            except (CommandFailure, DomainError) as exc:
                last_error = exc
                command.status = "failed"
                command.error = str(exc)
            except Exception as exc:  # noqa: BLE001 - adapter boundary
                last_error = exc
                command.status = "failed"
                command.error = "设备适配器异常"

            if attempt < attempts - 1:
                await asyncio.sleep(0.15 * (attempt + 1) + random.random() * 0.05)

        command.finished_at = utcnow()
        if last_error is not None and command.error is None:
            command.error = str(last_error)
        await self.audit.add(
            actor, "device.command.failed", f"device:{device.id}", {"capability": capability, "error": command.error}
        )
        if commit:
            await self.session.commit()
        await self._broadcast_result(command)
        return command

    async def _broadcast_state(self, device: Device) -> None:
        await manager.broadcast(
            {
                "type": "device.state",
                "deviceId": device.id,
                "objectId": device.object_id,
                "state": device.state,
                "online": device.online,
                "reportedAt": _iso(device.reported_at),
            }
        )

    async def _broadcast_result(self, command: Command) -> None:
        await manager.broadcast(
            {
                "type": "command.result",
                "requestId": command.request_id,
                "commandId": command.id,
                "deviceId": command.device_id,
                "capability": command.capability,
                "value": command.value,
                "status": command.status,
                "retries": command.retries,
                "error": command.error,
            }
        )


async def apply_command(
    session: AsyncSession,
    device_id: int,
    capability: str,
    value: Any,
    *,
    actor: str = "user",
    request_id: str | None = None,
    source: str = "command",
    manual: bool = False,
    commit: bool = True,
) -> Command:
    device = await DeviceRepository(session).get(device_id)
    if device is None:
        raise NotFoundError("设备不存在")
    if not device.online:
        raise DeviceOfflineError()
    return await CommandService(session).execute(
        device,
        capability,
        value,
        actor=actor,
        request_id=request_id,
        source=source,
        manual=manual,
        commit=commit,
    )
