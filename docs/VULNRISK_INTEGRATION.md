# VulnRisk Integration

## Overview

VulnRisk consumes the FedRAMP Advisor Agent via REST API. Auth0 JWT tokens are passed from the VulnRisk frontend to the advisor API.

## Environment Variables (VulnRisk)

```
VITE_ADVISOR_API_URL=http://localhost:8000/api/v1
VITE_ADVISOR_ENABLED=true
```

## Frontend Routes

| Route | Component | API |
|-------|-----------|-----|
| `/advisor/rules` | `RuleLookup` | `GET /rules/{id}` |
| `/advisor/scope` | `ScopeDecisionTree` | `POST /scope/decide` |
| `/advisor/gap` | `GapAnalysis` | `POST /gap/analyze` |
| `/advisor/timeline` | `TimelinePlanner` | `POST /timeline/plan` |
| `/advisor/chat` | `AdvisorChat` | `POST /query` |

Reference implementation in `frontend/src/` (copy to VulnRisk repo).

## useAdvisor Hook

See `frontend/src/hooks/useAdvisor.ts`.

## Auth

Advisor API validates Auth0 JWT:
- `AUTH0_DOMAIN`, `AUTH0_AUDIENCE` must match VulnRisk
- Set `AUTH_REQUIRED=true` in Phase 1

JWT claims used:
- `sub` → user_id
- `email` → user_email
- `org_id` or `https://vulnrisk.io/org_id` → org_id

## Feature Flag

When `VITE_ADVISOR_ENABLED=false`, hide `/advisor/*` routes in VulnRisk navigation.

## Slack (Phase 1)

Read-only commands:
- `/fedramp-rule VDR-CSO-DET`
- `/fedramp-scope`
- `/fedramp-help`

Configure Slack app Request URL: `https://advisor.example.com/integrations/slack/commands`

## Complementary Features

VulnRisk's existing VDR/CVE assessment (`/api/v1/fedramp`) is separate from the Advisor Agent. Link via navigation only.
