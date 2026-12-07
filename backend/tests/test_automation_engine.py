from datetime import datetime
from types import SimpleNamespace

from app.data.models import Automation
from app.strategy.automation_engine import AutomationEngine, evaluate_condition


def _entity(entity_id: str, state: str):
    return SimpleNamespace(entity_id=entity_id, state=state)


def _automation(trigger, conditions=None, actions=None, automation_id=1):
    return Automation(
        id=automation_id,
        key="test",
        name="测试自动化",
        enabled=True,
        trigger=trigger,
        conditions=conditions or [],
        actions=actions or [],
    )


def test_state_condition_and_boolean_conditions():
    states = {
        "binary_sensor.presence": _entity("binary_sensor.presence", "on"),
        "sensor.temperature": _entity("sensor.temperature", "31.5"),
    }
    now = datetime(2026, 12, 7, 20, 0, 0)
    assert evaluate_condition(
        {"condition": "state", "entity_id": "binary_sensor.presence", "state": "on"},
        states,
        now,
    )
    assert evaluate_condition(
        {"condition": "numeric_state", "entity_id": "sensor.temperature", "above": 30},
        states,
        now,
    )
    assert evaluate_condition(
        {
            "condition": "and",
            "conditions": [
                {"condition": "state", "entity_id": "binary_sensor.presence", "state": "on"},
                {"condition": "numeric_state", "entity_id": "sensor.temperature", "above": 30},
            ],
        },
        states,
        now,
    )
    assert not evaluate_condition(
        {"condition": "numeric_state", "entity_id": "sensor.temperature", "below": 30},
        states,
        now,
    )


def test_state_trigger_transition():
    engine = AutomationEngine()
    automation = _automation({"platform": "state", "entity_id": "light.room", "to": "on"})
    now = datetime(2026, 12, 7, 20, 0, 0)
    engine.remember({"light.room": _entity("light.room", "off")})
    assert not engine.evaluate_trigger(automation, {"light.room": _entity("light.room", "off")}, now)
    assert engine.evaluate_trigger(automation, {"light.room": _entity("light.room", "on")}, now)


def test_numeric_trigger_for_duration():
    engine = AutomationEngine()
    automation = _automation(
        {
            "platform": "numeric_state",
            "entity_id": "sensor.temp",
            "above": 30,
            "for": 10,
        }
    )
    start = datetime(2026, 12, 7, 20, 0, 0)
    states = {"sensor.temp": _entity("sensor.temp", "31")}
    assert not engine.evaluate_trigger(automation, states, start)
    assert not engine.evaluate_trigger(automation, states, datetime(2026, 12, 7, 20, 0, 5))
    assert engine.evaluate_trigger(automation, states, datetime(2026, 12, 7, 20, 0, 11))
    assert not engine.evaluate_trigger(automation, states, datetime(2026, 12, 7, 20, 0, 20))


def test_time_trigger_once_per_minute():
    engine = AutomationEngine()
    automation = _automation({"platform": "time", "at": "19:00:00"})
    assert engine.evaluate_trigger(automation, {}, datetime(2026, 12, 7, 19, 0, 5))
    assert not engine.evaluate_trigger(automation, {}, datetime(2026, 12, 7, 19, 0, 40))
    assert not engine.evaluate_trigger(automation, {}, datetime(2026, 12, 7, 20, 0, 5))


def test_mqtt_trigger_matches_topic_and_payload():
    engine = AutomationEngine()
    automation = _automation(
        {
            "platform": "mqtt",
            "topic": "smarthome/trigger/arrive",
            "payload": "home",
        }
    )
    now = datetime(2026, 12, 7, 20, 0, 0)
    assert not engine.evaluate_trigger(automation, {}, now, [])
    assert not engine.evaluate_trigger(
        automation,
        {},
        now,
        [{"topic": "smarthome/trigger/arrive", "payload": "away"}],
    )
    assert engine.evaluate_trigger(
        automation,
        {},
        now,
        [{"topic": "smarthome/trigger/arrive", "payload": "home"}],
    )
