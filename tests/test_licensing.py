"""Licensing tests."""

from core.licensing import Feature, LicenseManager, Tier, UserContext


def test_community_features_when_not_enforced():
    mgr = LicenseManager(enforce=False)
    user = UserContext(tier=Tier.COMMUNITY)
    assert mgr.check_entitlement(Feature.GAP_ANALYZER, user)


def test_community_blocked_when_enforced():
    mgr = LicenseManager(enforce=True)
    user = UserContext(tier=Tier.COMMUNITY)
    assert not mgr.check_entitlement(Feature.GAP_ANALYZER, user)
    assert mgr.check_entitlement(Feature.RULES_LOOKUP, user)


def test_enterprise_all_features():
    mgr = LicenseManager(enforce=True)
    user = UserContext(tier=Tier.ENTERPRISE)
    for f in Feature:
        assert mgr.check_entitlement(f, user)
