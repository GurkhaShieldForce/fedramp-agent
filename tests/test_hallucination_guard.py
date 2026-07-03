"""Hallucination guard tests."""

from engine.hallucination_guard import HallucinationGuard
from engine.rules_engine import RulesEngine
from engine.schemas import AdvisorResponse


def test_valid_rule_ids(sample_indexes):
    engine = RulesEngine(sample_indexes)
    guard = HallucinationGuard(engine)
    initial = AdvisorResponse(
        answer="Per VDR-CSO-DET, providers MUST detect vulnerabilities.",
        rules_version="2026.07.02.02",
    )
    result = guard.validate_response(initial, "csp-engineer")
    assert result.confidence == "HIGH"
    assert "VDR-CSO-DET" in result.evidence.rule_ids


def test_hallucinated_rule_ids(sample_indexes):
    engine = RulesEngine(sample_indexes)
    guard = HallucinationGuard(engine)
    initial = AdvisorResponse(
        answer="Per ZZZ-ZZZ-999, you must comply.",
        rules_version="2026.07.02.02",
    )
    result = guard.validate_response(initial, "csp-engineer")
    assert result.confidence == "UNKNOWN"
    assert len(result.evidence.rule_ids) == 0


def test_hallucinated_vdr_b_det_pattern(sample_indexes):
    """Catch fake Class-B-prefixed rule IDs like VDR-B-DET-1."""
    engine = RulesEngine(sample_indexes)
    guard = HallucinationGuard(engine)
    initial = AdvisorResponse(
        answer="Class B providers must follow VDR-B-DET and VDR-B-DET-1 for scanning.",
        rules_version="2026.07.02.02",
    )
    result = guard.validate_response(initial, "csp-engineer")
    assert result.confidence == "UNKNOWN"
    assert "VDR-B-DET" in result.answer or "cannot verify" in result.answer.lower()
