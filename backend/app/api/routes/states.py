"""Home Assistant compatible state endpoints.

``GET /api/states`` exposes the existing entity projection using the HA state
contract, without changing the richer ``/api/entities`` payload used by the
current React pages.
"""

from typing import Any

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_home, get_current_user
from app.core.ha_state import state_dict
from app.data.db import get_session
from app.data.models import Home, User
from app.data.repositories import EntityRepository

router = APIRouter(prefix="/states", tags=["states"])


@router.get("")
async def list_states(
    entity_id: list[str] | None = Query(default=None),
    _: User = Depends(get_current_user),
    home: Home = Depends(get_current_home),
    session: AsyncSession = Depends(get_session),
) -> list[dict[str, Any]]:
    entities = await EntityRepository(session).list_by_home(home.id)
    if entity_id:
        wanted = set(entity_id)
        entities = [entity for entity in entities if entity.entity_id in wanted]
    return [state_dict(entity) for entity in entities]
