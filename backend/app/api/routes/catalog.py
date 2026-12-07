from typing import Any

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_home, require_permission
from app.api.serializers import serialize_type
from app.core.errors import ConflictError
from app.data.db import get_session
from app.data.models import FurnitureType, Home, User
from app.data.repositories import FurnitureTypeRepository, RoomRepository

router = APIRouter(tags=["catalog"])


class FurnitureTypeCreate(BaseModel):
    key: str = Field(min_length=1, max_length=64)
    name: str = Field(min_length=1, max_length=64)
    category: str = "devices"
    subType: str | None = None
    icon: str = "BOX"
    width: float = 100
    height: float = 100
    depth: float = 80
    color: str = "#94A3B8"
    capabilities: dict[str, Any] = Field(default_factory=dict)
    model: dict[str, Any] = Field(default_factory=dict)


@router.get("/rooms")
async def list_rooms(
    home: Home = Depends(get_current_home),
    session: AsyncSession = Depends(get_session),
) -> list[dict[str, Any]]:
    rooms = await RoomRepository(session).list_by_home(home.id)
    return [
        {"id": room.id, "name": room.name, "icon": room.icon, "sortOrder": room.sort_order}
        for room in rooms
    ]


@router.get("/furniture-types")
async def list_furniture_types(session: AsyncSession = Depends(get_session)) -> list[dict[str, Any]]:
    types = await FurnitureTypeRepository(session).list_all()
    return [serialize_type(item) for item in types]


@router.post("/furniture-types")
async def create_furniture_type(
    payload: FurnitureTypeCreate,
    user: User = Depends(require_permission("edit")),
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    existing = await FurnitureTypeRepository(session).get_by_key(payload.key)
    if existing is not None:
        raise ConflictError(f"类型 {payload.key} 已存在")

    item = FurnitureType(
        key=payload.key,
        name=payload.name,
        category=payload.category,
        sub_type=payload.subType or payload.key,
        icon=payload.icon,
        width=payload.width,
        height=payload.height,
        depth=payload.depth,
        color=payload.color,
        price=0,
        capabilities=payload.capabilities or None,
        model=payload.model or None,
    )
    session.add(item)
    await session.commit()
    await session.refresh(item)
    return serialize_type(item)
