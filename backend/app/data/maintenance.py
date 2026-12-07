"""Retention maintenance for history tables."""

import asyncio
from datetime import datetime, timedelta, timezone

from sqlalchemy import delete
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.data.db import SessionLocal
from app.data.models import DeviceStateLog, EntityStateLog


async def cleanup_history(session: AsyncSession, days: int | None = None) -> dict[str, int]:
    days = days or settings.history_retention_days
    cutoff = datetime.now(timezone.utc) - timedelta(days=days)
    entity_result = await session.execute(
        delete(EntityStateLog).where(EntityStateLog.ts < cutoff)
    )
    device_result = await session.execute(
        delete(DeviceStateLog).where(DeviceStateLog.ts < cutoff)
    )
    await session.commit()
    return {
        "entityLogs": entity_result.rowcount or 0,
        "deviceLogs": device_result.rowcount or 0,
        "retentionDays": days,
    }


async def history_cleanup_loop() -> None:
    while True:
        try:
            async with SessionLocal() as session:
                await cleanup_history(session)
        except asyncio.CancelledError:
            raise
        except Exception:  # noqa: BLE001 - maintenance must never crash the app
            pass
        await asyncio.sleep(settings.history_cleanup_interval_s)
