"""Tier-based licensing and feature gating."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Optional


class Tier(str, Enum):
    COMMUNITY = "community"
    STARTUP = "startup"
    PROFESSIONAL = "professional"
    ENTERPRISE = "enterprise"


class Feature(str, Enum):
    RULES_LOOKUP = "rules_lookup"
    SCOPE_DECISION = "scope_decision"
    GAP_ANALYZER = "gap_analyzer"
    TIMELINE_PLANNER = "timeline_planner"
    BENCHMARKING = "benchmarking"
    ASSESSMENT_PLANNER = "assessment_planner"
    ADVANCED_EXPORT = "advanced_export"
    RBAC = "rbac"
    SSO = "sso"
    NATURAL_LANGUAGE = "natural_language"


TIER_FEATURES: dict[Tier, set[Feature]] = {
    Tier.COMMUNITY: {
        Feature.RULES_LOOKUP,
        Feature.SCOPE_DECISION,
        Feature.NATURAL_LANGUAGE,
    },
    Tier.STARTUP: {
        Feature.RULES_LOOKUP,
        Feature.SCOPE_DECISION,
        Feature.TIMELINE_PLANNER,
        Feature.NATURAL_LANGUAGE,
    },
    Tier.PROFESSIONAL: {
        Feature.RULES_LOOKUP,
        Feature.SCOPE_DECISION,
        Feature.TIMELINE_PLANNER,
        Feature.GAP_ANALYZER,
        Feature.BENCHMARKING,
        Feature.ASSESSMENT_PLANNER,
        Feature.ADVANCED_EXPORT,
        Feature.NATURAL_LANGUAGE,
    },
    Tier.ENTERPRISE: set(Feature),
}

TIER_QUOTAS: dict[Tier, Optional[int]] = {
    Tier.COMMUNITY: 10,
    Tier.STARTUP: 500,
    Tier.PROFESSIONAL: 5000,
    Tier.ENTERPRISE: None,
}

FEATURE_MIN_TIER: dict[Feature, Tier] = {
    Feature.RULES_LOOKUP: Tier.COMMUNITY,
    Feature.SCOPE_DECISION: Tier.COMMUNITY,
    Feature.NATURAL_LANGUAGE: Tier.COMMUNITY,
    Feature.TIMELINE_PLANNER: Tier.STARTUP,
    Feature.GAP_ANALYZER: Tier.PROFESSIONAL,
    Feature.BENCHMARKING: Tier.PROFESSIONAL,
    Feature.ASSESSMENT_PLANNER: Tier.PROFESSIONAL,
    Feature.ADVANCED_EXPORT: Tier.PROFESSIONAL,
    Feature.RBAC: Tier.ENTERPRISE,
    Feature.SSO: Tier.ENTERPRISE,
}


@dataclass
class UserContext:
    user_id: Optional[str] = None
    org_id: Optional[str] = None
    email: Optional[str] = None
    tier: Tier = Tier.COMMUNITY


class LicenseManager:
    """Enforce tier limits before returning responses."""

    def __init__(self, enforce: bool = False) -> None:
        self.enforce = enforce

    def check_entitlement(self, feature: Feature, user: UserContext) -> bool:
        if not self.enforce:
            return True
        allowed = TIER_FEATURES.get(user.tier, set())
        return feature in allowed

    def required_tier(self, feature: Feature) -> Tier:
        return FEATURE_MIN_TIER.get(feature, Tier.ENTERPRISE)

    def get_quota(self, tier: Tier) -> Optional[int]:
        return TIER_QUOTAS.get(tier)

    def enforce_rate_limit(self, user: UserContext, daily_count: int) -> bool:
        if not self.enforce:
            return True
        quota = self.get_quota(user.tier)
        if quota is None:
            return True
        return daily_count < quota
