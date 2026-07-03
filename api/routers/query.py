"""Natural language query endpoint."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from api.middleware.auth import get_optional_user
from api.middleware.rate_limit import check_daily_quota, check_feature
from core.licensing import Feature, UserContext
from data.audit import log_query
from data.models import get_db
from engine.llm_integration import LlmIntegration
from engine.schemas import AdvisorResponse

router = APIRouter(prefix="/query", tags=["Query"])


class QueryRequest(BaseModel):
    query: str = Field(..., min_length=1, max_length=4000)
    persona: str = "csp-engineer"


@router.post("", response_model=AdvisorResponse)
async def natural_language_query(
    body: QueryRequest,
    user: UserContext = Depends(get_optional_user),
    session: AsyncSession = Depends(get_db),
) -> AdvisorResponse:
    await check_feature(Feature.NATURAL_LANGUAGE, user)
    await check_daily_quota(user)

    llm = LlmIntegration()
    result = await llm.answer_query(
        body.query,
        persona=body.persona,
        session=session,
        org_id=user.org_id,
    )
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
