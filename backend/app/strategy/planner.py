"""Pure planning: turn scene/automation actions into concrete device commands.

Inputs are plain dictionaries, so this module stays free of SQL and transport
concerns and is easy to unit test.
"""

from typing import Any

from app.strategy.comfort import compute_comfort

DEVICE_TARGET_KEYS = {"room", "type", "deviceId"}


def _matches(device: dict[str, Any], target: dict[str, Any], room_context: str | None) -> bool:
    if "deviceId" in target:
        return device["id"] == target["deviceId"]
    room = target.get("room")
    if room == "$room":
        room = room_context
    if room and device.get("room_name") != room:
        return False
    type_key = target.get("type")
    if type_key and device.get("type_key") != type_key:
        return False
    return True


def _resolve_value(
    device: dict[str, Any],
    capability: str,
    value: Any,
    env_by_room: dict[int, dict[str, Any]],
    comfort_cfg: dict[str, Any],
    month: int,
) -> tuple[Any, str]:
    if value != "auto":
        return value, ""

    if capability != "target_temp":
        return value, ""

    env = env_by_room.get(device.get("room_id")) or {}
    decision = compute_comfort(
        indoor=env.get("temperature"),
        outdoor=env.get("outdoor_temp"),
        humidity=env.get("humidity"),
        month=month,
        config=comfort_cfg,
    )
    return decision.target, decision.reason


def plan_actions(
    actions: list[dict[str, Any]],
    devices: list[dict[str, Any]],
    env_by_room: dict[int, dict[str, Any]],
    comfort_cfg: dict[str, Any],
    month: int,
    *,
    room_context: str | None = None,
) -> list[dict[str, Any]]:
    intents: list[dict[str, Any]] = []

    for index, action in enumerate(actions):
        target = action.get("target") or {}
        capability = action.get("capability")
        raw_value = action.get("value")
        delay_ms = int(action.get("delay_ms", 0) or 0)

        matches = [device for device in devices if _matches(device, target, room_context)]
        if not matches:
            intents.append(
                {
                    "step": index,
                    "deviceId": None,
                    "deviceName": "",
                    "capability": capability,
                    "value": raw_value,
                    "delayMs": delay_ms,
                    "skip": True,
                    "skipReason": "未找到匹配设备",
                    "explanation": "",
                }
            )
            continue

        for device in matches:
            value, explanation = _resolve_value(
                device, capability, raw_value, env_by_room, comfort_cfg, month
            )
            if capability == "target_temp" and value is None:
                intents.append(
                    {
                        "step": index,
                        "deviceId": device["id"],
                        "deviceName": device.get("name", ""),
                        "capability": capability,
                        "value": None,
                        "delayMs": delay_ms,
                        "skip": True,
                        "skipReason": explanation or "当前策略建议自然通风",
                        "explanation": explanation,
                    }
                )
                continue

            intents.append(
                {
                    "step": index,
                    "deviceId": device["id"],
                    "deviceName": device.get("name", ""),
                    "capability": capability,
                    "value": value,
                    "delayMs": delay_ms,
                    "skip": False,
                    "skipReason": "",
                    "explanation": explanation,
                }
            )

    return intents
