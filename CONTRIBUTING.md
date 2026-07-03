# Contributing to FedRAMP Advisor Agent

## Open Source Components (Phase 4)

- `data/` — Apache 2.0
- `engine/rules_engine.py`, `scope_engine.py`, `gap_analyzer.py`, `timeline_planner.py` — Apache 2.0
- `api/` — MIT
- `engine/enterprise/` — Proprietary (not included in OSS release)

## Development Setup

See [README.md](README.md).

## Pull Requests

1. Fork and branch from `main`
2. Run `pytest tests/` and `python scripts/test_queries.py`
3. Ensure zero hallucinated rule IDs in changes affecting LLM output
4. Include tests for new features

## Smoke Tests

All PRs that touch query engines must pass 50/50 smoke tests.
