"""Automation action templating and variables.

Supported expressions inside ``{{ ... }}``:

- trigger/webhook variables: ``{{ trigger.payload.temperature }}``
- variables defined by a ``variables`` action: ``{{ who }}``
- entity state helpers: ``{{ states('sensor.x') }}``,
  ``{{ state_attr('sensor.x', 'temperature') }}``,
  ``{{ is_state('light.room', 'on') }}``
- simple filters: ``| int``, ``| float``, ``| round``, ``| lower``, ``| upper``,
  ``| string``

A value that is exactly one placeholder keeps its JSON type (numbers, bools,
objects); mixed strings are interpolated. Full Jinja control flow is out of
scope.
"""

from __future__ import annotations

import re
from typing import Any

_PLACEHOLDER_RE = re.compile(r"\{\{\s*(.+?)\s*\}\}", re.DOTALL)
_PATH_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*(?:\.[A-Za-z0-9_]+)*$")
_STRING_RE = re.compile(r"^['\"](.*)['\"]$", re.DOTALL)
_FUNC_RE = re.compile(r"^([A-Za-z_][A-Za-z0-9_]*)\((.*)\)$", re.DOTALL)
_ARG_RE = re.compile(r"^\s*['\"]([^'\"]*)['\"]\s*$")


def resolve_path(context: Any, path: str) -> Any:
    current = context
    for part in path.split("."):
        if isinstance(current, dict):
            current = current.get(part)
        elif isinstance(current, (list, tuple)) and part.isdigit():
            index = int(part)
            current = current[index] if index < len(current) else None
        else:
            return None
    return current


def _state_view(context: dict[str, Any], entity_id: str) -> Any:
    states = context.get("states") or {}
    return states.get(entity_id)


def _entity_state(context: dict[str, Any], entity_id: str) -> str:
    entity = _state_view(context, entity_id)
    if entity is None:
        return "unknown"
    if isinstance(entity, dict):
        return str(entity.get("state", "unknown"))
    return str(getattr(entity, "state", "unknown"))


def _entity_attribute(context: dict[str, Any], entity_id: str, attribute: str) -> Any:
    entity = _state_view(context, entity_id)
    if entity is None:
        return None
    attributes = entity.get("attributes") if isinstance(entity, dict) else getattr(entity, "attributes", None)
    return (attributes or {}).get(attribute)


def _parse_arg(raw: str) -> str | None:
    match = _ARG_RE.match(raw)
    return match.group(1) if match else None


def _call_function(name: str, args: list[str], context: dict[str, Any]) -> Any:
    if name in {"states", "state"} and len(args) == 1:
        entity_id = _parse_arg(args[0])
        return _entity_state(context, entity_id) if entity_id else None
    if name == "state_attr" and len(args) == 2:
        entity_id = _parse_arg(args[0])
        attribute = _parse_arg(args[1])
        if entity_id and attribute:
            return _entity_attribute(context, entity_id, attribute)
        return None
    if name == "is_state" and len(args) == 2:
        entity_id = _parse_arg(args[0])
        expected = _parse_arg(args[1])
        if entity_id and expected is not None:
            return _entity_state(context, entity_id) == expected
        return None
    return None


def _split_args(raw: str) -> list[str]:
    args: list[str] = []
    current = ""
    quote: str | None = None
    for char in raw:
        if quote:
            current += char
            if char == quote:
                quote = None
            continue
        if char in {"'", '"'}:
            quote = char
            current += char
        elif char == ",":
            args.append(current.strip())
            current = ""
        else:
            current += char
    if current.strip():
        args.append(current.strip())
    return args


def _coerce_literal(text: str) -> Any:
    lowered = text.lower()
    if lowered == "true":
        return True
    if lowered == "false":
        return False
    if lowered in {"none", "null"}:
        return None
    if re.fullmatch(r"-?\d+", text):
        return int(text)
    if re.fullmatch(r"-?\d+\.\d+", text):
        return float(text)
    return None


def _apply_filter(value: Any, name: str) -> Any:
    try:
        if name == "int":
            return int(float(value))
        if name == "float":
            return float(value)
        if name == "round":
            return round(float(value))
        if name == "string":
            return str(value)
        if name == "lower":
            return str(value).lower()
        if name == "upper":
            return str(value).upper()
    except (TypeError, ValueError):
        return None
    return None


def _resolve_expression(expression: str, context: dict[str, Any]) -> Any:
    parts = [part.strip() for part in expression.split("|")]
    base = parts[0]
    filters = parts[1:]

    string_match = _STRING_RE.match(base)
    if string_match:
        value: Any = string_match.group(1)
    else:
        literal = _coerce_literal(base)
        if literal is not None or base.lower() in {"none", "null"}:
            value = literal
        else:
            function = _FUNC_RE.match(base)
            if function:
                value = _call_function(
                    function.group(1), _split_args(function.group(2)), context
                )
            elif _PATH_RE.match(base):
                value = resolve_path(context, base)
            else:
                value = None

    for name in filters:
        value = _apply_filter(value, name)
    return value


def _as_text(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, bool):
        return "True" if value else "False"
    return str(value)


def render_template(value: Any, context: dict[str, Any]) -> Any:
    """Recursively render placeholders in strings, lists and action data."""

    if isinstance(value, str):
        stripped = value.strip()
        exact = _PLACEHOLDER_RE.fullmatch(stripped)
        if exact:
            resolved = _resolve_expression(exact.group(1), context)
            return "" if resolved is None else resolved
        if "{{" not in value:
            return value

        def replace(match: re.Match[str]) -> str:
            return _as_text(_resolve_expression(match.group(1), context))

        return _PLACEHOLDER_RE.sub(replace, value)
    if isinstance(value, list):
        return [render_template(item, context) for item in value]
    if isinstance(value, dict):
        return {key: render_template(item, context) for key, item in value.items()}
    return value
