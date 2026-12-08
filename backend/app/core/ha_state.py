"""Home Assistant compatible state payload helpers.

The HA state contract is intentionally small:

- ``entity_id`` / ``state`` / ``attributes``
- ``last_changed`` / ``last_reported``
- ``context`` ({id, parent_id, user_id})

These helpers only read attributes from an ``Entity``-like object, so they stay
usable from the API layer, the WebSocket broadcaster and the data projection.
"""

from datetime import datetime
from typing import Any
from uuid import uuid4


def _iso(value: datetime | None) -> str | None:
    return value.isoformat() if value else None


def state_dict(entity: Any, *, context_id: str | None = None) -> dict[str, Any]:
    """Serialize one entity into the HA ``State`` shape."""

    return {
        "entity_id": entity.entity_id,
        "state": entity.state,
        "attributes": dict(entity.attributes or {}),
        "last_changed": _iso(entity.last_changed),
        "last_reported": _iso(entity.last_reported),
        "context": {
            "id": context_id or uuid4().hex,
            "parent_id": None,
            "user_id": None,
        },
    }


def state_changed_payload(
    entity: Any,
    old_state: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Build the ``state_changed`` event data block returned over WebSocket."""

    return {
        "entity_id": entity.entity_id,
        "old_state": old_state,
        "new_state": state_dict(entity),
    }
