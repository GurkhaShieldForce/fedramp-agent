"""Shared Pydantic response models."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Literal, Optional
from uuid import uuid4

from pydantic import BaseModel, Field


class EvidenceRule(BaseModel):
    id: str
    name: Optional[str] = None
    statement: Optional[str] = None
    force: Optional[str] = None
    affected_parties: list[str] = Field(default_factory=list)
    effective_date: Optional[str] = None
    github_url: Optional[str] = None


class EvidenceTrail(BaseModel):
    rule_ids: list[str] = Field(default_factory=list)
    rules: list[EvidenceRule] = Field(default_factory=list)
    related_rules: list[str] = Field(default_factory=list)
    controls: list[str] = Field(default_factory=list)
    ksi_indicators: list[str] = Field(default_factory=list)
    frd_terms: list[str] = Field(default_factory=list)


class AdvisorResponse(BaseModel):
    id: str = Field(default_factory=lambda: f"query-{uuid4().hex[:12]}")
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    rules_version: str = ""
    persona: str = "csp-engineer"
    confidence: Literal["HIGH", "MEDIUM", "LOW", "UNKNOWN"] = "HIGH"
    answer: str = ""
    evidence: EvidenceTrail = Field(default_factory=EvidenceTrail)
    caveats: list[str] = Field(default_factory=lambda: [
        "This is guidance, not legal advice.",
        "Your assessor has final say on compliance.",
        "Effective dates subject to change.",
    ])
    audit_trail_url: str = ""
    next_steps: list[str] = Field(default_factory=list)
    data: Optional[dict[str, Any]] = None
