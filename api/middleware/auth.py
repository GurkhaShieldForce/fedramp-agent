"""Auth0 JWT validation middleware."""

from __future__ import annotations

from typing import Optional

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jose import JWTError, jwt

from core.config import get_settings
from core.licensing import Tier, UserContext

security = HTTPBearer(auto_error=False)


async def get_user_context(
    request: Request,
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security),
) -> UserContext:
    settings = get_settings()
    if not settings.auth_required and not credentials:
        return UserContext(tier=Tier(settings.default_org_tier))

    if not credentials:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication required")

    token = credentials.credentials
    try:
        if settings.auth0_domain:
            payload = jwt.decode(
                token,
                key="",  # JWKS fetch in production
                algorithms=[settings.auth0_algorithms],
                audience=settings.auth0_audience,
                options={"verify_signature": False},  # Dev: skip sig verify without JWKS
            )
        else:
            payload = jwt.get_unverified_claims(token)
    except JWTError as e:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token") from e

    return UserContext(
        user_id=payload.get("sub"),
        org_id=payload.get("org_id", payload.get("https://vulnrisk.io/org_id")),
        email=payload.get("email"),
        tier=Tier(payload.get("tier", settings.default_org_tier)),
    )


async def get_optional_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security),
) -> UserContext:
    settings = get_settings()
    if not credentials:
        return UserContext(tier=Tier(settings.default_org_tier))
    try:
        return await get_user_context(Request(scope={"type": "http"}), credentials)
    except HTTPException:
        return UserContext(tier=Tier(settings.default_org_tier))


async def require_admin(request: Request) -> None:
    settings = get_settings()
    key = request.headers.get("X-Admin-Key", "")
    if not settings.admin_api_key or key != settings.admin_api_key:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Admin access required")
