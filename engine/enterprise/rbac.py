"""RBAC for enterprise personas (Phase 4)."""

from __future__ import annotations

from enum import Enum


class Persona(str, Enum):
    CSP_ENGINEER = "csp-engineer"
    ADVISOR = "advisor"
    AGENCY = "agency"
    ASSESSOR = "assessor"
    FEDRAMP_PMO = "fedramp-pmo"
    FEDERAL_CIO = "federal-cio"


PERSONA_PERMISSIONS: dict[Persona, set[str]] = {
    Persona.CSP_ENGINEER: {"rules", "scope", "gap", "timeline", "query"},
    Persona.ADVISOR: {"rules", "scope", "gap", "timeline", "query", "assessment", "benchmark", "dashboard"},
    Persona.AGENCY: {"rules", "scope", "vendor_fit", "query"},
    Persona.ASSESSOR: {"rules", "gap", "evidence", "query"},
    Persona.FEDRAMP_PMO: {"rules", "query", "policy", "precedent"},
    Persona.FEDERAL_CIO: {"rules", "query", "risk_scorecard", "adoption"},
}


def check_persona_permission(persona: str, permission: str) -> bool:
    try:
        p = Persona(persona)
    except ValueError:
        return False
    return permission in PERSONA_PERMISSIONS.get(p, set())
