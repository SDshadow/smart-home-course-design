from datetime import datetime, timezone

from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.permissions import role_has_permission
from app.core.security import decode_access_token, hash_api_token
from app.data.db import get_session
from app.data.models import Home, User, utcnow
from app.data.repositories import ApiTokenRepository, HomeRepository, UserRepository

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/auth/login", auto_error=False)


async def get_current_user(
    token: str | None = Depends(oauth2_scheme),
    session: AsyncSession = Depends(get_session),
) -> User:
    if not token:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="未登录")
    try:
        payload = decode_access_token(token)
        user_id = int(payload["sub"])
        user = await UserRepository(session).get(user_id)
    except Exception:  # noqa: BLE001 - fall through to long-lived API token auth
        user = await _user_from_api_token(session, token)

    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="登录令牌无效或已撤销",
        )
    return user


async def _user_from_api_token(session: AsyncSession, token: str) -> User | None:
    record = await ApiTokenRepository(session).get_by_hash(hash_api_token(token))
    if record is None or record.revoked_at is not None:
        return None
    if record.expires_at is not None:
        expires_at = record.expires_at
        if expires_at.tzinfo is None:
            expires_at = expires_at.replace(tzinfo=timezone.utc)
        if expires_at <= datetime.now(timezone.utc):
            return None
    record.last_used_at = utcnow()
    await session.commit()
    return await UserRepository(session).get(record.user_id)


async def get_current_home(session: AsyncSession = Depends(get_session)) -> Home:
    home = await HomeRepository(session).first()
    if home is None:
        raise HTTPException(status_code=500, detail="尚未初始化家庭数据")
    return home


def require_permission(permission: str):
    """Dependency factory enforcing the admin/member/guest permission matrix."""

    async def dependency(user: User = Depends(get_current_user)) -> User:
        if not role_has_permission(user.role, permission):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"当前角色无权执行此操作（需要 {permission} 权限）",
            )
        return user

    return dependency
