"""NIST control to FedRAMP KSI/FRR mapping."""

from __future__ import annotations

from data.indexer import RuleIndexes, get_indexes


class ControlMapper:
    """Map NIST 800-53 controls to FedRAMP rules and KSI indicators."""

    def __init__(self, indexes: RuleIndexes | None = None) -> None:
        self.indexes = indexes or get_indexes()

    def normalize_control_id(self, control_id: str) -> str:
        return control_id.strip().lower().replace("_", "-").replace(" ", "")

    def map_control(self, control_id: str) -> dict:
        norm = self.normalize_control_id(control_id)
        # Try exact match, then family prefix
        mapping = self.indexes.control_map.get(norm, {})
        if not mapping:
            family = norm.split("-")[0] if "-" in norm else norm[:2]
            rule_ids, ksi_ids = [], []
            for cid, m in self.indexes.control_map.items():
                if cid.startswith(family):
                    rule_ids.extend(m.get("rule_ids", []))
                    ksi_ids.extend(m.get("ksi_ids", []))
            mapping = {
                "nist_control_id": norm,
                "rule_ids": list(set(rule_ids)),
                "ksi_ids": list(set(ksi_ids)),
            }
        return {
            "input": control_id,
            "nist_control_id": mapping.get("nist_control_id", norm),
            "rule_ids": mapping.get("rule_ids", []),
            "ksi_ids": mapping.get("ksi_ids", []),
        }

    def map_controls(self, control_ids: list[str]) -> list[dict]:
        return [self.map_control(c) for c in control_ids]
