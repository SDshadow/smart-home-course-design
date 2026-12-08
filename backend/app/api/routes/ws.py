import json
from datetime import datetime

from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.serializers import serialize_device
from app.core.ha_state import state_dict
from app.core.security import decode_access_token
from app.core.ws import manager
from app.data.db import SessionLocal
from app.data.models import EnvSample, Room
from app.data.repositories import (
    DeviceRepository,
    EntityRepository,
    FurnitureTypeRepository,
    HomeRepository,
    RoomRepository,
    UserRepository,
)

router = APIRouter()


@router.websocket("/ws/state")
async def state_socket(websocket: WebSocket, token: str | None = None) -> None:
    if not token:
        await websocket.close(code=4401)
        return

    try:
        payload = decode_access_token(token)
        user_id = int(payload["sub"])
    except Exception:  # noqa: BLE001
        await websocket.close(code=4401)
        return

    async with SessionLocal() as session:
        user = await UserRepository(session).get(user_id)
        home = await HomeRepository(session).first()
        if user is None or home is None:
            await websocket.close(code=4401)
            return

        await manager.connect(websocket)
        try:
            types = await FurnitureTypeRepository(session).map_by_keys()
            rooms = {room.id: room for room in await RoomRepository(session).list_by_home(home.id)}
            devices = await DeviceRepository(session).list_by_home(home.id)
            entity_rows = await EntityRepository(session).list_by_home(home.id)
            entities_by_device: dict[int, list] = {}
            for entity in entity_rows:
                entities_by_device.setdefault(entity.device_id, []).append(entity)

            room_rows = list(await session.scalars(select(Room)))
            env_rows = list(
                await session.scalars(
                    select(EnvSample).order_by(EnvSample.ts.desc()).limit(max(8, len(room_rows) * 2))
                )
            )
            latest: dict[int, EnvSample] = {}
            for row in env_rows:
                if row.room_id is not None and row.room_id not in latest:
                    latest[row.room_id] = row

            await websocket.send_json(
                {
                    "type": "snapshot",
                    "devices": [
                        serialize_device(device, types, rooms, entities_by_device.get(device.id))
                        for device in devices
                    ],
                    "env": [
                        {
                            "roomId": row.room_id,
                            "roomName": rooms[row.room_id].name if row.room_id in rooms else None,
                            "temperature": row.temperature,
                            "humidity": row.humidity,
                            "illuminance": row.illuminance,
                            "occupancy": row.occupancy,
                            "outdoorTemp": row.outdoor_temp,
                            "ts": row.ts.isoformat(),
                        }
                        for row in latest.values()
                    ],
                    "serverTime": datetime.now().isoformat(),
                }
            )

            while True:
                raw = await websocket.receive_text()
                await _handle_message(websocket, session, home.id, raw)
        except WebSocketDisconnect:
            pass
        finally:
            await manager.disconnect(websocket)


async def _handle_message(
    websocket: WebSocket, session: AsyncSession, home_id: int, raw: str
) -> None:
    """Handle HA-style request messages while ignoring legacy raw pings."""

    try:
        message = json.loads(raw)
    except (TypeError, ValueError):
        return
    if not isinstance(message, dict):
        return

    message_id = message.get("id")
    message_type = message.get("type")

    if message_type == "get_states":
        entities = await EntityRepository(session).list_by_home(home_id)
        await websocket.send_json(
            {
                "id": message_id,
                "type": "result",
                "success": True,
                "result": [state_dict(entity) for entity in entities],
            }
        )
        return

    if message_type == "subscribe_events":
        event_type = message.get("event_type") or "state_changed"
        if event_type != "state_changed":
            await websocket.send_json(
                {
                    "id": message_id,
                    "type": "result",
                    "success": False,
                    "error": {
                        "code": "unknown_event_type",
                        "message": f"不支持的事件类型 {event_type}",
                    },
                }
            )
            return
        subscription_id = message_id if isinstance(message_id, int) else 1
        await manager.subscribe(websocket, event_type, subscription_id)
        await websocket.send_json(
            {"id": message_id, "type": "result", "success": True, "result": None}
        )
        return

    if message_type == "unsubscribe_events":
        event_type = message.get("event_type") or "state_changed"
        await manager.unsubscribe(websocket, event_type)
        await websocket.send_json(
            {"id": message_id, "type": "result", "success": True, "result": None}
        )
        return

    await websocket.send_json(
        {
            "id": message_id,
            "type": "result",
            "success": False,
            "error": {
                "code": "unknown_command",
                "message": f"不支持的消息类型 {message_type}",
            },
        }
    )
