"""Evidence checklist generation by certification profile."""

from __future__ import annotations

from data.indexer import get_indexes
from engine.schemas import AdvisorResponse


class EvidenceGenerator:
    """Generate artifact checklists from rules data."""

    def __init__(self) -> None:
        self.indexes = get_indexes()

    def checklist(
        self,
        cert_type: str = "20x",
        path: str = "Program",
        cert_class: str = "B",
        process: str | None = None,
        persona: str = "csp-engineer",
    ) -> AdvisorResponse:
        items = []
        for rule_id, rule in self.indexes.frr_index.items():
            if process and rule.get("process", "").upper() != process.upper():
                continue
            artifacts = rule.get("artifacts", {})
            all_artifacts = artifacts.get("all", [])
            class_artifacts = artifacts.get("by_class", {}).get(cert_class, [])
            combined = list(dict.fromkeys(all_artifacts + class_artifacts))
            if combined:
                items.append({
                    "rule_id": rule_id,
                    "name": rule.get("name"),
                    "force": rule.get("force"),
                    "artifacts": combined,
                    "provided": False,
                })

        return AdvisorResponse(
            rules_version=self.indexes.rules_version,
            persona=persona,
            confidence="HIGH",
            answer=f"Evidence checklist for {cert_type}/{path}/Class {cert_class}: {len(items)} rules with artifacts.",
            data={
                "profile": {"type": cert_type, "path": path, "class": cert_class},
                "artifact_checklist": items,
                "total_rules": len(items),
            },
        )
