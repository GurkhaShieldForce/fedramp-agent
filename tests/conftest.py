"""Pytest configuration."""

import pytest

from data.indexer import RuleIndexes, set_indexes


@pytest.fixture
def sample_indexes() -> RuleIndexes:
    indexes = RuleIndexes(
        rules_version="2026.07.02.02",
        commit_sha="abc123",
        frr_index={
            "VDR-CSO-DET": {
                "id": "VDR-CSO-DET",
                "process": "VDR",
                "subset": "all",
                "name": "Vulnerability Detection",
                "statement": "Providers MUST systematically discover vulnerabilities.",
                "force": "MUST",
                "affects": ["Providers"],
                "controls": ["si-02"],
                "related_rules": ["VDR-CSO-RES"],
                "artifacts": {"all": ["Vulnerability detection procedure"]},
            },
            "CDS-CSO-PUB": {
                "id": "CDS-CSO-PUB",
                "process": "CDS",
                "subset": "all",
                "name": "Public Information",
                "statement": "Providers MUST publicly share up-to-date information.",
                "force": "MUST",
                "affects": ["Providers"],
            },
        },
        frd_index={
            "FRD-ACV": {
                "id": "FRD-ACV",
                "term": "Accepted Vulnerability",
                "definition": "A vulnerability that the provider does not intend to fully remediate.",
            }
        },
        ksi_index={
            "KSI-IAM-AAM": {
                "id": "KSI-IAM-AAM",
                "theme_id": "IAM",
                "theme_name": "Identity and Access Management",
                "name": "Automating Account Management",
                "statement": "Account lifecycle managed using automation.",
                "controls": ["ac-2.2"],
            }
        },
        control_map={
            "si-02": {"nist_control_id": "si-02", "rule_ids": ["VDR-CSO-DET"], "ksi_ids": []},
            "ac-2.2": {"nist_control_id": "ac-2.2", "rule_ids": [], "ksi_ids": ["KSI-IAM-AAM"]},
        },
    )
    set_indexes(indexes)
    return indexes
