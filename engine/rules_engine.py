"""Rule lookup, search, and filtering."""

from __future__ import annotations

import re
from typing import Any, Optional

from core.config import get_settings
from core.exceptions import RuleNotFoundError
from data.indexer import RuleIndexes, get_indexes
from engine.schemas import AdvisorResponse, EvidenceRule, EvidenceTrail


class RulesEngine:
    """Deterministic rules engine — no LLM."""

    RULE_ID_PATTERN = re.compile(
        r"^([A-Z]{3})-([A-Z]{3})-([A-Z0-9]+)$|^(FRD-[A-Z]{3})$|^(KSI-[A-Z]{3}-[A-Z0-9]+)$"
    )

    def __init__(self, indexes: Optional[RuleIndexes] = None) -> None:
        self.indexes = indexes or get_indexes()
        self.settings = get_settings()

    def _github_url(self, rule_id: str) -> str:
        return (
            f"https://github.com/{self.settings.github_rules_repo}/blob/"
            f"{self.settings.github_rules_branch}/{self.settings.github_rules_path}"
        )

    def lookup(self, rule_id: str, persona: str = "csp-engineer") -> AdvisorResponse:
        rule_id = rule_id.strip().upper()
        rule = self.indexes.frr_index.get(rule_id)
        if not rule:
            # Try FRD
            frd = self.indexes.frd_index.get(rule_id)
            if frd:
                return self._frd_response(frd, persona)
            # Try KSI
            ksi = self.indexes.ksi_index.get(rule_id)
            if ksi:
                return self._ksi_response(ksi, persona)
            raise RuleNotFoundError(f"Rule {rule_id} not found")

        related = rule.get("related_rules", [])
        controls = rule.get("controls", [])
        ksi_ids = rule.get("ksi_indicators", [])
        for cm in self.indexes.control_map.values():
            if rule_id in cm.get("rule_ids", []):
                for kid in cm.get("ksi_ids", []):
                    if kid not in ksi_ids:
                        ksi_ids.append(kid)

        evidence_rule = EvidenceRule(
            id=rule_id,
            name=rule.get("name"),
            statement=rule.get("statement"),
            force=rule.get("force"),
            affected_parties=rule.get("affects", []),
            effective_date=self._extract_effective_date(rule),
            github_url=self._github_url(rule_id),
        )

        return AdvisorResponse(
            rules_version=self.indexes.rules_version,
            persona=persona,
            confidence="HIGH",
            answer=rule.get("statement") or rule.get("name", ""),
            evidence=EvidenceTrail(
                rule_ids=[rule_id],
                rules=[evidence_rule],
                related_rules=related,
                controls=controls,
                ksi_indicators=ksi_ids,
            ),
            next_steps=[
                f"Review full rule text at {self._github_url(rule_id)}",
                "See related rules: " + ", ".join(related[:5]) if related else "No related rules",
            ],
            data={"rule": rule},
        )

    def _frd_response(self, frd: dict, persona: str) -> AdvisorResponse:
        return AdvisorResponse(
            rules_version=self.indexes.rules_version,
            persona=persona,
            confidence="HIGH",
            answer=frd.get("definition", ""),
            evidence=EvidenceTrail(
                frd_terms=[frd["id"]],
            ),
            data={"definition": frd},
        )

    def _ksi_response(self, ksi: dict, persona: str) -> AdvisorResponse:
        return AdvisorResponse(
            rules_version=self.indexes.rules_version,
            persona=persona,
            confidence="HIGH",
            answer=ksi.get("statement", ""),
            evidence=EvidenceTrail(
                ksi_indicators=[ksi["id"]],
                controls=ksi.get("controls", []),
            ),
            data={"ksi": ksi},
        )

    def _extract_effective_date(self, rule: dict) -> Optional[str]:
        eff = rule.get("effective_dates") or rule.get("effective") or {}
        if isinstance(eff, dict):
            dates = eff.get("date", eff)
            if isinstance(dates, dict):
                return dates.get("obtain") or dates.get("maintain")
        return None

    def search(
        self,
        keyword: str = "",
        process: Optional[str] = None,
        force: Optional[str] = None,
        limit: int = 50,
    ) -> list[dict[str, Any]]:
        results = []
        kw = keyword.lower()
        for rule_id, rule in self.indexes.frr_index.items():
            if process and rule.get("process", "").upper() != process.upper():
                continue
            if force and rule.get("force", "").upper() != force.upper():
                continue
            if kw:
                haystack = " ".join([
                    rule_id,
                    rule.get("name", "") or "",
                    rule.get("statement", "") or "",
                ]).lower()
                if kw not in haystack:
                    continue
            results.append({"id": rule_id, **rule})
            if len(results) >= limit:
                break
        return results

    def get_by_control(self, nist_id: str) -> dict[str, Any]:
        nist_id = nist_id.lower().replace("_", "-")
        mapping = self.indexes.control_map.get(nist_id, {})
        return {
            "nist_control_id": nist_id,
            "rule_ids": mapping.get("rule_ids", []),
            "ksi_ids": mapping.get("ksi_ids", []),
        }

    def get_by_ksi(self, ksi_id: str) -> Optional[dict]:
        return self.indexes.ksi_index.get(ksi_id.upper())

    def rule_exists(self, rule_id: str) -> bool:
        rid = rule_id.strip().upper()
        return (
            rid in self.indexes.frr_index
            or rid in self.indexes.frd_index
            or rid in self.indexes.ksi_index
        )

    def extract_rule_id_candidates(self, text: str) -> list[str]:
        """Broad extraction including IDs that may be hallucinated (for validation)."""
        patterns = [
            r"[A-Z]{3}-[A-Z]{3}-[A-Z0-9]+",
            r"[A-Z]{3}-[A-Z0-9]{1,3}-[A-Z0-9]+(?:-[A-Z0-9]+)*",
            r"FRD-[A-Z]{3}",
            r"KSI-[A-Z]{3}-[A-Z0-9]+",
        ]
        found: list[str] = []
        upper = text.upper()
        for pat in patterns:
            found.extend(re.findall(pat, upper))
        return list(dict.fromkeys(found))

    def extract_rule_ids(self, text: str) -> list[str]:
        return [rid for rid in self.extract_rule_id_candidates(text) if self.rule_exists(rid)]
