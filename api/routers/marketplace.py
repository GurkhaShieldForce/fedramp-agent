"""Marketplace intelligence endpoints (Phase 3)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from api.middleware.auth import get_optional_user
from core.licensing import UserContext
from data.marketplace import MarketplaceDataSyncEngine
from data.models import MarketplaceAssessor, MarketplaceProduct, get_db
from engine.schemas import AdvisorResponse
from data.indexer import get_indexes

router = APIRouter(prefix="/marketplace", tags=["Marketplace"])


@router.post("/sync")
async def sync_marketplace(
    session: AsyncSession = Depends(get_db),
    user: UserContext = Depends(get_optional_user),
) -> dict:
    engine = MarketplaceDataSyncEngine()
    version = await engine.sync_marketplace(session)
    return {"status": "success", "products": version.products_count, "assessors": version.assessors_count}


@router.get("/assessors", response_model=AdvisorResponse)
async def assessor_finder(
    category: str = Query("", description="Service category filter"),
    session: AsyncSession = Depends(get_db),
    user: UserContext = Depends(get_optional_user),
) -> AdvisorResponse:
    indexes = get_indexes()
    q = select(MarketplaceAssessor).limit(50)
    result = await session.execute(q)
    assessors = result.scalars().all()
    if category:
        assessors = [
            a for a in assessors
            if category.lower() in str(a.specializations).lower()
        ]
    return AdvisorResponse(
        rules_version=indexes.rules_version,
        persona="advisor",
        confidence="HIGH" if assessors else "LOW",
        answer=f"Found {len(assessors)} assessors" + (f" for {category}" if category else ""),
        data={"assessors": [{"id": a.assessor_id, "name": a.name, "specializations": a.specializations} for a in assessors]},
    )


@router.get("/landscape", response_model=AdvisorResponse)
async def product_landscape(
    service_model: str = Query("SaaS"),
    session: AsyncSession = Depends(get_db),
    user: UserContext = Depends(get_optional_user),
) -> AdvisorResponse:
    indexes = get_indexes()
    result = await session.execute(
        select(MarketplaceProduct).where(
            MarketplaceProduct.service_model.ilike(f"%{service_model}%")
        ).limit(100)
    )
    products = result.scalars().all()
    by_class: dict[str, int] = {}
    for p in products:
        cls = p.certification_class or "unknown"
        by_class[cls] = by_class.get(cls, 0) + 1
    return AdvisorResponse(
        rules_version=indexes.rules_version,
        confidence="HIGH",
        answer=f"{len(products)} certified {service_model} products in marketplace.",
        data={"total": len(products), "by_class": by_class, "service_model": service_model},
    )
