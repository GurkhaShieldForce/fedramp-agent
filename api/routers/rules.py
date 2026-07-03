"""Rules lookup and search endpoints."""

from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession

from api.middleware.auth import get_optional_user
from api.middleware.rate_limit import check_daily_quota, check_feature
from core.exceptions import RuleNotFoundError
from core.licensing import Feature, UserContext
from data.audit import log_query
from data.models import get_db
from engine.rules_engine import RulesEngine
from engine.schemas import AdvisorResponse

router = APIRouter(prefix="/rules", tags=["Rules"])


@router.get("/{rule_id}", response_model=AdvisorResponse)
async def lookup_rule(
    rule_id: str,
    persona: str = Query("csp-engineer"),
    user: UserContext = Depends(get_optional_user),
    session: AsyncSession = Depends(get_db),
) -> AdvisorResponse:
    await check_feature(Feature.RULES_LOOKUP, user)
    await check_daily_quota(user)

    engine = RulesEngine()
    try:
        result = engine.lookup(rule_id, persona)
    except RuleNotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e)) from e

    result.audit_trail_url = await log_query(
        session,
        query_id=result.id,
        rules_version=result.rules_version,
        request_data={"rule_id": rule_id, "persona": persona},
        response_data=result.model_dump(mode="json"),
        org_id=user.org_id,
        user_id=user.user_id,
        user_email=user.email,
        persona=persona,
    )
    return result


@router.get("", response_model=list)
async def search_rules(
    q: str = Query("", description="Keyword search"),
    process: Optional[str] = None,
    force: Optional[str] = None,
    limit: int = Query(50, le=100),
    user: UserContext = Depends(get_optional_user),
) -> list:
    await check_feature(Feature.RULES_LOOKUP, user)
    return RulesEngine().search(keyword=q, process=process, force=force, limit=limit)


@router.get("/by-control/{nist_id}")
async def get_by_control(nist_id: str, user: UserContext = Depends(get_optional_user)) -> dict:
    await check_feature(Feature.RULES_LOOKUP, user)
    return RulesEngine().get_by_control(nist_id)
