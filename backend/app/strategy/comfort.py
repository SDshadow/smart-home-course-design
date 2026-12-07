"""Comfort-oriented temperature model (F5).

The target temperature is computed from season, indoor/outdoor temperature and
humidity, then clamped into a comfort band. A hysteresis band prevents the AC
from toggling around a single threshold.
"""

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

DEFAULT_CONFIG: dict[str, Any] = {
    "summer_range": [24, 28],
    "winter_range": [18, 22],
    "hysteresis": 1.0,
    "humidity_coeff": 0.04,
    "transition_outdoor": [16, 26],
    "ac_min": 16,
    "ac_max": 30,
}


@dataclass
class ComfortDecision:
    target: int | None
    season: str
    season_label: str
    action: str
    reason: str
    comfort_range: list[int] = field(default_factory=list)
    indoor: float | None = None
    outdoor: float | None = None
    humidity: float | None = None


def resolve_season(month: int, outdoor: float | None) -> str:
    if outdoor is not None and outdoor >= 26:
        return "summer"
    if outdoor is not None and outdoor <= 5:
        return "winter"
    if month in (6, 7, 8, 9):
        return "summer"
    if month in (12, 1, 2):
        return "winter"
    return "transition"


SEASON_LABELS = {"summer": "夏季", "winter": "冬季", "transition": "春秋过渡季"}


def _clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))


def compute_comfort(
    *,
    indoor: float | None,
    outdoor: float | None,
    humidity: float | None,
    month: int | None = None,
    config: dict[str, Any] | None = None,
) -> ComfortDecision:
    cfg = {**DEFAULT_CONFIG, **(config or {})}
    month = month or datetime.now().month
    season = resolve_season(month, outdoor)
    label = SEASON_LABELS[season]

    if season == "transition":
        low, high = cfg["transition_outdoor"]
        if outdoor is not None and low <= outdoor <= high:
            reason = (
                f"当前为{label}，室外 {outdoor:.1f}℃ 处于 {low}~{high}℃ 舒适通风区间，"
                "建议优先自然通风，不启动空调。"
            )
            return ComfortDecision(
                target=None,
                season=season,
                season_label=label,
                action="ventilate",
                reason=reason,
                comfort_range=[low, high],
                indoor=indoor,
                outdoor=outdoor,
                humidity=humidity,
            )
        # Outside the ventilation window: treat as mild cooling/heating.
        season = "summer" if (outdoor or 24) >= 24 else "winter"
        label = SEASON_LABELS[season]

    if season == "summer":
        low, high = cfg["summer_range"]
        base = 26.0
        humidity_adj = ((humidity or 50) - 50) * cfg["humidity_coeff"]
        target = _clamp(base + humidity_adj, low, high)
    else:
        low, high = cfg["winter_range"]
        base = 20.0
        dry_adj = max(0.0, (60 - (humidity or 50))) * 0.03
        target = _clamp(base + dry_adj, low, high)

    target = int(round(_clamp(target, cfg["ac_min"], cfg["ac_max"])))
    hysteresis = cfg["hysteresis"]

    if indoor is None:
        action = "set_target"
        detail = "暂未获取室内温度，先按季节与湿度设定目标温度"
    elif season == "summer":
        # 夏季：高于目标 + 半个缓冲带才启动制冷，低于目标 - 半个缓冲带才停机，
        # 带内保持，避免在阈值附近反复启停（F5 滞回）。
        if indoor > target + hysteresis / 2:
            action = "cool"
            detail = f"室温高于目标 {hysteresis / 2:.1f}℃ 缓冲带，启动制冷"
        elif indoor < target - hysteresis / 2:
            action = "idle"
            detail = f"室温已低于目标 {hysteresis / 2:.1f}℃ 缓冲带，停止制冷"
        else:
            action = "maintain"
            detail = f"室温处于目标 ±{hysteresis / 2:.1f}℃ 缓冲带内，维持当前状态"
    else:
        # 冬季：低于目标 - 半个缓冲带才启动制热，高于目标 + 半个缓冲带才停机。
        if indoor < target - hysteresis / 2:
            action = "heat"
            detail = f"室温低于目标 {hysteresis / 2:.1f}℃ 缓冲带，启动制热"
        elif indoor > target + hysteresis / 2:
            action = "idle"
            detail = f"室温已高于目标 {hysteresis / 2:.1f}℃ 缓冲带，停止制热"
        else:
            action = "maintain"
            detail = f"室温处于目标 ±{hysteresis / 2:.1f}℃ 缓冲带内，维持当前状态"

    reason = (
        f"当前室温 {indoor:.1f}℃、湿度 {(humidity or 0):.0f}%、室外 {outdoor if outdoor is not None else '--'}℃，"
        f"按{label}温控策略（舒适区间 {low}~{high}℃）设定目标温度 {target}℃；{detail}。"
    )
    return ComfortDecision(
        target=target,
        season=season,
        season_label=label,
        action=action,
        reason=reason,
        comfort_range=[low, high],
        indoor=indoor,
        outdoor=outdoor,
        humidity=humidity,
    )


def should_toggle(current_power: bool, indoor: float | None, target: int, hysteresis: float) -> bool | None:
    """Return the desired power state, or None to keep the current one."""

    if indoor is None:
        return None
    if not current_power and indoor > target + hysteresis / 2:
        return True
    if current_power and indoor < target - hysteresis / 2:
        return False
    return None


def desired_power(decision: ComfortDecision, current_power: bool) -> bool | None:
    """把舒适决策翻译成空调开关命令（F5 滞回闭环）。

    - ``cool`` / ``heat``：超出缓冲带，需要开机；
    - ``idle``：已越过另一侧缓冲带，需要停机（本来就在关就不必再发）；
    - ``maintain`` / ``set_target`` / ``ventilate``：带内保持，不下发开关命令。
    """

    if decision.action in {"cool", "heat"}:
        return True
    if decision.action == "idle":
        return False if current_power else None
    return None

