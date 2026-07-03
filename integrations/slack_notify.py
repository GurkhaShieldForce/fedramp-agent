"""Slack notifications."""

from __future__ import annotations

import httpx

from core.config import get_settings
from core.logger import get_logger

logger = get_logger(__name__)


async def notify_slack(message: str) -> None:
    settings = get_settings()
    if not settings.slack_bot_token:
        logger.info("Slack notify: %s", message)
        return
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            await client.post(
                "https://slack.com/api/chat.postMessage",
                headers={"Authorization": f"Bearer {settings.slack_bot_token}"},
                json={"channel": settings.slack_advisor_channel, "text": message},
            )
    except Exception as e:
        logger.error("Slack notify failed: %s", e)
