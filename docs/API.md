# API Reference

Base URL: `http://localhost:8000/api/v1`

## Response Envelope

All query endpoints return `AdvisorResponse`:

```json
{
  "id": "query-abc123",
  "timestamp": "2026-07-03T14:22:00Z",
  "rules_version": "2026.07.02.02",
  "persona": "csp-engineer",
  "confidence": "HIGH",
  "answer": "...",
  "evidence": {
    "rule_ids": ["VDR-CSO-DET"],
    "rules": [{ "id": "VDR-CSO-DET", "force": "MUST", "statement": "..." }],
    "related_rules": [],
    "controls": ["si-02"],
    "ksi_indicators": []
  },
  "caveats": ["This is guidance, not legal advice."],
  "audit_trail_url": "http://localhost:8000/api/v1/audits/query-abc123",
  "next_steps": []
}
```

## Endpoints

### GET /health

Returns service status, rules freshness, DB/Redis health.

### GET /rules/{rule_id}

Lookup FRR, FRD, or KSI by ID.

Query params: `persona` (default: `csp-engineer`)

### GET /rules

Search rules. Params: `q`, `process`, `force`, `limit`

### POST /scope/decide

```json
{
  "answers": {
    "federal_data": "Yes",
    "category": "General SaaS",
    "impact": "Significant"
  },
  "persona": "csp-engineer"
}
```

### POST /timeline/plan

```json
{
  "cert_type": "20x",
  "path": "Program",
  "class": "B",
  "team_engineers": 2
}
```

### POST /gap/analyze

Multipart: `file` (CSV of controls) + `profile` JSON string.

Or JSON body: `{ "controls": ["AC-02", "SI-02"], "cert_class": "B" }`

### POST /query

```json
{ "query": "What does VDR-CSO-DET require?", "persona": "csp-engineer" }
```

### GET /audits/{query_id}

Retrieve encrypted audit record (org-scoped).

### Admin (requires `X-Admin-Key` header)

- `POST /admin/retry-sync`
- `GET /admin/sync-history`

### Enterprise (Phase 2)

- `POST /enterprise/assessment/plan`
- `POST /enterprise/benchmark`
- `POST /enterprise/dashboard`

### Marketplace (Phase 3)

- `POST /marketplace/sync`
- `GET /marketplace/assessors?category=`
- `GET /marketplace/landscape?service_model=SaaS`
