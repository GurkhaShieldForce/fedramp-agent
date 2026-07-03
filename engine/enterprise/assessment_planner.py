"""Full certification assessment planning reports."""

from __future__ import annotations

from datetime import date

from data.indexer import get_indexes
from engine.gap_analyzer import GapAnalyzer
from engine.schemas import AdvisorResponse
from engine.timeline_planner import TimelinePlanner


class AssessmentPlanner:
    """Generate comprehensive certification roadmap."""

    def __init__(self) -> None:
        self.indexes = get_indexes()
        self.timeline = TimelinePlanner()
        self.gap = GapAnalyzer()

    def plan(
        self,
        org_name: str,
        cert_type: str = "20x",
        path: str = "Program",
        cert_class: str = "B",
        control_ids: list[str] | None = None,
        team_engineers: int = 2,
        persona: str = "advisor",
    ) -> AdvisorResponse:
        timeline = self.timeline.plan(
            cert_type=cert_type, path=path, cert_class=cert_class,
            team_engineers=team_engineers, persona=persona,
        )
        gap_data = None
        if control_ids:
            gap_result = self.gap.analyze(control_ids, cert_type, path, cert_class, persona)
            gap_data = gap_result.data

        tl = timeline.data or {}
        coverage = gap_data.get("coverage", {}) if gap_data else {}
        success_rate = 85.0 if coverage.get("coverage_pct", 0) >= 80 else 65.0

        report = {
            "executive_summary": {
                "organization": org_name,
                "profile": f"{cert_type}/{path}/Class {cert_class}",
                "estimated_months": tl.get("estimated_timeline", {}).get("total_calendar_months"),
                "success_likelihood_pct": success_rate,
                "authorization_target": tl.get("estimated_timeline", {}).get("authorization"),
            },
            "roadmap": timeline.data,
            "gap_analysis": gap_data,
            "risk_profile": {
                "likelihood_of_success": "high" if success_rate >= 80 else "medium",
                "key_risks": [
                    "Assessor availability",
                    "Gap remediation timeline",
                    "Resource allocation",
                ],
            },
            "budget_estimate": tl.get("resource_allocation", {}),
            "advisor_hours_estimate": int(tl.get("estimated_timeline", {}).get("total_calendar_months", 6) * 40),
        }

        return AdvisorResponse(
            rules_version=self.indexes.rules_version,
            persona=persona,
            confidence="MEDIUM",
            answer=f"Assessment plan for {org_name}: {report['executive_summary']['estimated_months']} months to authorization.",
            data=report,
            next_steps=[
                "Review executive summary with C-suite",
                "Assign engineering resources per roadmap",
                "Engage assessor 90 days before assessment",
            ],
        )
