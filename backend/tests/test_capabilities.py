import pytest

from app.core.errors import ValidationError
from app.device.capabilities import build_default_state, validate_command

CAPS = {
    "power": {"type": "bool", "writable": True, "default": False},
    "target_temp": {"type": "int", "writable": True, "min": 16, "max": 30, "default": 26},
    "mode": {"type": "enum", "writable": True, "values": ["cool", "heat"], "default": "cool"},
    "current_temp": {"type": "float", "writable": False},
}


def test_default_state_from_capabilities():
    assert build_default_state(CAPS) == {"power": False, "target_temp": 26, "mode": "cool"}


def test_bool_coercion():
    assert validate_command(CAPS, "power", "on") is True
    assert validate_command(CAPS, "power", "off") is False
    assert validate_command(CAPS, "power", "true") is True


def test_int_range_validation():
    assert validate_command(CAPS, "target_temp", "26") == 26
    with pytest.raises(ValidationError):
        validate_command(CAPS, "target_temp", 15)
    with pytest.raises(ValidationError):
        validate_command(CAPS, "target_temp", 31)


def test_enum_validation():
    assert validate_command(CAPS, "mode", "heat") == "heat"
    with pytest.raises(ValidationError):
        validate_command(CAPS, "mode", "turbo")


def test_readonly_and_unknown_capability():
    with pytest.raises(ValidationError):
        validate_command(CAPS, "current_temp", 25)
    with pytest.raises(ValidationError):
        validate_command(CAPS, "nonexistent", 1)
