"""Entity-level services: query, history and HA-style service calls."""

from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.control.commands import CommandService
from app.core.errors import NotFoundError, ValidationError
from app.data.models import Entity
from app.data.repositories import DeviceRepository, EntityRepository


def _number(data: dict[str, Any], *keys: str) -> float | int | None:
    for key in keys:
        if key in data and data[key] is not None:
            try:
                return float(data[key])
            except (TypeError, ValueError):
                raise ValidationError(f"参数 {key} 必须是数值")
    return None


def resolve_service_command(
    entity: Entity, service: str, data: dict[str, Any] | None = None
) -> tuple[str, Any]:
    """Translate an HA-style service call into a device capability command."""

    data = data or {}
    domain = entity.domain

    if domain == "light":
        if service in {"turn_on", "on"}:
            return "power", True
        if service in {"turn_off", "off"}:
            return "power", False
        if service in {"set_brightness", "brightness"}:
            if "brightness_pct" in data:
                value = _number(data, "brightness_pct")
            else:
                raw = _number(data, "brightness")
                value = None if raw is None else round(float(raw) / 2.55)
            if value is None:
                raise ValidationError("缺少 brightness 参数")
            return "brightness", max(0, min(100, int(value)))
        if service in {"set_color_temp", "color_temp"}:
            value = _number(data, "color_temp_kelvin", "color_temp")
            if value is None:
                raise ValidationError("缺少 color_temp 参数")
            return "color_temp", int(value)

    elif domain == "climate":
        if service in {"turn_on", "on"}:
            return "power", True
        if service in {"turn_off", "off"}:
            return "power", False
        if service in {"set_temperature", "temperature"}:
            value = _number(data, "temperature", "target_temp")
            if value is None:
                raise ValidationError("缺少 temperature 参数")
            return "target_temp", int(round(value))
        if service in {"set_hvac_mode", "hvac_mode"}:
            value = data.get("hvac_mode") or data.get("mode")
            if value is None:
                raise ValidationError("缺少 hvac_mode 参数")
            return "mode", value
        if service in {"set_fan_mode", "fan_mode"}:
            value = data.get("fan_mode") or data.get("fan_speed")
            if value is None:
                raise ValidationError("缺少 fan_mode 参数")
            return "fan_speed", value

    elif domain == "cover":
        if service in {"open_cover", "open"}:
            return "opening", 100
        if service in {"close_cover", "close"}:
            return "opening", 0
        if service in {"set_cover_position", "set_position"}:
            value = _number(data, "position", "opening")
            if value is None:
                raise ValidationError("缺少 position 参数")
            return "opening", max(0, min(100, int(value)))

    elif domain == "humidifier":
        if service in {"turn_on", "on"}:
            return "power", True
        if service in {"turn_off", "off"}:
            return "power", False
        if service in {"set_humidity", "humidity"}:
            value = _number(data, "humidity", "target_humidity")
            if value is None:
                raise ValidationError("缺少 humidity 参数")
            return "target_humidity", int(value)
        if service in {"set_mode", "set_fan_mode", "mode", "fan_mode"}:
            value = data.get("mode") or data.get("fan_mode")
            if value is None:
                raise ValidationError("缺少 mode 参数")
            return "fan_speed", value

    elif domain == "media_player":
        if service in {"turn_on", "on"}:
            return "power", True
        if service in {"turn_off", "off"}:
            return "power", False
        if service in {"volume_set", "set_volume"}:
            value = _number(data, "volume_level", "volume")
            if value is None:
                raise ValidationError("缺少 volume_level 参数")
            if value <= 1:
                value *= 100
            return "volume", max(0, min(100, int(value)))
        if service in {"select_source", "source"}:
            value = data.get("source") or data.get("input")
            if value is None:
                raise ValidationError("缺少 source 参数")
            return "input", value

    elif domain == "switch":
        if service in {"turn_on", "on"}:
            return "power", True
        if service in {"turn_off", "off"}:
            return "power", False

    elif domain == "vacuum":
        if service in {"start", "vacuum_start"}:
            return "action", "start"
        if service in {"pause", "vacuum_pause"}:
            return "action", "pause"
        if service in {"resume", "vacuum_resume"}:
            return "action", "resume"
        if service in {"dock", "return_to_base", "return_home", "vacuum_dock"}:
            return "action", "dock"

    raise ValidationError(f"实体 {entity.entity_id} 不支持服务 {service}")


class EntityService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.entities = EntityRepository(session)
        self.devices = DeviceRepository(session)

    async def get(self, entity_id: str) -> Entity:
        entity = await self.entities.get(entity_id)
        if entity is None:
            raise NotFoundError(f"实体 {entity_id} 不存在")
        return entity

    async def list(
        self,
        home_id: int,
        *,
        domain: str | None = None,
        area_id: int | None = None,
        device_id: int | None = None,
        keyword: str | None = None,
    ) -> list[Entity]:
        return await self.entities.list_by_home(
            home_id, domain=domain, area_id=area_id, device_id=device_id, keyword=keyword
        )

    async def history(self, entity_id: str, limit: int = 200):
        await self.get(entity_id)
        return await self.entities.history(entity_id, limit)

    async def command(
        self,
        entity_id: str,
        service: str,
        data: dict[str, Any] | None = None,
        *,
        actor: str = "user",
        request_id: str | None = None,
    ) -> tuple[Entity, Any]:
        entity = await self.get(entity_id)
        device = await self.devices.get(entity.device_id)
        if device is None:
            raise NotFoundError("实体绑定的设备不存在")
        capability, value = resolve_service_command(entity, service, data)
        command = await CommandService(self.session).execute(
            device,
            capability,
            value,
            actor=actor,
            request_id=request_id,
            source="entity",
            manual=True,
        )
        await self.session.refresh(entity)
        return entity, command
