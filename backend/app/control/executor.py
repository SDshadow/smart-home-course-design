"""Execute a concrete intent plan with per-step progress feedback."""

import asyncio
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.control.commands import CommandService
from app.core.errors import DomainError
from app.core.ws import manager
from app.data.models import utcnow
from app.data.repositories import DeviceRepository


def _message(intent: dict[str, Any], status: str, error: str | None = None) -> str:
    name = intent.get("deviceName") or "设备"
    capability = intent.get("capability")
    if status == "skipped":
        return f"{name}：跳过（{intent.get('skipReason') or '无需执行'}）"
    if status == "failed":
        return f"{name} {capability} 执行失败：{error or '未知错误'}"
    value = intent.get("value")
    return f"{name} {capability} → {value}"


async def execute_plan(
    session: AsyncSession,
    intents: list[dict[str, Any]],
    *,
    actor: str,
    source: str,
    progress_type: str = "scene.progress",
    run_id: int | None = None,
    scene_name: str = "",
) -> dict[str, Any]:
    total = len(intents)
    trace: list[dict[str, Any]] = []
    ok = failed = skipped = 0

    for index, intent in enumerate(intents):
        delay_ms = int(intent.get("delayMs") or 0)
        if delay_ms > 0:
            await asyncio.sleep(delay_ms / 1000)

        status = "ok"
        error: str | None = None

        if intent.get("skip"):
            status = "skipped"
            skipped += 1
        else:
            device = await DeviceRepository(session).get(intent["deviceId"])
            if device is None:
                status = "failed"
                error = "设备不存在"
                failed += 1
            else:
                try:
                    command = await CommandService(session).execute(
                        device,
                        intent["capability"],
                        intent["value"],
                        actor=actor,
                        source=source,
                        manual=False,
                        commit=False,
                    )
                    if command.status != "ok":
                        status = "failed"
                        error = command.error or "下发失败"
                        failed += 1
                    else:
                        ok += 1
                except DomainError as exc:
                    status = "failed"
                    error = exc.message
                    failed += 1
                except Exception as exc:  # noqa: BLE001
                    status = "failed"
                    error = str(exc)
                    failed += 1
                await session.commit()

        item = {
            "step": index + 1,
            "deviceId": intent.get("deviceId"),
            "deviceName": intent.get("deviceName"),
            "capability": intent.get("capability"),
            "value": intent.get("value"),
            "status": status,
            "message": _message(intent, status, error),
            "explanation": intent.get("explanation") or "",
            "ts": utcnow().isoformat(),
        }
        trace.append(item)

        await manager.broadcast(
            {
                "type": progress_type,
                "runId": run_id,
                "sceneName": scene_name,
                "step": index + 1,
                "total": total,
                "status": "running",
                "item": item,
            }
        )

    final_status = "ok" if failed == 0 else ("partial" if ok > 0 else "failed")
    await manager.broadcast(
        {
            "type": progress_type,
            "runId": run_id,
            "sceneName": scene_name,
            "step": total,
            "total": total,
            "status": final_status,
            "message": f"执行完成：成功 {ok}，失败 {failed}，跳过 {skipped}",
        }
    )
    return {"status": final_status, "trace": trace, "ok": ok, "failed": failed, "skipped": skipped}
