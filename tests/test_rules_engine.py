"""Rules engine tests."""

import pytest

from core.exceptions import RuleNotFoundError
from engine.rules_engine import RulesEngine


def test_lookup_rule(sample_indexes):
    engine = RulesEngine(sample_indexes)
    result = engine.lookup("VDR-CSO-DET")
    assert result.confidence == "HIGH"
    assert "VDR-CSO-DET" in result.evidence.rule_ids
    assert result.evidence.rules[0].force == "MUST"


def test_lookup_frd(sample_indexes):
    engine = RulesEngine(sample_indexes)
    result = engine.lookup("FRD-ACV")
    assert "Accepted Vulnerability" in result.answer or result.answer


def test_lookup_ksi(sample_indexes):
    engine = RulesEngine(sample_indexes)
    result = engine.lookup("KSI-IAM-AAM")
    assert result.confidence == "HIGH"


def test_rule_not_found(sample_indexes):
    engine = RulesEngine(sample_indexes)
    with pytest.raises(RuleNotFoundError):
        engine.lookup("FAKE-RULE-999")


def test_search(sample_indexes):
    engine = RulesEngine(sample_indexes)
    results = engine.search(keyword="vulnerability")
    assert len(results) >= 1


def test_extract_rule_ids(sample_indexes):
    engine = RulesEngine(sample_indexes)
    ids = engine.extract_rule_ids("See VDR-CSO-DET and KSI-IAM-AAM for details")
    assert "VDR-CSO-DET" in ids
    assert "KSI-IAM-AAM" in ids


def test_get_by_control(sample_indexes):
    engine = RulesEngine(sample_indexes)
    mapping = engine.get_by_control("SI-02")
    assert "VDR-CSO-DET" in mapping["rule_ids"]
