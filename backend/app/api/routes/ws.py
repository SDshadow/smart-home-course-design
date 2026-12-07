from datetime import datetime
from typing import Any

from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from sqlalchemy import select

from app.api.serializers import serialize_device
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
                await websocket.receive_text()
        except WebSocketDisconnect:
            pass
        finally:
            await manager.disconnect(websocket)
