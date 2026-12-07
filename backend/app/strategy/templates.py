"""Minimal trigger-variable templating for automation actions.

Supports dotted placeholders such as ``{{ trigger.payload.temperature }}``.
A value that is exactly one placeholder keeps its JSON type (numbers, bools,
objects); mixed strings are interpolated. Full HA templates such as
``{{ states('sensor.x') }}`` are tracked separately in H2.9.
"""

from __future__ import annotations

import re
from typing import Any

_PLACEHOLDER_RE = re.compile(r"\{\{\s*([A-Za-z0-9_.]+)\s*\}\}")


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


def render_template(value: Any, context: dict[str, Any]) -> Any:
    """Recursively render placeholders in strings, lists and action data."""

    if isinstance(value, str):
        matches = _PLACEHOLDER_RE.findall(value)
        stripped = value.strip()
        exact = _PLACEHOLDER_RE.fullmatch(stripped)
        if exact and len(matches) == 1:
            resolved = resolve_path(context, exact.group(1))
            return resolved if resolved is not None else ""
        if not matches:
            return value

        def replace(match: re.Match[str]) -> str:
            resolved = resolve_path(context, match.group(1))
            return "" if resolved is None else str(resolved)

        return _PLACEHOLDER_RE.sub(replace, value)
    if isinstance(value, list):
        return [render_template(item, context) for item in value]
    if isinstance(value, dict):
        return {key: render_template(item, context) for key, item in value.items()}
    return value
