"""Scope engine tests."""

from engine.scope_engine import ScopeEngine


def test_out_of_scope_no_federal_data(sample_indexes):
    engine = ScopeEngine()
    result = engine.decide({"federal_data": "No"})
    assert result.data["scope_determination"] == "OUT_OF_SCOPE"


def test_in_scope_federal_data(sample_indexes):
    engine = ScopeEngine()
    result = engine.decide({
        "federal_data": "Yes",
        "impact": "Significant",
        "category": "General SaaS",
    })
    assert result.data["scope_determination"] == "IN_SCOPE"


def test_social_media_out_of_scope(sample_indexes):
    engine = ScopeEngine()
    result = engine.decide({
        "federal_data": "Yes",
        "category": "Social media / comms",
        "social_policy": "Yes",
    })
    assert result.data["scope_determination"] == "OUT_OF_SCOPE"


def test_ambiguous(sample_indexes):
    engine = ScopeEngine()
    result = engine.decide({})
    assert result.data["scope_determination"] == "AMBIGUOUS"


def test_negligible_impact(sample_indexes):
    engine = ScopeEngine()
    result = engine.decide({"federal_data": "Yes", "impact": "Negligible"})
    assert result.data["scope_determination"] == "LIKELY_OUT_OF_SCOPE"
