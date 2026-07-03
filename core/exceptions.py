"""Custom exceptions for the FedRAMP Advisor Agent."""


class AdvisorError(Exception):
    """Base exception."""


class StartupError(AdvisorError):
    """Raised when the service cannot start (e.g., no rules data)."""


class SchemaValidationError(AdvisorError):
    """Rules JSON failed schema validation."""


class SmokeTestFailureError(AdvisorError):
    """Smoke tests failed during sync."""

    def __init__(self, result: "SmokeTestResult") -> None:
        self.result = result
        super().__init__(
            f"Smoke tests failed: {result.passed}/{result.total} passed"
        )


class RuleNotFoundError(AdvisorError):
    """Requested rule ID does not exist."""


class HallucinationError(AdvisorError):
    """LLM cited invalid rule IDs."""


class FeatureNotAvailableError(AdvisorError):
    """User tier does not include this feature."""

    def __init__(self, feature: str, your_tier: str, required_tier: str) -> None:
        self.feature = feature
        self.your_tier = your_tier
        self.required_tier = required_tier
        super().__init__(f"Feature {feature} requires {required_tier} tier")


class RateLimitExceededError(AdvisorError):
    """Daily query quota exceeded."""
