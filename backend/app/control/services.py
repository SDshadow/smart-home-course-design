"""Home Assistant style service registry and target resolution.

The registry is a small, explicit contract that mirrors what
``resolve_service_command`` already supports. It lets the frontend build a
service call dialog without hard-coding domains, and gives the REST endpoint a
single place to validate targets before touching a device.

Only the existing entity command chain is used (``EntityService.command``), so
service calls keep auditing, retries, MQTT publishing and state events exactly
the same as ``POST /api/entities/{entity_id}/commands``.
"""

from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.control.entities import EntityService, resolve_service_command
from app.core.errors import DomainError, NotFoundError, ValidationError
from app.core.ha_state import state_dict
from app.data.models import Entity, Home
from app.data.repositories import DeviceRepository, EntityRepository


def _number(name: str, *, min: float, max: float, step: float = 1, unit: str | None = None) -> dict[str, Any]:
    schema: dict[str, Any] = {"min": min, "max": max, "step": step, "mode": "slider"}
    if unit:
        schema["unit"] = unit
    return {"name": name, "required": True, "selector": {"number": schema}}


def _select(name: str, options: list[str]) -> dict[str, Any]:
    return {"name": name, "required": True, "selector": {"select": {"options": list(options)}}}


def _target(domain: str) -> dict[str, Any]:
    return {"entity": {"domain": [domain]}}


def _service(
    domain: str,
    name: str,
    description: str,
    fields: dict[str, Any] | None = None,
) -> dict[str, Any]:
    return {
        "name": name,
        "description": description,
        "fields": fields or {},
        "target": _target(domain),
    }


DOMAIN_LABELS = {
    "light": "灯光",
    "switch": "开关",
    "climate": "温控",
    "cover": "窗帘",
    "humidifier": "除湿机",
    "media_player": "媒体播放器",
}

# Supported service calls per domain. Keep this in sync with
# ``app.control.entities.resolve_service_command``.
SERVICE_REGISTRY: dict[str, dict[str, dict[str, Any]]] = {
    "light": {
        "turn_on": _service("light", "打开", "打开灯光"),
        "turn_off": _service("light", "关闭", "关闭灯光"),
        "set_brightness": _service(
            "light",
            "设置亮度",
            "调整灯光亮度百分比",
            {"brightness_pct": _number("亮度", min=0, max=100, unit="%")},
        ),
        "set_color_temp": _service(
            "light",
            "设置色温",
            "调整灯光色温",
            {"color_temp_kelvin": _number("色温", min=2700, max=6500, step=100, unit="K")},
        ),
    },
    "switch": {
        "turn_on": _service("switch", "打开", "打开开关"),
        "turn_off": _service("switch", "关闭", "关闭开关"),
    },
    "climate": {
        "turn_on": _service("climate", "打开", "打开温控设备"),
        "turn_off": _service("climate", "关闭", "关闭温控设备"),
        "set_temperature": _service(
            "climate",
            "设置温度",
            "设置目标温度",
            {"temperature": _number("目标温度", min=16, max=30, unit="°C")},
        ),
        "set_hvac_mode": _service(
            "climate",
            "设置模式",
            "切换制冷/制热等模式",
            {"hvac_mode": _select("模式", ["cool", "heat", "dry", "fan", "auto"])},
        ),
        "set_fan_mode": _service(
            "climate",
            "设置风速",
            "切换风速档位",
            {"fan_mode": _select("风速", ["low", "mid", "high", "auto"])},
        ),
    },
    "cover": {
        "open_cover": _service("cover", "打开", "完全打开窗帘"),
        "close_cover": _service("cover", "关闭", "完全关闭窗帘"),
        "set_cover_position": _service(
            "cover",
            "设置开合度",
            "设置窗帘位置百分比",
            {"position": _number("位置", min=0, max=100, unit="%")},
        ),
    },
    "humidifier": {
        "turn_on": _service("humidifier", "打开", "打开除湿机"),
        "turn_off": _service("humidifier", "关闭", "关闭除湿机"),
        "set_humidity": _service(
            "humidifier",
            "设置目标湿度",
            "设置目标湿度百分比",
            {"humidity": _number("湿度", min=30, max=80, unit="%")},
        ),
        "set_mode": _service(
            "humidifier",
            "设置模式",
            "切换除湿机风速档位",
            {"mode": _select("模式", ["low", "mid", "high", "auto"])},
        ),
    },
    "media_player": {
        "turn_on": _service("media_player", "打开", "打开媒体设备"),
        "turn_off": _service("media_player", "关闭", "关闭媒体设备"),
        "volume_set": _service(
            "media_player",
            "设置音量",
            "设置 0–1 音量",
            {"volume_level": _number("音量", min=0, max=1, step=0.01)},
        ),
        "select_source": _service(
            "media_player",
            "切换输入源",
            "切换媒体输入源",
            {"source": _select("输入源", ["hdmi1", "hdmi2", "cast"])},
        ),
    },
}


def service_registry() -> list[dict[str, Any]]:
    """Return the HA ``GET /api/services`` payload."""

    return [
        {"domain": domain, "name": DOMAIN_LABELS[domain], "services": services}
        for domain, services in SERVICE_REGISTRY.items()
    ]


def _coerce_id(value: Any, key: str) -> int:
    try:
        return int(value)
    except (TypeError, ValueError) as exc:
        raise ValidationError(f"target.{key} 必须是整数") from exc


def _id_list(value: Any, key: str) -> list[Any]:
    if value is None:
        return []
    if isinstance(value, (str, int)):
        return [value]
    if isinstance(value, (list, tuple)):
        return [item for item in value if item is not None]
    raise ValidationError(f"target.{key} 必须是单个值或数组")


async def resolve_target_entities(
    session: AsyncSession,
    home: Home,
    domain: str,
    target: dict[str, Any] | None,
) -> list[Entity]:
    """Resolve ``entity_id`` / ``device_id`` / ``area_id`` targets to entities.

    Explicit entity targets must already belong to ``domain``; device and area
    targets are filtered by domain, matching Home Assistant behaviour.
    """

    target = target or {}
    entity_ids = _id_list(target.get("entity_id"), "entity_id")
    device_ids = _id_list(target.get("device_id"), "device_id")
    area_ids = _id_list(target.get("area_id"), "area_id")

    if not (entity_ids or device_ids or area_ids):
        raise ValidationError("服务调用缺少 target（entity_id/device_id/area_id）")

    entities: list[Entity] = []
    seen: set[int] = set()

    def add(entity: Entity | None) -> None:
        if entity is None or entity.id in seen or entity.domain != domain:
            return
        seen.add(entity.id)
        entities.append(entity)

    for raw in entity_ids:
        entity = await EntityRepository(session).get(str(raw))
        if entity is None:
            raise NotFoundError(f"实体 {raw} 不存在")
        if entity.domain != domain:
            raise ValidationError(
                f"实体 {entity.entity_id} 属于 {entity.domain}，不能调用 {domain} 服务"
            )
        add(entity)

    devices = DeviceRepository(session)
    for raw in device_ids:
        device = await devices.get(_coerce_id(raw, "device_id"))
        if device is None or device.home_id != home.id:
            raise NotFoundError(f"设备 {raw} 不存在")
        for entity in await EntityRepository(session).list_by_device(device.id):
            add(entity)

    entities_repo = EntityRepository(session)
    for raw in area_ids:
        area_id = _coerce_id(raw, "area_id")
        for entity in await entities_repo.list_by_home(home.id, domain=domain, area_id=area_id):
            add(entity)

    return entities


async def execute_service_call(
    session: AsyncSession,
    home: Home,
    domain: str,
    service: str,
    *,
    target: dict[str, Any] | None = None,
    data: dict[str, Any] | None = None,
    actor: str = "user",
    request_id: str | None = None,
) -> dict[str, Any]:
    """Validate and execute one service call against every matched entity."""

    services = SERVICE_REGISTRY.get(domain)
    if services is None or service not in services:
        raise NotFoundError(f"服务 {domain}.{service} 不存在")

    entities = await resolve_target_entities(session, home, domain, target)
    service_data = data or {}
    # Fail fast on unknown/missing service data before touching any device.
    if entities:
        resolve_service_command(entities[0], service, service_data)
    single_request = request_id if len(entities) == 1 else None

    changed: list[dict[str, Any]] = []
    results: list[dict[str, Any]] = []
    for entity in entities:
        try:
            entity, command = await EntityService(session).command(
                entity.entity_id,
                service,
                service_data,
                actor=actor,
                request_id=single_request,
            )
        except DomainError as exc:
            results.append(
                {"entityId": entity.entity_id, "status": "failed", "error": exc.message}
            )
            continue

        status = "ok" if command.status == "ok" else "failed"
        changed.append(state_dict(entity))
        results.append(
            {
                "entityId": entity.entity_id,
                "status": status,
                "error": command.error,
                "commandId": command.id,
                "requestId": command.request_id,
                "capability": command.capability,
                "value": command.value,
            }
        )

    success = bool(entities) and all(item["status"] == "ok" for item in results)
    return {
        "domain": domain,
        "service": service,
        "success": success,
        "count": len(results),
        "changed": changed,
        "results": results,
    }
