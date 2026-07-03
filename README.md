# FedRAMP Advisor Agent

Standalone Python/FastAPI service providing zero-hallucination FedRAMP compliance guidance grounded in [`fedramp-consolidated-rules.json`](https://github.com/FedRAMP/rules).

## Features

- **Rule lookup** with full evidence trail (rule IDs, force, effective dates, controls, KSI)
- **Scope decision tree** (deterministic, no LLM)
- **Gap analysis** (NIST controls → KSI coverage)
- **Timeline planner** (certification milestones by class)
- **Natural language queries** with hallucination guard (Claude → OpenAI fallback)
- **Self-maintaining ingestion** (GitHub webhook + 6h poller, smoke test gate, rollback)
- **VulnRisk integration** via REST + Auth0 JWT
- **Enterprise features** (assessment planning, benchmarking — Phase 2+)

## Quick Start

```bash
cp .env.example .env
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python scripts/init_db.py   # requires PostgreSQL
python scripts/seed_rules.py
uvicorn api.main:app --reload
```

Or with Docker:

```bash
cd docker && docker compose up --build
```

API: http://localhost:8000/api/v1/health

## API Endpoints

| Method | Path | Description |
|--------|------|-------------|
| GET | `/api/v1/health` | Service health + rules freshness |
| GET | `/api/v1/rules/{id}` | Rule lookup with evidence |
| GET | `/api/v1/rules?q=` | Keyword search |
| POST | `/api/v1/scope/decide` | Scope determination |
| POST | `/api/v1/timeline/plan` | Timeline planning |
| POST | `/api/v1/gap/analyze` | Gap analysis (CSV or JSON) |
| POST | `/api/v1/query` | Natural language query |
| GET | `/api/v1/audits/{id}` | Audit trail record |

## Development

```bash
pytest tests/
python scripts/test_queries.py   # 50 smoke tests
```

## License

- Core engine (`data/`, `engine/`): Apache 2.0 (Phase 4 OSS release)
- API (`api/`): MIT
- Enterprise (`engine/enterprise/`): Proprietary

## Documentation

- [Architecture](docs/ARCHITECTURE.md)
- [API Reference](docs/API.md)
- [VulnRisk Integration](docs/VULNRISK_INTEGRATION.md)
