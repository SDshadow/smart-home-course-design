from typing import Any


def _compare(left: Any, op: str, right: Any) -> bool:
    try:
        if op == "eq":
            return left == right
        if op == "ne":
            return left != right
        if op == "gt":
            return left > right
        if op == "gte":
            return left >= right
        if op == "lt":
            return left < right
        if op == "lte":
            return left <= right
    except TypeError:
        return False
    return False


def evaluate_condition(condition: dict[str, Any] | None, env: dict[str, Any]) -> bool:
    """Evaluate a small condition DSL against one room's environment sample.

    Supported: {"all": [...]} / {"any": [...]} / a single
    {"sensor": "humidity", "op": "gt", "value": 65}.
    """

    if not condition:
        return False
    if "all" in condition:
        return all(evaluate_condition(item, env) for item in condition["all"])
    if "any" in condition:
        return any(evaluate_condition(item, env) for item in condition["any"])

    sensor = condition.get("sensor")
    if not sensor or sensor not in env:
        return False
    return _compare(env[sensor], condition.get("op", "eq"), condition.get("value"))
