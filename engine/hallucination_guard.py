"""Validate LLM outputs against canonical rule data."""

from __future__ import annotations

from core.config import get_settings
from core.logger import get_logger
from engine.rules_engine import RulesEngine
from engine.schemas import AdvisorResponse, EvidenceRule, EvidenceTrail

logger = get_logger(__name__)


class HallucinationGuard:
    """Ensure every cited rule ID exists in canonical data."""

    def __init__(self, rules_engine: RulesEngine) -> None:
        self.rules_engine = rules_engine
        self.settings = get_settings()

    def validate_response(self, response: AdvisorResponse, persona: str) -> AdvisorResponse:
        candidates = self.rules_engine.extract_rule_id_candidates(response.answer)
        valid_ids = [rid for rid in candidates if self.rules_engine.rule_exists(rid)]
        hallucinated = [rid for rid in candidates if not self.rules_engine.rule_exists(rid)]

        if hallucinated:
            logger.error("Hallucinated rule IDs: %s", hallucinated)
            return self._unknown_response(response, persona, hallucinated)

        if not valid_ids:
            if candidates:
                return self._unknown_response(response, persona, candidates)
            response.confidence = "LOW"
            response.caveats.append("No rule IDs cited — verify with canonical sources.")
            response.rules_version = self.rules_engine.indexes.rules_version
            return response

        canonical_rules: list[EvidenceRule] = []
        all_controls: list[str] = []
        all_ksi: list[str] = []
        all_related: list[str] = []

        for rid in valid_ids:
            try:
                lookup = self.rules_engine.lookup(rid, persona)
                if lookup.evidence.rules:
                    canonical_rules.extend(lookup.evidence.rules)
                all_controls.extend(lookup.evidence.controls)
                all_ksi.extend(lookup.evidence.ksi_indicators)
                all_related.extend(lookup.evidence.related_rules)
            except Exception:
                pass

        response.confidence = "HIGH"
        response.evidence = EvidenceTrail(
            rule_ids=valid_ids,
            rules=canonical_rules,
            related_rules=list(dict.fromkeys(all_related)),
            controls=list(dict.fromkeys(all_controls)),
            ksi_indicators=list(dict.fromkeys(all_ksi)),
        )
        response.rules_version = self.rules_engine.indexes.rules_version
        return response

    def _unknown_response(
        self, response: AdvisorResponse, persona: str, bad_ids: list[str]
    ) -> AdvisorResponse:
        return AdvisorResponse(
            id=response.id,
            rules_version=self.rules_engine.indexes.rules_version,
            persona=persona,
            confidence="UNKNOWN",
            answer=(
                "I cannot verify this answer against the canonical FedRAMP rules. "
                f"The following cited rule IDs do not exist: {', '.join(bad_ids[:5])}. "
                "Use GET /api/v1/rules/{id} or GET /api/v1/evidence/checklist for verified guidance."
            ),
            evidence=EvidenceTrail(),
            caveats=response.caveats,
            next_steps=[
                "https://github.com/FedRAMP/community/discussions",
                "GET /api/v1/rules/VDR-CSO-DET",
                "GET /api/v1/evidence/checklist?cert_class=B&process=VDR",
            ],
            data=response.data,
        )
