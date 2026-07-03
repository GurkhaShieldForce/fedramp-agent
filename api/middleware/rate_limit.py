"""Tier-based rate limiting and feature gating."""

from __future__ import annotations

from datetime import date

from fastapi import HTTPException, status
from sqlalchemy import func, select

from core.config import get_settings
from core.licensing import Feature, LicenseManager, UserContext
from data.models import AuditQuery, get_session_factory


license_manager = LicenseManager()


def get_license_manager() -> LicenseManager:
    settings = get_settings()
    return LicenseManager(enforce=settings.enforce_licensing)


async def check_feature(feature: Feature, user: UserContext) -> None:
    mgr = get_license_manager()
    if not mgr.check_entitlement(feature, user):
        required = mgr.required_tier(feature)
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={
                "error": "feature_not_available",
                "your_tier": user.tier.value,
                "required_tier": required.value,
                "upgrade_url": get_settings().upgrade_url,
            },
        )


async def check_daily_quota(user: UserContext) -> None:
    mgr = get_license_manager()
    if not mgr.enforce or not user.org_id:
        return
    factory = get_session_factory()
    async with factory() as session:
        today = date.today()
        result = await session.execute(
            select(func.count()).select_from(AuditQuery).where(
                AuditQuery.org_id == user.org_id,
                func.date(AuditQuery.created_at) == today,
            )
        )
        count = result.scalar() or 0
    if not mgr.enforce_rate_limit(user, count):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail={"error": "rate_limit_exceeded", "your_tier": user.tier.value},
        )
