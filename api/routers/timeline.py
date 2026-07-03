"""Timeline planning endpoints."""

from __future__ import annotations

from datetime import date
from typing import Optional

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from api.middleware.auth import get_optional_user
from api.middleware.rate_limit import check_feature
from core.licensing import Feature, UserContext
from data.audit import log_query
from data.models import get_db
from engine.schemas import AdvisorResponse
from engine.timeline_planner import TimelinePlanner

router = APIRouter(prefix="/timeline", tags=["Timeline"])


class TimelineRequest(BaseModel):
    cert_type: str = "20x"
    path: str = "Program"
    cert_class: str = Field("B", alias="class")
    start_date: Optional[date] = None
    team_engineers: int = 2
    team_ops: float = 0.5
    persona: str = "csp-engineer"

    model_config = {"populate_by_name": True}


@router.post("/plan", response_model=AdvisorResponse)
async def plan_timeline(
    body: TimelineRequest,
    user: UserContext = Depends(get_optional_user),
    session: AsyncSession = Depends(get_db),
) -> AdvisorResponse:
    await check_feature(Feature.TIMELINE_PLANNER, user)

    result = TimelinePlanner().plan(
        cert_type=body.cert_type,
        path=body.path,
        cert_class=body.cert_class,
        start_date=body.start_date,
        team_engineers=body.team_engineers,
        team_ops=body.team_ops,
        persona=body.persona,
    )
    result.audit_trail_url = await log_query(
        session,
        query_id=result.id,
        rules_version=result.rules_version,
        request_data=body.model_dump(mode="json"),
        response_data=result.model_dump(mode="json"),
        org_id=user.org_id,
        user_id=user.user_id,
        user_email=user.email,
        persona=body.persona,
    )
    return result
