from datetime import timedelta, timezone
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.api.schemas import ApiTokenCreateRequest, LoginRequest, TokenResponse, UserOut
from app.api.serializers import iso
from app.core.login_guard import login_guard
from app.core.permissions import permissions_for
from app.core.security import (
    create_access_token,
    generate_api_token,
    hash_api_token,
    verify_password,
)
from app.data.db import get_session
from app.data.models import ApiToken, User, utcnow
from app.data.repositories import ApiTokenRepository, AuditRepository, UserRepository

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/login", response_model=TokenResponse)
async def login(
    payload: LoginRequest,
    request: Request,
    session: AsyncSession = Depends(get_session),
) -> TokenResponse:
    username = payload.username.strip()
    client_ip = request.client.host if request.client else "unknown"
    decision = login_guard.check(username, client_ip)
    if decision.locked:
        await AuditRepository(session).add(
            username[:64] or "anonymous",
            "auth.login.blocked",
            f"ip:{client_ip}",
            {"reason": decision.reason, "retryAfterS": decision.retry_after},
        )
        await session.commit()
        _raise_login_throttled(decision)

    user = await UserRepository(session).get_by_username(username)
    if user is None or not verify_password(payload.password, user.password_hash):
        decision = login_guard.record_failure(username, client_ip)
        action = (
            "auth.login.locked" if decision.reason == "account_locked" else "auth.login.failed"
        )
        await AuditRepository(session).add(
            username[:64] or "anonymous",
            action,
            f"ip:{client_ip}",
            {"reason": decision.reason, "retryAfterS": decision.retry_after},
        )
        await session.commit()
        if decision.locked:
            _raise_login_throttled(decision)
        raise HTTPException(status_code=401, detail="用户名或密码错误")

    login_guard.record_success(username, client_ip)
    token = create_access_token(str(user.id), {"role": user.role, "username": user.username})
    await AuditRepository(session).add(
        user.username, "auth.login", f"user:{user.id}", {"ip": client_ip}
    )
    await session.commit()
    return TokenResponse(
        access_token=token,
        user=UserOut(
            id=user.id,
            username=user.username,
            display_name=user.display_name,
            role=user.role,
            permissions=permissions_for(user.role),
        ),
    )


def _raise_login_throttled(decision) -> None:
    if decision.reason == "ip_rate_limited":
        detail = f"登录请求过于频繁，请 {decision.retry_after} 秒后重试"
    else:
        detail = f"登录失败次数过多，账号已临时锁定，请 {decision.retry_after} 秒后重试"
    raise HTTPException(
        status_code=429,
        detail=detail,
        headers={"Retry-After": str(decision.retry_after)},
    )


@router.get("/me", response_model=UserOut)
async def me(user: User = Depends(get_current_user)) -> UserOut:
    return UserOut(
        id=user.id,
        username=user.username,
        display_name=user.display_name,
        role=user.role,
        permissions=permissions_for(user.role),
    )


def serialize_api_token(token: ApiToken) -> dict[str, Any]:
    if token.revoked_at is not None:
        status = "revoked"
    elif token.expires_at is not None and _as_utc(token.expires_at) <= utcnow():
        status = "expired"
    else:
        status = "active"
    return {
        "id": token.id,
        "name": token.name,
        "prefix": token.prefix,
        "status": status,
        "createdAt": iso(token.created_at),
        "lastUsedAt": iso(token.last_used_at),
        "expiresAt": iso(token.expires_at),
        "revokedAt": iso(token.revoked_at),
    }


def _as_utc(value):
    return value if value.tzinfo is not None else value.replace(tzinfo=timezone.utc)


@router.get("/tokens")
async def list_api_tokens(
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    rows = await ApiTokenRepository(session).list_by_user(user.id)
    return {"items": [serialize_api_token(row) for row in rows]}


@router.post("/tokens")
async def create_api_token(
    payload: ApiTokenCreateRequest,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    plain = generate_api_token()
    expires_at = (
        utcnow() + timedelta(days=payload.expiresInDays)
        if payload.expiresInDays
        else None
    )
    token = ApiToken(
        user_id=user.id,
        name=(payload.name.strip() or "API Token")[:64],
        token_hash=hash_api_token(plain),
        prefix=plain[:12],
        expires_at=expires_at,
    )
    await ApiTokenRepository(session).add(token)
    await AuditRepository(session).add(
        user.username,
        "auth.token.create",
        f"token:{token.id}",
        {"name": token.name, "prefix": token.prefix, "expiresAt": iso(expires_at)},
    )
    await session.commit()
    await session.refresh(token)
    return {**serialize_api_token(token), "token": plain}


@router.delete("/tokens/{token_id}")
async def revoke_api_token(
    token_id: int,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    token = await ApiTokenRepository(session).get_for_user(token_id, user.id)
    if token is None:
        raise HTTPException(status_code=404, detail="API Token 不存在")
    if token.revoked_at is None:
        token.revoked_at = utcnow()
        await AuditRepository(session).add(
            user.username,
            "auth.token.revoke",
            f"token:{token.id}",
            {"prefix": token.prefix},
        )
        await session.commit()
        await session.refresh(token)
    return serialize_api_token(token)
