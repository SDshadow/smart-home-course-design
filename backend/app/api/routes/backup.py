from typing import Any

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import require_permission
from app.api.schemas import BackupRestoreRequest, BackupSnapshotCreateRequest
from app.core.errors import NotFoundError
from app.data.backup import (
    create_snapshot,
    delete_snapshot,
    export_config,
    get_snapshot,
    list_snapshots,
    restore_config,
    serialize_snapshot,
)
from app.data.db import get_session
from app.data.models import User
from app.data.repositories import AuditRepository

router = APIRouter(prefix="/backup", tags=["backup"])


@router.get("/export")
async def export_backup(
    user: User = Depends(require_permission("admin")),
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    payload = await export_config(session)
    await AuditRepository(session).add(
        user.username,
        "backup.export",
        f"home:{payload['home']['id']}",
        {"summary": payload["summary"]},
    )
    await session.commit()
    return payload


@router.post("/restore")
async def restore_backup(
    payload: BackupRestoreRequest,
    user: User = Depends(require_permission("admin")),
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    result = await restore_config(session, payload.data)
    await AuditRepository(session).add(
        user.username,
        "backup.restore",
        f"home:{result['home']['id']}",
        {"restored": result["restored"], "entities": result["entities"]},
    )
    await session.commit()
    return {"ok": True, **result}


@router.get("/snapshots")
async def list_config_snapshots(
    user: User = Depends(require_permission("admin")),
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    rows = await list_snapshots(session)
    return {"items": [serialize_snapshot(row) for row in rows]}


@router.post("/snapshots")
async def create_config_snapshot(
    payload: BackupSnapshotCreateRequest,
    user: User = Depends(require_permission("admin")),
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    snapshot = await create_snapshot(session, label=payload.label, kind="manual")
    await AuditRepository(session).add(
        user.username,
        "backup.snapshot.create",
        f"snapshot:{snapshot.id}",
        {"label": snapshot.label},
    )
    await session.commit()
    return serialize_snapshot(snapshot)


@router.post("/snapshots/{snapshot_id}/restore")
async def restore_config_snapshot(
    snapshot_id: int,
    user: User = Depends(require_permission("admin")),
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    snapshot = await get_snapshot(session, snapshot_id)
    if snapshot is None:
        raise NotFoundError("配置快照不存在")
    result = await restore_config(session, snapshot.payload)
    await AuditRepository(session).add(
        user.username,
        "backup.snapshot.restore",
        f"snapshot:{snapshot.id}",
        {"label": snapshot.label, "restored": result["restored"]},
    )
    await session.commit()
    return {"ok": True, "snapshotId": snapshot.id, **result}


@router.delete("/snapshots/{snapshot_id}")
async def remove_config_snapshot(
    snapshot_id: int,
    user: User = Depends(require_permission("admin")),
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    snapshot = await get_snapshot(session, snapshot_id)
    if snapshot is None:
        raise NotFoundError("配置快照不存在")
    label = snapshot.label
    await delete_snapshot(session, snapshot)
    await AuditRepository(session).add(
        user.username,
        "backup.snapshot.delete",
        f"snapshot:{snapshot_id}",
        {"label": label},
    )
    await session.commit()
    return {"ok": True, "id": snapshot_id}
