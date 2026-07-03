"""Celery async tasks."""

from __future__ import annotations

import asyncio

from celery import Celery
from celery.schedules import crontab

from core.config import get_settings

settings = get_settings()

celery_app = Celery(
    "fedramp_agent",
    broker=settings.celery_broker_url,
    backend=settings.celery_result_backend,
)

celery_app.conf.beat_schedule = {
    "sync-rules-every-6h": {
        "task": "integrations.tasks.sync_rules_task",
        "schedule": crontab(minute=0, hour=f"*/{settings.sync_interval_hours}"),
    },
    "sync-marketplace-every-12h": {
        "task": "integrations.tasks.sync_marketplace_task",
        "schedule": crontab(minute=30, hour="*/12"),
    },
}


def _run_async(coro):
    loop = asyncio.new_event_loop()
    try:
        return loop.run_until_complete(coro)
    finally:
        loop.close()


@celery_app.task(name="integrations.tasks.sync_rules_task")
def sync_rules_task() -> dict:
    async def _sync():
        from data.models import get_session_factory
        from data.ingest import FedrampRulesSyncEngine
        from data.sync import sync_with_validation

        engine = FedrampRulesSyncEngine()
        factory = get_session_factory()
        async with factory() as session:
            rules_json, commit_sha = await engine.download_from_github()
            return await sync_with_validation(session, rules_json, commit_sha)

    return _run_async(_sync())


@celery_app.task(name="integrations.tasks.sync_marketplace_task")
def sync_marketplace_task() -> dict:
    async def _sync():
        from data.marketplace import MarketplaceDataSyncEngine
        from data.models import get_session_factory

        factory = get_session_factory()
        async with factory() as session:
            v = await MarketplaceDataSyncEngine().sync_marketplace(session)
            return {"products": v.products_count, "assessors": v.assessors_count}

    return _run_async(_sync())
