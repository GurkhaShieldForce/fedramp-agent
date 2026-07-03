"""Control gap analysis against FedRAMP KSI indicators."""

from __future__ import annotations

import csv
import io
from typing import Optional

from data.indexer import get_indexes
from engine.mapper import ControlMapper
from engine.schemas import AdvisorResponse, EvidenceTrail

KSI_THEMES = ["IAM", "MLA", "CNA", "SVC", "CMT", "SCR", "INR", "CED"]


class GapAnalyzer:
    """Analyze uploaded NIST controls against KSI coverage."""

    def __init__(self) -> None:
        self.indexes = get_indexes()
        self.mapper = ControlMapper(self.indexes)

    def parse_controls_csv(self, content: str) -> list[str]:
        controls = []
        reader = csv.reader(io.StringIO(content))
        for row in reader:
            for cell in row:
                cell = cell.strip()
                if cell and not cell.lower().startswith("control"):
                    controls.append(cell)
        return controls

    def analyze(
        self,
        control_ids: list[str],
        cert_type: str = "20x",
        path: str = "Program",
        cert_class: str = "B",
        persona: str = "csp-engineer",
    ) -> AdvisorResponse:
        covered_ksi: set[str] = set()
        covered_rules: set[str] = set()

        for ctrl in control_ids:
            mapping = self.mapper.map_control(ctrl)
            covered_ksi.update(mapping.get("ksi_ids", []))
            covered_rules.update(mapping.get("rule_ids", []))

        all_ksi = set(self.indexes.ksi_index.keys())
        gaps = []
        by_theme: dict[str, dict] = {}

        for ksi_id, ksi in self.indexes.ksi_index.items():
            theme = ksi.get("theme_id", ksi_id.split("-")[1] if "-" in ksi_id else "OTHER")
            by_theme.setdefault(theme, {"total": 0, "covered": 0, "indicators": []})
            by_theme[theme]["total"] += 1
            if ksi_id in covered_ksi:
                by_theme[theme]["covered"] += 1
            else:
                by_theme[theme]["indicators"].append(ksi_id)
                gaps.append({
                    "indicator": ksi_id,
                    "name": ksi.get("name"),
                    "theme": theme,
                    "statement": ksi.get("statement"),
                    "why_needed": f"FedRAMP requirement for Class {cert_class}",
                    "your_coverage": "Not covered by submitted controls",
                    "required_evidence": ksi.get("class_variants", {}).get(cert_class, []),
                    "related_rules": self._rules_for_ksi(ksi_id),
                    "remediation_priority": self._priority(theme),
                })

        total = len(all_ksi) or 1
        covered_count = len(covered_ksi)
        coverage_pct = round(covered_count / total * 100, 1)

        by_theme_pct = {
            t: {
                **v,
                "pct": round(v["covered"] / v["total"] * 100, 1) if v["total"] else 0,
            }
            for t, v in by_theme.items()
        }

        gaps.sort(key=lambda g: g["remediation_priority"])

        data = {
            "profile": {"type": cert_type, "path": path, "class": cert_class},
            "coverage": {
                "total_ksi_indicators": total,
                "covered": covered_count,
                "coverage_pct": coverage_pct,
                "by_theme": by_theme_pct,
            },
            "gaps": gaps[:50],
            "submitted_controls": control_ids,
            "estimated_remediation": {
                "high_priority_gaps": len([g for g in gaps if g["remediation_priority"] <= 2]),
                "timeline": "4-6 months" if coverage_pct < 80 else "2-4 months",
            },
        }

        return AdvisorResponse(
            rules_version=self.indexes.rules_version,
            persona=persona,
            confidence="HIGH",
            answer=f"KSI coverage: {coverage_pct}% ({covered_count}/{total} indicators). {len(gaps)} gaps identified.",
            evidence=EvidenceTrail(
                ksi_indicators=list(covered_ksi)[:20],
                rule_ids=list(covered_rules)[:20],
            ),
            next_steps=[
                f"Focus on themes with lowest coverage",
                "Implement highest priority gaps first",
                "Re-run gap analysis after remediation",
            ],
            data=data,
        )

    def _rules_for_ksi(self, ksi_id: str) -> list[str]:
        rules = []
        for cm in self.indexes.control_map.values():
            if ksi_id in cm.get("ksi_ids", []):
                rules.extend(cm.get("rule_ids", []))
        return list(set(rules))[:5]

    def _priority(self, theme: str) -> int:
        priorities = {"INR": 1, "IAM": 1, "MLA": 2, "CMT": 2, "CNA": 3, "SCR": 3, "SVC": 4, "CED": 5}
        return priorities.get(theme, 3)
