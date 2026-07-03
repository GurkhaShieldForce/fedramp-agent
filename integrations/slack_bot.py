"""Read-only Slack bot integration (Phase 1)."""

from __future__ import annotations

import hashlib
import hmac
import time
from typing import Any

from fastapi import APIRouter, Form, HTTPException, Request

from core.config import get_settings
from core.logger import get_logger
from engine.rules_engine import RulesEngine
from engine.scope_engine import ScopeEngine

logger = get_logger(__name__)
router = APIRouter(prefix="/integrations/slack", tags=["Slack"])


def _verify_slack_signature(body: bytes, timestamp: str, signature: str, secret: str) -> bool:
    if not secret:
        return True
    if abs(time.time() - int(timestamp)) > 300:
        return False
    base = f"v0:{timestamp}:{body.decode()}"
    expected = "v0=" + hmac.new(secret.encode(), base.encode(), hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, signature)


@router.post("/commands")
async def slack_commands(
    request: Request,
    command: str = Form(""),
    text: str = Form(""),
    user_id: str = Form(""),
) -> dict[str, Any]:
    settings = get_settings()
    body = await request.body()
    ts = request.headers.get("X-Slack-Request-Timestamp", "0")
    sig = request.headers.get("X-Slack-Signature", "")
    if not _verify_slack_signature(body, ts, sig, settings.slack_signing_secret):
        raise HTTPException(status_code=401, detail="Invalid Slack signature")

    cmd = command.strip().lower()
    args = text.strip()

    if cmd in ("/fedramp-rule", "/fedramp"):
        if not args:
            return {"response_type": "ephemeral", "text": "Usage: /fedramp-rule VDR-CSO-DET"}
        try:
            result = RulesEngine().lookup(args)
            return {
                "response_type": "ephemeral",
                "text": f"*{result.evidence.rules[0].id}*: {result.answer[:500]}\nConfidence: {result.confidence}",
            }
        except Exception as e:
            return {"response_type": "ephemeral", "text": f"Rule not found: {e}"}

    if cmd == "/fedramp-scope":
        return {
            "response_type": "ephemeral",
            "text": "Use the scope API at POST /api/v1/scope/decide with structured answers, or visit VulnRisk /advisor/scope.",
        }

    if cmd == "/fedramp-help":
        return {
            "response_type": "ephemeral",
            "text": "Commands:\n• `/fedramp-rule <ID>` — Rule lookup\n• `/fedramp-scope` — Scope guidance\n• `/fedramp-help` — This message",
        }

    return {"response_type": "ephemeral", "text": "Unknown command. Try /fedramp-help"}
