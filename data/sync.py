"""Transactional sync with smoke test gate."""

from __future__ import annotations

import time
from typing import Any

from sqlalchemy import update
from sqlalchemy.ext.asyncio import AsyncSession

from core.exceptions import SmokeTestFailureError
from core.logger import get_logger
from data.cache import flush_query_cache
from data.indexer import IndexBuilder
from data.ingest import FedrampRulesSyncEngine
from data.models import RulesVersion
from integrations.pagerduty import notify_pagerduty
from integrations.slack_notify import notify_slack
from scripts.test_queries import SmokeTestRunner

logger = get_logger(__name__)


async def sync_with_validation(
    session: AsyncSession,
    rules_json: dict,
    commit_sha: str,
) -> dict[str, Any]:
    """All-in or all-out sync with smoke test gate."""
    engine = FedrampRulesSyncEngine()
    prior = await engine.get_active_version(session)
    prior_id = prior.id if prior else None
    start = time.perf_counter()

    try:
        result = await engine.ingest_rules(session, rules_json, commit_sha, activate=False)
        await session.flush()

        builder = IndexBuilder(session)
        await builder.rebuild_from_version_id(result.version_id)

        smoke = SmokeTestRunner()
        smoke_result = await smoke.run()
        duration_ms = int((time.perf_counter() - start) * 1000)

        if smoke_result.passed < smoke_result.total:
            await engine.record_sync_run(
                session,
                commit_sha=commit_sha,
                status="failed",
                delta=result.delta,
                smoke_passed=smoke_result.passed,
                smoke_failed_ids=smoke_result.failed,
                smoke_errors=smoke_result.errors,
                duration_ms=duration_ms,
            )
            if prior_id:
                await engine.rollback_to_version(session, prior_id)
                await builder.rebuild_from_version_id(prior_id)
            await engine.delete_version_data(session, result.version_id)

            severity = "critical" if smoke_result.passed < 40 else "warning"
            await notify_pagerduty(
                severity=severity,
                message=f"Smoke tests failed: {smoke_result.passed}/{smoke_result.total}",
                failed_test_ids=smoke_result.failed,
                errors=smoke_result.errors,
            )
            raise SmokeTestFailureError(smoke_result)

        s3_key = await engine.archive_to_s3(rules_json, commit_sha)
        await session.execute(update(RulesVersion).values(is_active=False))
        ver = await session.get(RulesVersion, result.version_id)
        if ver:
            ver.is_active = True
            ver.s3_snapshot_key = s3_key or ver.s3_snapshot_key
        await session.commit()

        await flush_query_cache()
        await engine.record_sync_run(
            session,
            commit_sha=commit_sha,
            status="success",
            delta=result.delta,
            smoke_passed=smoke_result.passed,
            duration_ms=duration_ms,
        )
        await notify_slack(f"FedRAMP rules updated to {result.semver} ({commit_sha})")

        return {
            "version_id": result.version_id,
            "semver": result.semver,
            "rules_count": result.rules_count,
            "smoke_passed": smoke_result.passed,
            "duration_ms": duration_ms,
        }

    except SmokeTestFailureError:
        raise
    except Exception as e:
        logger.exception("Sync failed: %s", e)
        await engine.record_sync_run(
            session, commit_sha=commit_sha, status="error", duration_ms=0
        )
        if prior_id:
            await engine.rollback_to_version(session, prior_id)
            await IndexBuilder(session).rebuild_from_version_id(prior_id)
        raise
