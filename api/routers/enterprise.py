"""Enterprise feature endpoints (Phase 2+)."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from api.middleware.auth import get_optional_user
from api.middleware.rate_limit import check_feature
from core.licensing import Feature, UserContext
from data.models import get_db
from engine.enterprise.advisor_dashboard import AdvisorDashboard
from engine.enterprise.assessment_planner import AssessmentPlanner
from engine.enterprise.benchmarking import BenchmarkingEngine
from engine.schemas import AdvisorResponse

router = APIRouter(prefix="/enterprise", tags=["Enterprise"])


class AssessmentPlanRequest(BaseModel):
    org_name: str
    cert_type: str = "20x"
    path: str = "Program"
    cert_class: str = Field("B", alias="class")
    controls: list[str] = Field(default_factory=list)
    team_engineers: int = 2
    persona: str = "advisor"

    model_config = {"populate_by_name": True}


class BenchmarkRequest(BaseModel):
    service_model: str = "SaaS"
    cert_class: str = Field("B", alias="class")
    employee_range: str = "50-200"
    persona: str = "advisor"

    model_config = {"populate_by_name": True}


class ClientDashboardRequest(BaseModel):
    clients: list[dict] = Field(default_factory=list)
    persona: str = "advisor"


@router.post("/assessment/plan", response_model=AdvisorResponse)
async def assessment_plan(
    body: AssessmentPlanRequest,
    user: UserContext = Depends(get_optional_user),
) -> AdvisorResponse:
    await check_feature(Feature.ASSESSMENT_PLANNER, user)
    return AssessmentPlanner().plan(
        org_name=body.org_name,
        cert_type=body.cert_type,
        path=body.path,
        cert_class=body.cert_class,
        control_ids=body.controls or None,
        team_engineers=body.team_engineers,
        persona=body.persona,
    )


@router.post("/benchmark", response_model=AdvisorResponse)
async def benchmark(
    body: BenchmarkRequest,
    user: UserContext = Depends(get_optional_user),
    session: AsyncSession = Depends(get_db),
) -> AdvisorResponse:
    await check_feature(Feature.BENCHMARKING, user)
    return await BenchmarkingEngine(session).compare(
        service_model=body.service_model,
        cert_class=body.cert_class,
        employee_range=body.employee_range,
        persona=body.persona,
    )


@router.post("/dashboard", response_model=AdvisorResponse)
async def advisor_dashboard(
    body: ClientDashboardRequest,
    user: UserContext = Depends(get_optional_user),
) -> AdvisorResponse:
    await check_feature(Feature.ASSESSMENT_PLANNER, user)
    return AdvisorDashboard().client_summary(body.clients, body.persona)
