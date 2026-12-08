"""Home Assistant compatible service registry and service calls.

``GET /api/services`` exposes the supported domains/services/fields so clients
can build service call UIs. ``POST /api/services/{domain}/{service}`` resolves
``target`` (entity/device/area) and reuses the existing entity command chain.
"""

from typing import Any

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_home, get_current_user, require_permission
from app.api.schemas import ServiceCallRequest
from app.control.services import execute_service_call, service_registry
from app.data.db import get_session
from app.data.models import Home, User

router = APIRouter(prefix="/services", tags=["services"])


@router.get("")
async def list_services(_: User = Depends(get_current_user)) -> list[dict[str, Any]]:
    return service_registry()


@router.post("/{domain}/{service}")
async def call_service(
    domain: str,
    service: str,
    payload: ServiceCallRequest,
    user: User = Depends(require_permission("control")),
    home: Home = Depends(get_current_home),
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    return await execute_service_call(
        session,
        home,
        domain,
        service,
        target=payload.target,
        data=payload.data,
        actor=user.username,
        request_id=payload.requestId,
    )
