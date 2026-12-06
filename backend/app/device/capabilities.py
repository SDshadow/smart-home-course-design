from typing import Any

from app.core.errors import ValidationError

Capability = dict[str, Any]
CapabilityMap = dict[str, Capability]


def build_default_state(capabilities: CapabilityMap | None) -> dict[str, Any]:
    state: dict[str, Any] = {}
    for key, schema in (capabilities or {}).items():
        if "default" in schema:
            state[key] = schema["default"]
        elif schema.get("type") == "bool":
            state[key] = False
    return state


def _coerce(schema: Capability, value: Any) -> Any:
    kind = schema.get("type", "string")
    if kind == "bool":
        if isinstance(value, bool):
            return value
        if isinstance(value, str) and value.lower() in {"true", "1", "on", "open"}:
            return True
        if isinstance(value, str) and value.lower() in {"false", "0", "off", "close"}:
            return False
        raise ValidationError(f"参数应为布尔值，收到 {value!r}")
    if kind == "int":
        try:
            number = int(value)
        except (TypeError, ValueError) as exc:
            raise ValidationError(f"参数应为整数，收到 {value!r}") from exc
    elif kind == "float":
        try:
            number = float(value)
        except (TypeError, ValueError) as exc:
            raise ValidationError(f"参数应为数值，收到 {value!r}") from exc
    elif kind == "enum":
        allowed = schema.get("values", [])
        if value not in allowed:
            raise ValidationError(f"参数必须是 {allowed} 之一，收到 {value!r}")
        return value
    else:
        return value

    low, high = schema.get("min"), schema.get("max")
    if low is not None and number < low:
        raise ValidationError(f"参数不能小于 {low}")
    if high is not None and number > high:
        raise ValidationError(f"参数不能大于 {high}")
    return number


def validate_command(capabilities: CapabilityMap | None, capability: str, value: Any) -> Any:
    """Validate a command against the device type capability metadata."""

    if not capabilities or capability not in capabilities:
        raise ValidationError(f"设备不支持能力 {capability!r}")

    schema = capabilities[capability]
    if not schema.get("writable", False):
        raise ValidationError(f"能力 {capability!r} 为只读，不能下发命令")
    return _coerce(schema, value)


def public_capabilities(capabilities: CapabilityMap | None) -> CapabilityMap:
    """Strip internal-only fields before sending to the client."""

    return {
        key: {k: v for k, v in schema.items() if not k.startswith("_")}
        for key, schema in (capabilities or {}).items()
    }
