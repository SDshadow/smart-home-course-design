import asyncio
import json
from datetime import datetime, timezone
from typing import Any

from fastapi import WebSocket


class ConnectionManager:
    """Tracks WebSocket clients and broadcasts JSON messages.

    The server is the single source of truth; clients only project state.
    ``broadcast`` keeps the legacy device/env stream for every connection,
    while ``broadcast_event`` only targets connections that subscribed to the
    matching Home Assistant event type.
    """

    def __init__(self) -> None:
        self._connections: set[WebSocket] = set()
        self._subscriptions: dict[WebSocket, dict[str, int]] = {}
        self._lock = asyncio.Lock()

    async def connect(self, websocket: WebSocket) -> None:
        await websocket.accept()
        async with self._lock:
            self._connections.add(websocket)
            self._subscriptions.setdefault(websocket, {})

    async def disconnect(self, websocket: WebSocket) -> None:
        async with self._lock:
            self._connections.discard(websocket)
            self._subscriptions.pop(websocket, None)

    async def subscribe(
        self, websocket: WebSocket, event_type: str, subscription_id: int
    ) -> None:
        async with self._lock:
            self._subscriptions.setdefault(websocket, {})[event_type] = subscription_id

    async def unsubscribe(self, websocket: WebSocket, event_type: str) -> None:
        async with self._lock:
            self._subscriptions.get(websocket, {}).pop(event_type, None)

    def _event_message(
        self, subscription_id: int, event_type: str, data: dict[str, Any]
    ) -> str:
        return json.dumps(
            {
                "id": subscription_id,
                "type": "event",
                "event": {
                    "event_type": event_type,
                    "data": data,
                    "time_fired": datetime.now(timezone.utc).isoformat(),
                },
            },
            ensure_ascii=False,
            default=str,
        )

    async def broadcast(self, payload: dict[str, Any]) -> None:
        if not self._connections:
            return
        message = json.dumps(payload, ensure_ascii=False, default=str)
        async with self._lock:
            targets = list(self._connections)
        dead: list[WebSocket] = []
        for websocket in targets:
            try:
                await websocket.send_text(message)
            except Exception:  # noqa: BLE001 - a broken socket must not break the loop
                dead.append(websocket)
        if dead:
            async with self._lock:
                for websocket in dead:
                    self._connections.discard(websocket)
                    self._subscriptions.pop(websocket, None)

    async def broadcast_event(self, event_type: str, data: dict[str, Any]) -> None:
        """Send an HA ``event`` envelope to connections subscribed to a type."""

        async with self._lock:
            targets = [
                (websocket, subscriptions[event_type])
                for websocket, subscriptions in self._subscriptions.items()
                if event_type in subscriptions
            ]
        dead: list[WebSocket] = []
        for websocket, subscription_id in targets:
            try:
                await websocket.send_text(
                    self._event_message(subscription_id, event_type, data)
                )
            except Exception:  # noqa: BLE001
                dead.append(websocket)
        if dead:
            async with self._lock:
                for websocket in dead:
                    self._connections.discard(websocket)
                    self._subscriptions.pop(websocket, None)


manager = ConnectionManager()
