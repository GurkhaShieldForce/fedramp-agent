"""Deterministic scope decision tree."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Optional

import yaml

from data.indexer import get_indexes
from engine.schemas import AdvisorResponse, EvidenceTrail

SCOPE_CONFIG_PATH = Path(__file__).parent.parent / "data_files" / "scope_decision_tree.yaml"


DEFAULT_SCOPE_TREE = {
    "steps": [
        {
            "id": "service_type",
            "question": "What type of cloud service are you building?",
            "options": ["IaaS", "PaaS", "SaaS", "Other"],
        },
        {
            "id": "federal_data",
            "question": "Will your service process, store, or maintain federal information?",
            "options": ["Yes", "No", "Maybe"],
            "branches": {
                "No": {"result": "OUT_OF_SCOPE", "reason": "No federal information — FedRAMP not required."},
            },
        },
        {
            "id": "multi_agency",
            "question": "Is your service designed for use by multiple federal agencies?",
            "options": ["Yes", "No", "Single agency on cloud"],
        },
        {
            "id": "integration",
            "question": "Agencies integrate your service into IAM, security monitoring, or SSO?",
            "options": ["Yes", "No", "Some"],
        },
        {
            "id": "category",
            "question": "Which category best describes your service?",
            "options": [
                "Social media / comms",
                "Search engine",
                "Info provider",
                "Negligible risk",
                "General SaaS",
                "Other",
            ],
            "branches": {
                "Social media / comms": {
                    "followup": {
                        "id": "social_policy",
                        "question": "Used per agency social media policies?",
                        "options": ["Yes", "No"],
                        "branches": {
                            "Yes": {"result": "OUT_OF_SCOPE"},
                            "No": {"result": "IN_SCOPE"},
                        },
                    }
                },
                "Info provider": {
                    "followup": {
                        "id": "permanent_data",
                        "question": "Do you permanently maintain federal information?",
                        "options": ["Yes", "No, temporary"],
                        "branches": {
                            "No, temporary": {"result": "OUT_OF_SCOPE"},
                            "Yes": {"result": "IN_SCOPE"},
                        },
                    }
                },
            },
        },
        {
            "id": "impact",
            "question": "If breached, impact would be:",
            "options": ["Negligible", "Minor", "Significant", "Debilitating"],
            "branches": {
                "Negligible": {"result": "LIKELY_OUT_OF_SCOPE"},
            },
        },
    ]
}


class ScopeEngine:
    """Interactive scope decision tree — deterministic, no LLM."""

    def __init__(self) -> None:
        self.indexes = get_indexes()
        self._tree = self._load_tree()

    def _load_tree(self) -> dict:
        if SCOPE_CONFIG_PATH.exists():
            return yaml.safe_load(SCOPE_CONFIG_PATH.read_text())
        return DEFAULT_SCOPE_TREE

    def get_questions(self) -> list[dict]:
        return self._tree.get("steps", [])

    def decide(self, answers: dict[str, str], persona: str = "csp-engineer") -> AdvisorResponse:
        determination, confidence, reasoning, category = self._evaluate(answers)

        next_steps = []
        if determination in ("IN_SCOPE", "AMBIGUOUS", "LIKELY_IN_SCOPE"):
            next_steps = [
                "1. Select certification profile (Type/Path/Class)",
                "2. Run gap analysis (upload your NIST controls)",
                "3. Build timeline plan",
            ]
        elif determination in ("OUT_OF_SCOPE", "LIKELY_OUT_OF_SCOPE"):
            next_steps = [
                "Document scope determination rationale",
                "Re-evaluate if federal data handling changes",
            ]

        return AdvisorResponse(
            rules_version=self.indexes.rules_version,
            persona=persona,
            confidence="HIGH" if determination != "AMBIGUOUS" else "MEDIUM",
            answer=reasoning,
            evidence=EvidenceTrail(
                rule_ids=["FRD-SCP"] if "FRD-SCP" in self.indexes.frd_index else [],
                frd_terms=["Scope"],
            ),
            next_steps=next_steps,
            data={
                "scope_determination": determination,
                "confidence_score": confidence,
                "reasoning": reasoning,
                "category": category,
                "answers": answers,
            },
        )

    def _evaluate(self, answers: dict[str, str]) -> tuple[str, float, str, Optional[str]]:
        federal = answers.get("federal_data", answers.get("federal_information", ""))
        if federal == "No":
            return (
                "OUT_OF_SCOPE",
                0.95,
                "Your service does not process federal information. FedRAMP is not required unless scope changes.",
                answers.get("category"),
            )

        category = answers.get("category", "General SaaS")
        if category == "Social media / comms":
            if answers.get("social_policy") == "Yes":
                return ("OUT_OF_SCOPE", 0.9, "Social media used per agency policy — out of scope.", category)
            return ("IN_SCOPE", 0.85, "Social media not per agency policy — in scope.", category)

        if category == "Info provider":
            if answers.get("permanent_data") == "No, temporary":
                return ("OUT_OF_SCOPE", 0.9, "Temporary federal information only — out of scope.", category)
            return ("IN_SCOPE", 0.85, "Permanently maintains federal information — in scope.", category)

        impact = answers.get("impact", "")
        if impact == "Negligible":
            return ("LIKELY_OUT_OF_SCOPE", 0.8, "Negligible breach impact suggests likely out of scope.", category)

        multi = answers.get("multi_agency", "")
        if multi == "No":
            integration = answers.get("integration", "")
            if integration == "No":
                return (
                    "OUT_OF_SCOPE",
                    0.85,
                    "Single agency, no shared responsibility integrations — likely out of scope.",
                    category,
                )
            return (
                "IN_SCOPE",
                0.8,
                "Single agency with shared responsibility model — in scope.",
                category,
            )

        if federal in ("Yes", "Maybe") and impact in ("Minor", "Significant", "Debilitating", ""):
            return (
                "IN_SCOPE",
                0.9,
                f"Federal information involved with {impact or 'material'} impact — FedRAMP certification required.",
                category,
            )

        return (
            "AMBIGUOUS",
            0.6,
            "Insufficient information for definitive scope determination. Consult FedRAMP scope guidance.",
            category,
        )
