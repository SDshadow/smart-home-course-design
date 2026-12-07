"""F5：滞回闭环（到温停机/偏温开机）、场景条件、动作参数校验。"""

import pytest
from pydantic import ValidationError

from app.api.schemas import SceneCreateRequest
from app.strategy.planner import plan_actions
from app.strategy.scene_service import _check_scene_condition


def _ac(power: bool) -> dict[str, object]:
    return {
        "id": 7,
        "name": "主卧空调",
        "room_id": 2,
        "room_name": "主卧",
        "type_key": "ac",
        "state": {"power": power, "target_temp": 26},
        "online": True,
    }


def _plan(
    indoor: float, humidity: float, month: int, power: bool, outdoor: float = 35.0
) -> list[dict[str, object]]:
    actions = [{"target": {"room": "主卧"}, "capability": "target_temp", "value": "auto"}]
    env = {2: {"temperature": indoor, "outdoor_temp": outdoor, "humidity": humidity}}
    return plan_actions(actions, [_ac(power)], env, {}, month)


def test_summer_hot_room_switches_ac_on():
    intents = _plan(indoor=31.0, humidity=72, month=7, power=False)
    assert [(item["capability"], item["value"]) for item in intents] == [
        ("target_temp", 27),
        ("power", True),
    ]
    assert "开启" in intents[1]["explanation"]


def test_summer_room_inside_band_keeps_power():
    intents = _plan(indoor=26.2, humidity=55, month=7, power=True)
    assert [item["capability"] for item in intents] == ["target_temp"]


def test_summer_cool_room_switches_ac_off():
    intents = _plan(indoor=23.0, humidity=55, month=7, power=True)
    assert [(item["capability"], item["value"]) for item in intents] == [
        ("target_temp", 26),
        ("power", False),
    ]
    assert "关闭" in intents[1]["explanation"]


def test_winter_cold_room_switches_heating_on():
    intents = _plan(indoor=16.5, humidity=35, month=1, power=False, outdoor=2.0)
    assert [(item["capability"], item["value"]) for item in intents] == [
        ("target_temp", 21),
        ("power", True),
    ]


def test_delay_is_clamped_and_action_schema_rejects_bad_input():
    actions = [{"target": {"room": "主卧"}, "capability": "power", "value": True, "delay_ms": 10**9}]
    intents = plan_actions(actions, [_ac(True)], {}, {}, 7)
    assert intents[0]["delayMs"] == 60_000

    with pytest.raises(ValidationError):
        SceneCreateRequest(key="k", name="n", actions=[{"delay_ms": 60_001}])
    with pytest.raises(ValidationError):
        SceneCreateRequest(key="k", name="n", actions=[{"capability": "power", "value": True, "delay_ms": -1}])


def test_scene_condition_matches_any_room():
    rooms = {1: "客厅", 2: "主卧"}
    env = {1: {"temperature": 30, "humidity": 80}, 2: {"temperature": 24, "humidity": 45}}
    condition = {"all": [{"sensor": "humidity", "op": "gt", "value": 65}]}

    satisfied, note = _check_scene_condition(condition, rooms, env)
    assert satisfied is True
    assert "客厅" in note

    strict = {"all": [{"sensor": "humidity", "op": "gt", "value": 90}]}
    assert _check_scene_condition(strict, rooms, env)[0] is False

    assert _check_scene_condition({}, rooms, env)[0] is True
    assert _check_scene_condition(condition, rooms, {})[0] is False
