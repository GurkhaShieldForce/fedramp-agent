"""Smoke test runner for post-sync validation."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

from engine.rules_engine import RulesEngine
from engine.scope_engine import ScopeEngine
from engine.timeline_planner import TimelinePlanner

FIXTURES_PATH = Path(__file__).resolve().parent.parent / "tests" / "fixtures" / "smoke_queries.json"


@dataclass
class SmokeTestResult:
    passed: int = 0
    total: int = 0
    failed: list[str] = field(default_factory=list)
    errors: list[dict] = field(default_factory=list)
    duration_ms: int = 0


class SmokeTestRunner:
    """Execute pre-recorded queries against live indexes."""

    def __init__(self, fixtures_path: Path | None = None) -> None:
        self.fixtures_path = fixtures_path or FIXTURES_PATH
        self.rules_engine = RulesEngine()
        self.scope_engine = ScopeEngine()
        self.timeline = TimelinePlanner()

    def load_tests(self) -> list[dict]:
        if not self.fixtures_path.exists():
            return []
        data = json.loads(self.fixtures_path.read_text())
        return data.get("tests", [])

    async def run(self) -> SmokeTestResult:
        import time
        start = time.perf_counter()
        tests = self.load_tests()
        result = SmokeTestResult(total=len(tests))

        for test in tests:
            tid = test.get("id", "unknown")
            try:
                ok = self._run_one(test)
                if ok:
                    result.passed += 1
                else:
                    result.failed.append(tid)
                    result.errors.append({"test_id": tid, "error": "Assertion failed"})
            except Exception as e:
                result.failed.append(tid)
                result.errors.append({"test_id": tid, "error_message": str(e)})

        result.duration_ms = int((time.perf_counter() - start) * 1000)
        return result

    def _run_one(self, test: dict) -> bool:
        ttype = test.get("type", "")
        if ttype == "rule_lookup":
            resp = self.rules_engine.lookup(test["input"])
            return resp.confidence == test.get("expect_confidence", "HIGH")
        if ttype == "rule_exists":
            return self.rules_engine.rule_exists(test["input"])
        if ttype == "ksi_lookup":
            return self.rules_engine.rule_exists(test["input"])
        if ttype == "scope":
            resp = self.scope_engine.decide(test.get("answers", {}))
            expected = test.get("expect", "")
            actual = (resp.data or {}).get("scope_determination", "")
            return actual == expected
        if ttype == "timeline":
            resp = self.timeline.plan(
                cert_type=test.get("cert_type", "20x"),
                cert_class=test.get("cert_class", "B"),
            )
            return resp.data is not None and "estimated_timeline" in resp.data
        return False


if __name__ == "__main__":
    import asyncio

    async def _main():
        # Build indexes from cache if not loaded (standalone mode)
        from data.indexer import get_indexes, set_indexes, RuleIndexes
        from data.ingest import FedrampRulesSyncEngine
        from engine.rules_engine import RulesEngine

        if not get_indexes().frr_index:
            engine = FedrampRulesSyncEngine()
            cached = engine.load_cache()
            if not cached:
                import httpx
                cached, _ = await engine.download_from_github()
                engine.save_cache(cached)
            rules_map = engine._parse_rules_map(cached)
            idx = RuleIndexes(rules_version=cached.get("info", {}).get("version", "unknown"))
            for rule_id, data in rules_map.items():
                idx.frr_index[rule_id] = {
                    "id": rule_id,
                    "process": data.get("_process"),
                    "subset": data.get("_subset"),
                    "name": data.get("name"),
                    "statement": data.get("statement"),
                    "force": data.get("force"),
                    "affects": data.get("affects", []),
                    "controls": data.get("controls", []),
                    "related_rules": data.get("related", []),
                }
            for theme, tdata in cached.get("KSI", {}).items():
                for iid, idata in tdata.get("indicators", {}).items():
                    idx.ksi_index[iid] = {"id": iid, "theme_id": theme, **idata}
            set_indexes(idx)

        runner = SmokeTestRunner()
        result = await runner.run()
        print(f"Passed: {result.passed}/{result.total}")
        if result.failed:
            print("Failed:", result.failed)
            raise SystemExit(1)

    asyncio.run(_main())
