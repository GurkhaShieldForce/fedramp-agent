"""Scope decision tree endpoints."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from api.middleware.auth import get_optional_user
from api.middleware.rate_limit import check_daily_quota, check_feature
from core.licensing import Feature, UserContext
from data.audit import log_query
from data.models import get_db
from engine.scope_engine import ScopeEngine
from engine.schemas import AdvisorResponse

router = APIRouter(prefix="/scope", tags=["Scope"])


class ScopeRequest(BaseModel):
    answers: dict[str, str] = Field(default_factory=dict)
    persona: str = "csp-engineer"


@router.get("/questions")
async def get_questions(user: UserContext = Depends(get_optional_user)) -> list[dict[str, Any]]:
    await check_feature(Feature.SCOPE_DECISION, user)
    return ScopeEngine().get_questions()


@router.post("/decide", response_model=AdvisorResponse)
async def decide_scope(
    body: ScopeRequest,
    user: UserContext = Depends(get_optional_user),
    session: AsyncSession = Depends(get_db),
) -> AdvisorResponse:
    await check_feature(Feature.SCOPE_DECISION, user)
    await check_daily_quota(user)

    result = ScopeEngine().decide(body.answers, body.persona)
    result.audit_trail_url = await log_query(
        session,
        query_id=result.id,
        rules_version=result.rules_version,
        request_data=body.model_dump(),
        response_data=result.model_dump(mode="json"),
        org_id=user.org_id,
        user_id=user.user_id,
        user_email=user.email,
        persona=body.persona,
    )
    return result
