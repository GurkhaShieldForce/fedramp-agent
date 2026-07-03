"""Multi-client advisor dashboard data."""

from __future__ import annotations

from engine.schemas import AdvisorResponse


class AdvisorDashboard:
    """Track multiple CSP clients for advisory firms."""

    def client_summary(self, clients: list[dict], persona: str = "advisor") -> AdvisorResponse:
        return AdvisorResponse(
            persona=persona,
            confidence="HIGH",
            answer=f"Managing {len(clients)} CSP clients.",
            data={
                "clients": clients,
                "total": len(clients),
                "by_status": self._group_by_status(clients),
            },
        )

    def _group_by_status(self, clients: list[dict]) -> dict:
        groups: dict[str, int] = {}
        for c in clients:
            status = c.get("status", "unknown")
            groups[status] = groups.get(status, 0) + 1
        return groups
