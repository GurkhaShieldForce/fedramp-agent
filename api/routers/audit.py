"""Audit trail endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from api.middleware.auth import get_optional_user
from core.licensing import UserContext
from data.audit import get_audit_record
from data.models import get_db

router = APIRouter(prefix="/audits", tags=["Audit"])


@router.get("/{query_id}")
async def get_audit(
    query_id: str,
    user: UserContext = Depends(get_optional_user),
    session: AsyncSession = Depends(get_db),
) -> dict:
    record = await get_audit_record(session, query_id)
    if not record:
        raise HTTPException(status_code=404, detail="Audit record not found")
    if user.org_id and record.get("org_id") and record["org_id"] != user.org_id:
        raise HTTPException(status_code=403, detail="Access denied")
    return record
