"""Encrypted audit trail logging."""

from __future__ import annotations

import base64
import hashlib
import json
import os
from typing import Any, Optional

from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from sqlalchemy.ext.asyncio import AsyncSession

from core.config import get_settings
from data.models import AuditQuery


def _get_aesgcm() -> AESGCM:
    settings = get_settings()
    key_b64 = settings.audit_encryption_key
    if key_b64:
        key = base64.b64decode(key_b64)
    else:
        # Dev fallback — deterministic from app secret (not for production)
        key = hashlib.sha256(b"fedramp-advisor-dev-key").digest()
    if len(key) != 32:
        key = hashlib.sha256(key).digest()
    return AESGCM(key)


def encrypt_payload(data: dict[str, Any]) -> bytes:
    aes = _get_aesgcm()
    nonce = os.urandom(12)
    plaintext = json.dumps(data, default=str).encode("utf-8")
    ciphertext = aes.encrypt(nonce, plaintext, None)
    return nonce + ciphertext


def decrypt_payload(blob: bytes) -> dict[str, Any]:
    aes = _get_aesgcm()
    nonce, ciphertext = blob[:12], blob[12:]
    plaintext = aes.decrypt(nonce, ciphertext, None)
    return json.loads(plaintext.decode("utf-8"))


async def log_query(
    session: AsyncSession,
    *,
    query_id: str,
    rules_version: str,
    request_data: dict[str, Any],
    response_data: dict[str, Any],
    org_id: Optional[str] = None,
    user_id: Optional[str] = None,
    user_email: Optional[str] = None,
    persona: str = "csp-engineer",
    source: str = "api",
) -> str:
    settings = get_settings()
    audit = AuditQuery(
        id=query_id,
        org_id=org_id,
        user_id=user_id,
        user_email=user_email,
        persona=persona,
        source=source,
        rules_version=rules_version,
        request_encrypted=encrypt_payload(request_data),
        response_encrypted=encrypt_payload(response_data),
        retention_until=AuditQuery.default_retention(),
    )
    session.add(audit)
    await session.commit()
    return f"{settings.base_url}/api/v1/audits/{query_id}"


async def get_audit_record(session: AsyncSession, query_id: str) -> Optional[dict[str, Any]]:
    from sqlalchemy import select

    result = await session.execute(select(AuditQuery).where(AuditQuery.id == query_id))
    row = result.scalar_one_or_none()
    if not row:
        return None
    return {
        "id": row.id,
        "org_id": row.org_id,
        "user_email": row.user_email,
        "persona": row.persona,
        "source": row.source,
        "rules_version": row.rules_version,
        "created_at": row.created_at.isoformat(),
        "request": decrypt_payload(row.request_encrypted),
        "response": decrypt_payload(row.response_encrypted),
    }
