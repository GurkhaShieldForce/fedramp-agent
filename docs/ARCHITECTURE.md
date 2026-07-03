# Architecture

## Overview

The FedRAMP Advisor Agent is a standalone FastAPI service that ingests rules from the [FedRAMP/rules](https://github.com/FedRAMP/rules) repository, validates against JSON schema, indexes into PostgreSQL, and serves deterministic + LLM-augmented queries with mandatory evidence trails.

## Data Flow

```
GitHub (fedramp-consolidated-rules.json)
    → Schema Validation
    → Delta Detection
    → PostgreSQL (parsed rules)
    → S3/MinIO (raw snapshots)
    → Index Builder (in-memory + Redis)
    → Query Engines
    → AdvisorResponse envelope
```

## Storage Layers

| Layer | Purpose |
|-------|---------|
| PostgreSQL | Canonical parsed rules, audit logs, sync history |
| S3/MinIO | Append-only raw JSON snapshots |
| `/tmp/` cache | Cold-start fallback |
| Redis | Query result cache, index metadata |

## Startup Sequence

1. Load active `rules_versions` from PostgreSQL (fast path, <10s)
2. If empty: load `/tmp/` cache or fetch GitHub
3. Rebuild in-memory indexes
4. Serve requests from indexes

## Sync Pipeline

1. Webhook or 6h Celery poller triggers sync
2. Download + validate schema
3. Transactional ingest (inactive version)
4. Rebuild indexes
5. Run 50 smoke tests
6. On pass: activate version, archive S3, flush Redis
7. On fail: rollback, PagerDuty alert, no auto-retry

## Zero-Hallucination Design

- Deterministic engines handle rule lookup, scope, timeline, gap analysis
- LLM only for natural language; all cited rule IDs validated against indexes
- Hallucinated IDs → `confidence=UNKNOWN`, empty evidence

## Licensing

- `ENFORCE_LICENSING=false` in Phase 0-1 (all features free)
- Phase 2+: tier gating via `core/licensing.py` + rate limit middleware

## Security

- Audit logs encrypted (AES-256-GCM), 7-year retention
- Auth0 JWT from VulnRisk (optional in dev)
- No secrets in code
