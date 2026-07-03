"""PagerDuty alerting for sync failures."""

from __future__ import annotations

from typing import Any, Optional

import httpx

from core.config import get_settings
from core.logger import get_logger

logger = get_logger(__name__)


async def notify_pagerduty(
    *,
    severity: str = "warning",
    message: str,
    failed_test_ids: Optional[list] = None,
    errors: Optional[list] = None,
) -> None:
    settings = get_settings()
    if not settings.pagerduty_routing_key:
        logger.warning("PagerDuty alert (no key): %s", message)
        return

    payload = {
        "routing_key": settings.pagerduty_routing_key,
        "event_action": "trigger",
        "payload": {
            "summary": message,
            "severity": severity,
            "source": "fedramp-advisor-agent",
            "custom_details": {
                "failed_test_ids": failed_test_ids or [],
                "errors": errors or [],
                "action": "Manual review required; auto-rollback completed",
                "retry_endpoint": "POST /api/v1/admin/retry-sync",
            },
        },
    }
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            await client.post("https://events.pagerduty.com/v2/enqueue", json=payload)
    except Exception as e:
        logger.error("PagerDuty notify failed: %s", e)
