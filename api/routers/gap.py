"""Gap analysis and evidence checklist endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, File, Form, UploadFile
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from api.middleware.auth import get_optional_user
from api.middleware.rate_limit import check_feature
from core.licensing import Feature, UserContext
from data.audit import log_query
from data.models import get_db
from engine.evidence_generator import EvidenceGenerator
from engine.gap_analyzer import GapAnalyzer
from engine.schemas import AdvisorResponse

router = APIRouter(tags=["Gap Analysis"])


class GapJsonRequest(BaseModel):
    controls: list[str]
    cert_type: str = "20x"
    path: str = "Program"
    cert_class: str = "B"
    persona: str = "csp-engineer"


@router.post("/gap/analyze", response_model=AdvisorResponse)
async def analyze_gap(
    user: UserContext = Depends(get_optional_user),
    session: AsyncSession = Depends(get_db),
    file: UploadFile | None = File(None),
    profile: str | None = Form(None),
    body: GapJsonRequest | None = None,
) -> AdvisorResponse:
    await check_feature(Feature.GAP_ANALYZER, user)
    analyzer = GapAnalyzer()

    if file:
        content = (await file.read()).decode("utf-8", errors="replace")
        controls = analyzer.parse_controls_csv(content)
        cert_type, path, cert_class = "20x", "Program", "B"
        if profile:
            import json
            p = json.loads(profile)
            cert_type = p.get("type", cert_type)
            path = p.get("path", path)
            cert_class = p.get("class", cert_class)
    elif body:
        controls = body.controls
        cert_type, path, cert_class = body.cert_type, body.path, body.cert_class
    else:
        from fastapi import HTTPException
        raise HTTPException(400, "Provide file upload or JSON body with controls")

    result = analyzer.analyze(controls, cert_type, path, cert_class)
    result.audit_trail_url = await log_query(
        session,
        query_id=result.id,
        rules_version=result.rules_version,
        request_data={"controls_count": len(controls), "profile": f"{cert_type}/{path}/{cert_class}"},
        response_data=result.model_dump(mode="json"),
        org_id=user.org_id,
        user_id=user.user_id,
        user_email=user.email,
    )
    return result


@router.get("/evidence/checklist", response_model=AdvisorResponse)
async def evidence_checklist(
    cert_type: str = "20x",
    path: str = "Program",
    cert_class: str = "B",
    process: str | None = None,
    user: UserContext = Depends(get_optional_user),
) -> AdvisorResponse:
    await check_feature(Feature.RULES_LOOKUP, user)
    return EvidenceGenerator().checklist(cert_type, path, cert_class, process)
