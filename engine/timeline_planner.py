"""Certification timeline planning."""

from __future__ import annotations

from datetime import date, timedelta
from typing import Optional

from data.indexer import get_indexes
from engine.schemas import AdvisorResponse

CLASS_PROFILES = {
    "A": {"prep_days": 45, "assessment_days": 45, "remediation_days": 15, "validation_days": 15, "cost_low": 120000},
    "B": {"prep_days": 60, "assessment_days": 60, "remediation_days": 30, "validation_days": 30, "cost_low": 180000},
    "C": {"prep_days": 75, "assessment_days": 75, "remediation_days": 45, "validation_days": 45, "cost_low": 250000},
    "D": {"prep_days": 90, "assessment_days": 90, "remediation_days": 60, "validation_days": 60, "cost_low": 350000},
}


class TimelinePlanner:
    """Template-based certification timeline — not LLM-generated."""

    def __init__(self) -> None:
        self.indexes = get_indexes()

    def plan(
        self,
        cert_type: str = "20x",
        path: str = "Program",
        cert_class: str = "B",
        start_date: Optional[date] = None,
        team_engineers: int = 2,
        team_ops: float = 0.5,
        persona: str = "csp-engineer",
    ) -> AdvisorResponse:
        start = start_date or date.today()
        profile = CLASS_PROFILES.get(cert_class.upper(), CLASS_PROFILES["B"])

        prep_end = start + timedelta(days=profile["prep_days"])
        assess_start = prep_end + timedelta(days=1)
        assess_end = assess_start + timedelta(days=profile["assessment_days"])
        remed_start = assess_end + timedelta(days=1)
        remed_end = remed_start + timedelta(days=profile["remediation_days"])
        valid_start = remed_end + timedelta(days=1)
        valid_end = valid_start + timedelta(days=profile["validation_days"])
        authorization = valid_end + timedelta(days=14)

        total_days = (authorization - start).days
        months = round(total_days / 30, 1)

        milestones = [
            {"date": (start + timedelta(days=14)).isoformat(), "name": "Rules Briefing",
             "description": "Team understands FedRAMP 2026 rules"},
            {"date": (start + timedelta(days=profile["prep_days"] // 2)).isoformat(),
             "name": "Evidence Collection Phase 1", "description": "Gather 50% of required artifacts"},
            {"date": assess_start.isoformat(), "name": "Initial Assessment Begins",
             "description": "Assessor engagement starts"},
            {"date": remed_start.isoformat(), "name": "Remediation Phase",
             "description": "Address assessment findings"},
            {"date": authorization.isoformat(), "name": "Authorization Target",
             "description": "Official FedRAMP Certification target"},
        ]

        eng_hours = team_engineers * 40 * months
        ops_hours = int(team_ops * 40 * months)

        data = {
            "profile": {"type": cert_type, "path": path, "class": cert_class.upper()},
            "estimated_timeline": {
                "start": start.isoformat(),
                "assessment_prep": {"start": start.isoformat(), "days": profile["prep_days"],
                                    "end": prep_end.isoformat()},
                "initial_assessment": {"start": assess_start.isoformat(), "days": profile["assessment_days"],
                                       "end": assess_end.isoformat()},
                "remediation": {"start": remed_start.isoformat(), "days": profile["remediation_days"],
                                "end": remed_end.isoformat()},
                "independent_validation": {"start": valid_start.isoformat(), "days": profile["validation_days"],
                                           "end": valid_end.isoformat()},
                "authorization": authorization.isoformat(),
                "total_calendar_months": months,
            },
            "milestones": milestones,
            "resource_allocation": {
                "engineering": {"hours": eng_hours, "team_size": team_engineers, "months": months},
                "operations": {"hours": ops_hours, "team_size": team_ops, "months": months},
                "total_cost_estimate_low": profile["cost_low"],
                "total_cost_estimate_high": int(profile["cost_low"] * 1.67),
            },
            "class_comparison": {
                cls: {"months": round(
                    (CLASS_PROFILES[cls]["prep_days"] + CLASS_PROFILES[cls]["assessment_days"]
                     + CLASS_PROFILES[cls]["remediation_days"] + CLASS_PROFILES[cls]["validation_days"] + 14) / 30, 1
                ), "cost_low": CLASS_PROFILES[cls]["cost_low"]}
                for cls in CLASS_PROFILES
            },
        }

        return AdvisorResponse(
            rules_version=self.indexes.rules_version,
            persona=persona,
            confidence="MEDIUM",
            answer=f"Estimated {months} months to authorization for {cert_type}/{path}/Class {cert_class.upper()} starting {start.isoformat()}.",
            next_steps=[
                "Engage assessor 90 days before initial assessment",
                "Run gap analysis to refine timeline",
                f"Target authorization: {authorization.isoformat()}",
            ],
            data=data,
        )
