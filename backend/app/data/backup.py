"""Configuration backup, restore and scheduled snapshots.

Only durable configuration is exported. Runtime telemetry (state logs, command
history, notifications, audit trail), credentials (users, password hashes, API
tokens) and automation/scene run history are intentionally excluded so a backup
file can be shared without leaking secrets.

Restore replaces the configuration of the current home. Primary keys are
re-assigned on import and room/furniture references are remapped, which keeps
the feature portable across fresh databases where auto-increment counters may
differ. Entities are regenerated from the restored devices afterwards.
"""

from __future__ import annotations

import asyncio
import json
from datetime import datetime
from typing import Any

from sqlalchemy import DateTime, delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.errors import ValidationError
from app.data.db import SessionLocal
from app.data.entities import sync_all_entities
from app.data.models import (
    AppSetting,
    Automation,
    AutomationRule,
    AutomationRun,
    Command,
    ConfigSnapshot,
    DashboardLayout,
    Device,
    DeviceOverride,
    DeviceStateLog,
    Entity,
    EntityStateLog,
    Floorplan,
    Furniture,
    FurnitureType,
    Home,
    Room,
    Scene,
    SceneRun,
    utcnow,
)
from app.data.repositories import HomeRepository

BACKUP_VERSION = 1

# Insert/restore order respects foreign keys. Tables without a ``home_id`` are
# global configuration shared by every home (types and key/value settings).
BACKUP_MODELS: dict[str, Any] = {
    "rooms": Room,
    "furniture_types": FurnitureType,
    "floorplans": Floorplan,
    "furniture": Furniture,
    "devices": Device,
    "scenes": Scene,
    "automation_rules": AutomationRule,
    "automations": Automation,
    "app_settings": AppSetting,
    "dashboard_layouts": DashboardLayout,
}

RESTORE_ORDER = tuple(BACKUP_MODELS)

HOME_SCOPED = {
    "rooms",
    "floorplans",
    "furniture",
    "devices",
    "scenes",
    "automation_rules",
    "automations",
    "dashboard_layouts",
}


def _iso(value: datetime | None) -> str | None:
    return value.isoformat() if value else None


def _row_to_dict(row: Any) -> dict[str, Any]:
    data: dict[str, Any] = {}
    for column in row.__table__.columns:
        value = getattr(row, column.name)
        if isinstance(value, datetime):
            value = _iso(value)
        data[column.name] = value
    return data


def _order_by(model: Any):
    return getattr(model, "id", getattr(model, "key", None))


async def export_config(session: AsyncSession, home_id: int | None = None) -> dict[str, Any]:
    """Return a JSON-serialisable configuration document for one home."""

    home = (
        await session.get(Home, home_id)
        if home_id is not None
        else await HomeRepository(session).first()
    )
    if home is None:
        raise ValidationError("尚未初始化家庭数据，无法导出配置")

    tables: dict[str, list[dict[str, Any]]] = {}
    for key, model in BACKUP_MODELS.items():
        statement = select(model)
        if key in HOME_SCOPED:
            statement = statement.where(model.home_id == home.id)
        order = _order_by(model)
        if order is not None:
            statement = statement.order_by(order)
        rows = list(await session.scalars(statement))
        tables[key] = [_row_to_dict(row) for row in rows]

    return {
        "version": BACKUP_VERSION,
        "exportedAt": _iso(utcnow()),
        "home": {
            "id": home.id,
            "name": home.name,
            "areaM2": home.area_m2,
        },
        "summary": {key: len(rows) for key, rows in tables.items()},
        "tables": tables,
    }


def _validate_payload(payload: Any) -> dict[str, list[dict[str, Any]]]:
    if not isinstance(payload, dict):
        raise ValidationError("备份内容必须是 JSON 对象")
    if payload.get("version") != BACKUP_VERSION:
        raise ValidationError(f"不支持的备份版本，需要 version={BACKUP_VERSION}")
    tables = payload.get("tables")
    if not isinstance(tables, dict):
        raise ValidationError("备份缺少 tables 配置段")

    missing = [key for key in BACKUP_MODELS if key not in tables]
    if missing:
        raise ValidationError(f"备份缺少配置段：{', '.join(missing)}")

    cleaned: dict[str, list[dict[str, Any]]] = {}
    for key in BACKUP_MODELS:
        rows = tables[key]
        if not isinstance(rows, list) or any(not isinstance(row, dict) for row in rows):
            raise ValidationError(f"配置段 {key} 必须是对象数组")
        cleaned[key] = rows
    return cleaned


def _to_datetime(value: Any) -> Any:
    if isinstance(value, str):
        try:
            return datetime.fromisoformat(value)
        except ValueError as exc:  # pragma: no cover - defensive
            raise ValidationError(f"无效的时间格式：{value}") from exc
    return value


def _prepare_row(key: str, raw: dict[str, Any], home: Home, id_maps: dict[str, dict[Any, int]]) -> Any:
    model = BACKUP_MODELS[key]
    allowed = {column.name for column in model.__table__.columns}
    data = {field: value for field, value in raw.items() if field in allowed}
    old_id = data.pop("id", None)

    if key in HOME_SCOPED:
        data["home_id"] = home.id

    for column in model.__table__.columns:
        if column.name in data and isinstance(column.type, DateTime):
            data[column.name] = _to_datetime(data[column.name])

    if key == "furniture" and data.get("room_id") is not None:
        data["room_id"] = _map_reference("rooms", data["room_id"], id_maps)
    if key == "devices":
        if data.get("room_id") is not None:
            data["room_id"] = _map_reference("rooms", data["room_id"], id_maps)
        if data.get("furniture_id") is not None:
            data["furniture_id"] = _map_reference("furniture", data["furniture_id"], id_maps)

    return model(**data), old_id


def _map_reference(table: str, old_id: Any, id_maps: dict[str, dict[Any, int]]) -> int:
    mapping = id_maps.get(table, {})
    if old_id not in mapping:
        raise ValidationError(f"备份引用了不存在的 {table}.id={old_id}")
    return mapping[old_id]


async def _clear_current_home_config(session: AsyncSession, home: Home) -> None:
    device_ids = select(Device.id).where(Device.home_id == home.id)
    entity_ids = select(Entity.id).where(Entity.device_id.in_(device_ids))
    scene_ids = select(Scene.id).where(Scene.home_id == home.id)
    automation_ids = select(Automation.id).where(Automation.home_id == home.id)

    await session.execute(delete(EntityStateLog).where(EntityStateLog.entity_pk.in_(entity_ids)))
    await session.execute(delete(Entity).where(Entity.device_id.in_(device_ids)))
    await session.execute(delete(Command).where(Command.device_id.in_(device_ids)))
    await session.execute(delete(DeviceOverride).where(DeviceOverride.device_id.in_(device_ids)))
    await session.execute(delete(DeviceStateLog).where(DeviceStateLog.device_id.in_(device_ids)))
    await session.execute(delete(Device).where(Device.home_id == home.id))

    await session.execute(delete(Furniture).where(Furniture.home_id == home.id))
    await session.execute(delete(Floorplan).where(Floorplan.home_id == home.id))
    await session.execute(delete(Room).where(Room.home_id == home.id))

    await session.execute(delete(SceneRun).where(SceneRun.scene_id.in_(scene_ids)))
    await session.execute(delete(Scene).where(Scene.home_id == home.id))

    await session.execute(delete(AutomationRun).where(AutomationRun.automation_id.in_(automation_ids)))
    await session.execute(delete(Automation).where(Automation.home_id == home.id))
    await session.execute(delete(AutomationRule).where(AutomationRule.home_id == home.id))
    await session.execute(delete(DashboardLayout).where(DashboardLayout.home_id == home.id))

    await session.execute(delete(AppSetting))
    await session.execute(delete(FurnitureType))


async def restore_config(session: AsyncSession, payload: Any) -> dict[str, Any]:
    """Replace the current home configuration with the supplied backup."""

    tables = _validate_payload(payload)
    home = await HomeRepository(session).first()
    if home is None:
        raise ValidationError("尚未初始化家庭数据，无法恢复配置")

    meta = payload.get("home") if isinstance(payload.get("home"), dict) else {}
    if meta.get("name"):
        home.name = str(meta["name"])[:128]
    area = meta.get("areaM2", meta.get("area_m2"))
    if area is not None:
        home.area_m2 = float(area)

    await _clear_current_home_config(session, home)

    id_maps: dict[str, dict[Any, int]] = {}
    counts: dict[str, int] = {}
    for key in RESTORE_ORDER:
        model = BACKUP_MODELS[key]
        inserted: list[tuple[Any, Any]] = []
        for raw in tables[key]:
            row, old_id = _prepare_row(key, raw, home, id_maps)
            session.add(row)
            inserted.append((old_id, row))
        await session.flush()
        id_maps[key] = {
            old_id: row.id for old_id, row in inserted if old_id is not None
        }
        counts[key] = len(inserted)

    entities = await sync_all_entities(session)
    await session.commit()
    return {
        "restored": counts,
        "entities": len(entities),
        "home": {"id": home.id, "name": home.name},
    }


def serialize_snapshot(snapshot: ConfigSnapshot) -> dict[str, Any]:
    payload = snapshot.payload or {}
    return {
        "id": snapshot.id,
        "label": snapshot.label,
        "kind": snapshot.kind,
        "createdAt": _iso(snapshot.created_at),
        "size": len(json.dumps(payload, ensure_ascii=False)),
        "home": payload.get("home", {}),
        "summary": payload.get("summary", {}),
    }


async def list_snapshots(session: AsyncSession) -> list[ConfigSnapshot]:
    return list(
        await session.scalars(
            select(ConfigSnapshot).order_by(
                ConfigSnapshot.created_at.desc(), ConfigSnapshot.id.desc()
            )
        )
    )


async def create_snapshot(
    session: AsyncSession,
    *,
    label: str = "配置快照",
    kind: str = "manual",
    retention: int | None = None,
) -> ConfigSnapshot:
    payload = await export_config(session)
    snapshot = ConfigSnapshot(
        label=(label.strip() or "配置快照")[:128],
        kind=kind if kind in {"manual", "scheduled"} else "manual",
        payload=payload,
    )
    session.add(snapshot)
    await session.flush()

    keep = max(1, retention or settings.backup_snapshot_retention)
    rows = await list_snapshots(session)
    for stale in rows[keep:]:
        await session.delete(stale)

    await session.commit()
    await session.refresh(snapshot)
    return snapshot


async def get_snapshot(session: AsyncSession, snapshot_id: int) -> ConfigSnapshot | None:
    return await session.get(ConfigSnapshot, snapshot_id)


async def delete_snapshot(session: AsyncSession, snapshot: ConfigSnapshot) -> None:
    await session.delete(snapshot)
    await session.commit()


async def snapshot_loop() -> None:
    """Create a scheduled snapshot every interval and prune old ones."""

    while True:
        await asyncio.sleep(max(60, settings.backup_snapshot_interval_s))
        try:
            async with SessionLocal() as session:
                await create_snapshot(session, label="自动快照", kind="scheduled")
        except asyncio.CancelledError:
            raise
        except Exception:  # noqa: BLE001 - background backup must not crash the app
            pass
