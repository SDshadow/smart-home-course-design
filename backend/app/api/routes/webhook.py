import json
from typing import Any

from fastapi import APIRouter, Request

from app.strategy.automation_engine import automation_engine

router = APIRouter(prefix="/webhook", tags=["webhook"])


@router.post("/{webhook_id}")
async def receive_webhook(webhook_id: str, request: Request) -> dict[str, Any]:
    """Fire automations whose trigger is ``{"platform":"webhook","webhook_id":...}``.

    The body may be JSON or plain text; it is stored in the automation run
    trigger and exposed to actions as ``{{ trigger.payload.* }}``.
    """

    raw = await request.body()
    payload: dict[str, Any] = {}
    if raw:
        try:
            decoded = json.loads(raw)
        except (json.JSONDecodeError, UnicodeDecodeError):
            decoded = {"raw": raw.decode("utf-8", errors="replace")}
        payload = decoded if isinstance(decoded, dict) else {"value": decoded}

    run_ids = await automation_engine.trigger_webhook(webhook_id, payload)
    return {"webhookId": webhook_id, "matched": len(run_ids), "runIds": run_ids}
