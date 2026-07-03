"""Marketplace data sync and storage."""

from __future__ import annotations

import json
from typing import Any, Optional

import httpx
from sqlalchemy import update
from sqlalchemy.ext.asyncio import AsyncSession

from core.config import get_settings
from core.logger import get_logger
from data.models import MarketplaceAssessor, MarketplaceProduct, MarketplaceVersion

logger = get_logger(__name__)

MARKETPLACE_REPO = "FedRAMP/marketplace-fedramp-gov-data"
MARKETPLACE_FILES = [
    "fedramp-products.json",
    "fedramp-assessors.json",
    "fedramp-agencies.json",
    "fedramp-status-changelog.json",
]


class MarketplaceDataSyncEngine:
    """Sync marketplace data independently from rules."""

    def __init__(self, settings=None) -> None:
        self.settings = settings or get_settings()

    async def download_file(self, filename: str) -> dict[str, Any]:
        url = f"https://raw.githubusercontent.com/{MARKETPLACE_REPO}/main/{filename}"
        async with httpx.AsyncClient(timeout=60.0) as client:
            resp = await client.get(url)
            resp.raise_for_status()
            return resp.json()

    async def sync_marketplace(self, session: AsyncSession) -> MarketplaceVersion:
        products_data = await self.download_file("fedramp-products.json")
        assessors_data = await self.download_file("fedramp-assessors.json")

        version = MarketplaceVersion(commit_sha="latest", is_active=False)
        session.add(version)
        await session.flush()

        products = products_data if isinstance(products_data, list) else products_data.get("products", [])
        for p in products[:500]:
            if isinstance(p, dict):
                session.add(MarketplaceProduct(
                    version_id=version.id,
                    product_id=str(p.get("id", p.get("fedramp_id", ""))),
                    name=p.get("name", p.get("product_name", "Unknown")),
                    service_model=p.get("service_model", p.get("serviceModel")),
                    certification_class=p.get("impact_level", p.get("class")),
                    extra=p,
                ))

        assessors = assessors_data if isinstance(assessors_data, list) else assessors_data.get("assessors", [])
        for a in assessors[:200]:
            if isinstance(a, dict):
                session.add(MarketplaceAssessor(
                    version_id=version.id,
                    assessor_id=str(a.get("id", a.get("name", ""))),
                    name=a.get("name", "Unknown"),
                    specializations=a.get("specializations", a.get("categories", [])),
                    extra=a,
                ))

        version.products_count = len(products)
        version.assessors_count = len(assessors)
        await session.execute(update(MarketplaceVersion).values(is_active=False))
        version.is_active = True
        await session.commit()
        logger.info("Marketplace sync: %d products, %d assessors", version.products_count, version.assessors_count)
        return version
