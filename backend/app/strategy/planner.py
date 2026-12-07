"""Pure planning: turn scene/automation actions into concrete device commands.

Inputs are plain dictionaries, so this module stays free of SQL and transport
concerns and is easy to unit test.
"""

from typing import Any

from app.strategy.comfort import ComfortDecision, compute_comfort, desired_power

DEVICE_TARGET_KEYS = {"room", "type", "deviceId"}
MAX_DELAY_MS = 60_000  # 单个动作最多等 60 秒，防止误填卡住后台执行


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
) -> tuple[Any, str, ComfortDecision | None]:
    """Return (value, explanation, comfort decision).

    ``decision`` is only produced for ``target_temp: auto`` so the planner can
    also translate it into an explicit power on/off command (F5 滞回闭环).
    """

    if value != "auto":
        return value, "", None

    if capability != "target_temp":
        return value, "", None

    env = env_by_room.get(device.get("room_id")) or {}
    decision = compute_comfort(
        indoor=env.get("temperature"),
        outdoor=env.get("outdoor_temp"),
        humidity=env.get("humidity"),
        month=month,
        config=comfort_cfg,
    )
    return decision.target, decision.reason, decision


def _safe_delay_ms(action: dict[str, Any]) -> int:
    try:
        raw = int(action.get("delay_ms", 0) or 0)
    except (TypeError, ValueError):
        return 0
    return max(0, min(raw, MAX_DELAY_MS))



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
        delay_ms = _safe_delay_ms(action)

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
            value, explanation, decision = _resolve_value(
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

            # F5 滞回闭环：设定目标温度后，按「目标 ± 半个缓冲带」再下发一次开关，
            # 到温自动停机、偏温自动开机；带内维持则不发开关命令。
            if decision is not None:
                current_power = bool((device.get("state") or {}).get("power"))
                power = desired_power(decision, current_power)
                if power is not None:
                    intents.append(
                        {
                            "step": index,
                            "deviceId": device["id"],
                            "deviceName": device.get("name", ""),
                            "capability": "power",
                            "value": power,
                            "delayMs": 0,
                            "skip": False,
                            "skipReason": "",
                            "explanation": f"{explanation}；因此{'开启' if power else '关闭'}空调",
                        }
                    )

    return intents
