from datetime import date, datetime, timedelta
from types import SimpleNamespace

from app.core.config import settings
from app.data.models import Automation
from app.strategy.automation_engine import AutomationEngine, evaluate_condition
from app.strategy.sun import event_time, parse_offset, sun_times
from app.strategy.templates import render_template


def _automation(trigger: dict, automation_id: int = 1) -> Automation:
    return Automation(
        id=automation_id,
        key="sun_test",
        name="太阳测试",
        enabled=True,
        trigger=trigger,
        conditions=[],
        actions=[],
    )


def test_beijing_sun_times_are_plausible():
    times = sun_times(
        date(2026, 6, 21),
        settings.sun_latitude,
        settings.sun_longitude,
        tz_offset_hours=settings.sun_timezone_offset,
    )
    assert times.sunrise is not None and times.sunset is not None
    assert 4.5 <= times.sunrise.hour + times.sunrise.minute / 60 <= 6.0
    assert 19.0 <= times.sunset.hour + times.sunset.minute / 60 <= 20.5
    assert times.sunrise < times.sunset


def test_offset_parsing_and_event_shift():
    assert parse_offset("-00:30:00") == -timedelta(minutes=30)
    assert parse_offset("+1:15") == timedelta(hours=1, minutes=15)
    assert parse_offset(600) == timedelta(minutes=10)
    assert parse_offset("bad") == timedelta()

    day = date(2026, 6, 21)
    base = event_time(
        day,
        "sunrise",
        settings.sun_latitude,
        settings.sun_longitude,
        tz_offset_hours=settings.sun_timezone_offset,
    )
    shifted = event_time(
        day,
        "sunrise",
        settings.sun_latitude,
        settings.sun_longitude,
        offset="-00:30:00",
        tz_offset_hours=settings.sun_timezone_offset,
    )
    assert base is not None and shifted is not None
    assert shifted == base - timedelta(minutes=30)


def test_sun_trigger_fires_once_inside_window():
    engine = AutomationEngine()
    automation = _automation({"platform": "sun", "event": "sunrise"})
    moment = event_time(
        date(2026, 6, 21),
        "sunrise",
        settings.sun_latitude,
        settings.sun_longitude,
        tz_offset_hours=settings.sun_timezone_offset,
    )
    assert moment is not None

    assert not engine.evaluate_trigger(automation, {}, moment - timedelta(minutes=1))
    assert engine.evaluate_trigger(automation, {}, moment + timedelta(seconds=30))
    assert not engine.evaluate_trigger(automation, {}, moment + timedelta(seconds=45))
    assert not engine.evaluate_trigger(automation, {}, moment + timedelta(minutes=10))


def test_sun_trigger_supports_offset():
    engine = AutomationEngine()
    automation = _automation(
        {"platform": "sun", "event": "sunset", "offset": "-00:30:00"}, automation_id=2
    )
    base = event_time(
        date(2026, 6, 21),
        "sunset",
        settings.sun_latitude,
        settings.sun_longitude,
        tz_offset_hours=settings.sun_timezone_offset,
    )
    assert base is not None
    assert not engine.evaluate_trigger(automation, {}, base + timedelta(seconds=5))
    assert engine.evaluate_trigger(automation, {}, base - timedelta(minutes=30) + timedelta(seconds=5))


def test_render_template_preserves_types_and_nested_values():
    context = {
        "trigger": {
            "payload": {"temperature": 26, "message": "门口有人", "list": [1, 2]},
        }
    }
    assert render_template("{{ trigger.payload.temperature }}", context) == 26
    assert render_template("{{ trigger.payload.list }}", context) == [1, 2]
    assert render_template("收到 {{ trigger.payload.message }}", context) == "收到 门口有人"
    assert render_template("{{ trigger.payload.missing }}", context) == ""
    assert render_template(
        {"temperature": "{{ trigger.payload.temperature }}", "raw": "x"}, context
    ) == {"temperature": 26, "raw": "x"}
    assert render_template(["{{ trigger.payload.message }}"], context) == ["门口有人"]


def test_render_template_states_helpers_and_filters():
    states = {
        "sensor.temp": SimpleNamespace(state="26.5", attributes={"unit": "°C"}),
        "light.light_1": SimpleNamespace(state="on", attributes={}),
    }
    context = {"states": states, "who": "访客"}

    assert render_template("{{ states('sensor.temp') }}", context) == "26.5"
    assert render_template('{{ states("sensor.temp") }}', context) == "26.5"
    assert render_template("{{ state_attr('sensor.temp', 'unit') }}", context) == "°C"
    assert render_template("{{ is_state('light.light_1', 'on') }}", context) is True
    assert render_template("{{ is_state('light.light_1', 'off') }}", context) is False
    assert render_template("{{ states('sensor.temp') | float }}", context) == 26.5
    assert render_template("{{ states('sensor.temp') | float | round }}", context) == 26
    assert (
        render_template("{{ who }}: {{ states('sensor.temp') }}℃", context)
        == "访客: 26.5℃"
    )
    assert render_template("{{ states('sensor.missing') }}", context) == "unknown"


def test_template_condition_uses_entity_states():
    states = {
        "light.light_1": SimpleNamespace(state="on", attributes={}),
        "sensor.temp": SimpleNamespace(state="24.0", attributes={}),
    }
    now = datetime(2026, 6, 21, 12, 0, 0)
    assert evaluate_condition(
        {"condition": "template", "value": "{{ is_state('light.light_1', 'on') }}"},
        states,
        now,
    )
    assert not evaluate_condition(
        {"condition": "template", "value": "{{ is_state('light.light_1', 'off') }}"},
        states,
        now,
    )
    assert evaluate_condition(
        {"condition": "template", "value": "{{ states('sensor.temp') | float > 20 }}"},
        states,
        now,
    ) is False  # comparisons are out of scope for the minimal renderer
