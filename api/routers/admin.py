"""Health check and admin endpoints."""

from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from api.middleware.auth import require_admin
from core.config import get_settings
from data.cache import check_redis_health
from data.indexer import get_indexes
from data.ingest import FedrampRulesSyncEngine
from data.models import RulesVersion, SyncRun, get_db
from data.indexer import IndexBuilder

router = APIRouter(tags=["Admin"])


@router.get("/health")
async def health_check(
    response: Response,
    session: AsyncSession = Depends(get_db),
) -> dict:
    settings = get_settings()
    indexes = get_indexes()
    warnings: list[str] = []

    result = await session.execute(
        select(RulesVersion).where(RulesVersion.is_active.is_(True)).limit(1)
    )
    active = result.scalar_one_or_none()

    rules_age_hours = 0.0
    rules_fresh = True
    rules_version = indexes.rules_version or "unknown"
    rules_source = "postgresql" if active else "none"

    if active and active.ingested_at:
        ingested = active.ingested_at
        if ingested.tzinfo is None:
            ingested = ingested.replace(tzinfo=timezone.utc)
        rules_age_hours = (datetime.now(timezone.utc) - ingested).total_seconds() / 3600
        rules_fresh = rules_age_hours <= settings.rules_fresh_max_hours
        rules_version = active.semver
        if not rules_fresh:
            warnings.append(f"Rules are {rules_age_hours:.1f}h old (max {settings.rules_fresh_max_hours}h)")
            response.headers["X-Rules-Stale"] = "true"

    redis_status = await check_redis_health()
    db_status = "healthy"

    # Marketplace freshness (Phase 3)
    marketplace_version = None
    marketplace_fresh = None

    status = "healthy" if db_status == "healthy" and rules_source != "none" else "degraded"
    if rules_source == "none":
        status = "unhealthy"

    return {
        "status": status,
        "rules_version": rules_version,
        "rules_age_hours": round(rules_age_hours, 2),
        "rules_fresh": rules_fresh,
        "rules_source": rules_source,
        "marketplace_version": marketplace_version,
        "marketplace_fresh": marketplace_fresh,
        "database": db_status,
        "redis": redis_status,
        "warnings": warnings,
    }


@router.post("/admin/retry-sync")
async def retry_sync(
    _: None = Depends(require_admin),
    session: AsyncSession = Depends(get_db),
) -> dict:
    engine = FedrampRulesSyncEngine()
    try:
        rules_json, commit_sha = await engine.download_from_github()
        from data.sync import sync_with_validation
        result = await sync_with_validation(session, rules_json, commit_sha)
        return {"status": "success", "commit_sha": commit_sha, "result": result}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e)) from e


@router.get("/admin/sync-history")
async def sync_history(
    _: None = Depends(require_admin),
    session: AsyncSession = Depends(get_db),
) -> list[dict]:
    result = await session.execute(
        select(SyncRun).order_by(SyncRun.created_at.desc()).limit(20)
    )
    runs = result.scalars().all()
    return [
        {
            "id": r.id,
            "commit_sha": r.commit_sha,
            "status": r.status,
            "delta_summary": r.delta_summary,
            "smoke_passed": r.smoke_passed,
            "smoke_failed_ids": r.smoke_failed_ids,
            "duration_ms": r.duration_ms,
            "created_at": r.created_at.isoformat() if r.created_at else None,
        }
        for r in runs
    ]
