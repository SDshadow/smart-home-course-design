"""Safety policy for natural-language device control (H6.5).

Two independent guards live here:

* **Whitelist** – when ``ASSIST_ALLOWED_TYPES`` is non-empty, only devices whose
  ``type_key`` is listed can be controlled through Assist / natural language.
  An empty list keeps the historical allow-all behaviour.
* **Confirmation** – global commands and devices listed in
  ``ASSIST_CONFIRM_TYPES`` are dangerous. Dangerous commands return a short-lived
  HMAC token bound to the actor, the normalized utterance and the resolved device
  IDs. The command only executes after that exact token is sent back, which stops
  clients from blindly replaying ``confirm: true``.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

from app.core.config import settings
from app.data.models import Device

GLOBAL_REASON = "global"


def normalize_text(text: str) -> str:
    return " ".join((text or "").split())


def _allowed_types() -> set[str]:
    return {item.strip() for item in settings.assist_allowed_types if item and item.strip()}


def _confirm_types() -> set[str]:
    return {item.strip() for item in settings.assist_confirm_types if item and item.strip()}


@dataclass
class SafetyDecision:
    allowed: bool
    dangerous: bool
    reasons: list[str] = field(default_factory=list)
    blocked: list[dict[str, Any]] = field(default_factory=list)


def evaluate_targets(parsed: dict[str, Any], devices: list[Device]) -> SafetyDecision:
    """Apply the Assist whitelist and decide whether confirmation is required."""

    allowed_types = _allowed_types()
    blocked = [
        {
            "deviceId": device.id,
            "deviceName": device.name,
            "typeKey": device.type_key,
        }
        for device in devices
        if allowed_types and device.type_key not in allowed_types
    ]

    reasons: list[str] = []
    if parsed.get("needsConfirmation"):
        reasons.append(GLOBAL_REASON)
    sensitive = sorted(
        {device.type_key for device in devices if device.type_key in _confirm_types()}
    )
    reasons.extend(f"type:{type_key}" for type_key in sensitive)

    return SafetyDecision(
        allowed=not blocked,
        dangerous=bool(reasons),
        reasons=reasons,
        blocked=blocked,
    )


def blocked_message(decision: SafetyDecision) -> str:
    types = sorted({item["typeKey"] for item in decision.blocked})
    return (
        "该指令涉及未授权的设备类型："
        + "、".join(types)
        + "。请先在 ASSIST_ALLOWED_TYPES 白名单中启用后再试。"
    )


def confirmation_targets(candidates: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [
        {
            "deviceId": item.get("deviceId"),
            "deviceName": item.get("deviceName"),
            "roomName": item.get("roomName"),
            "typeKey": item.get("typeKey"),
        }
        for item in candidates
    ]


def _sign(body: str) -> str:
    secret = settings.jwt_secret.encode("utf-8")
    return hmac.new(secret, body.encode("utf-8"), hashlib.sha256).hexdigest()[:40]


def _encode_payload(payload: dict[str, Any]) -> str:
    raw = json.dumps(
        payload, ensure_ascii=False, separators=(",", ":"), sort_keys=True
    ).encode("utf-8")
    return base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")


def issue_confirmation(
    actor: str,
    text: str,
    device_ids: list[int],
    *,
    ttl_s: int | None = None,
) -> dict[str, str]:
    """Create a stateless token bound to actor + utterance + targets."""

    ttl = settings.assist_confirm_ttl_s if ttl_s is None else ttl_s
    expires = int(time.time()) + max(1, int(ttl))
    body = _encode_payload(
        {
            "actor": actor,
            "text": normalize_text(text),
            "devices": sorted(device_ids),
            "exp": expires,
        }
    )
    return {
        "confirmationToken": f"{body}.{_sign(body)}",
        "confirmationExpiresAt": datetime.fromtimestamp(
            expires, tz=timezone.utc
        ).isoformat(),
    }


def verify_confirmation(
    token: str | None,
    actor: str,
    text: str,
    device_ids: list[int],
) -> bool:
    if not token or "." not in token:
        return False
    try:
        body, signature = token.rsplit(".", 1)
        if not hmac.compare_digest(_sign(body), signature):
            return False
        padded = body + "=" * (-len(body) % 4)
        payload = json.loads(base64.urlsafe_b64decode(padded).decode("utf-8"))
    except (ValueError, TypeError, json.JSONDecodeError):
        return False

    if payload.get("actor") != actor:
        return False
    if payload.get("text") != normalize_text(text):
        return False
    if payload.get("devices") != sorted(device_ids):
        return False
    return int(payload.get("exp") or 0) >= int(time.time())
