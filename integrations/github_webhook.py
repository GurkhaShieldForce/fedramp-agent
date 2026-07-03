"""GitHub webhook listener for rules repo updates."""

from __future__ import annotations

import hashlib
import hmac

from fastapi import APIRouter, Header, HTTPException, Request

from core.config import get_settings
from core.logger import get_logger

logger = get_logger(__name__)
router = APIRouter(prefix="/webhooks", tags=["Webhooks"])


def _verify_signature(payload: bytes, signature: str, secret: str) -> bool:
    if not secret:
        return True
    expected = "sha256=" + hmac.new(secret.encode(), payload, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, signature)


@router.post("/github")
async def github_webhook(
    request: Request,
    x_hub_signature_256: str = Header(default=""),
    x_github_event: str = Header(default=""),
) -> dict:
    settings = get_settings()
    body = await request.body()

    if settings.github_webhook_secret and not _verify_signature(
        body, x_hub_signature_256, settings.github_webhook_secret
    ):
        raise HTTPException(status_code=401, detail="Invalid signature")

    if x_github_event == "ping":
        return {"status": "pong"}

    if x_github_event != "push":
        return {"status": "ignored", "event": x_github_event}

    payload = await request.json()
    ref = payload.get("ref", "")
    if not ref.endswith(f"/{settings.github_rules_branch}"):
        return {"status": "ignored", "ref": ref}

    from integrations.tasks import sync_rules_task
    sync_rules_task.delay()
    logger.info("Enqueued rules sync from GitHub webhook")
    return {"status": "sync_enqueued"}
