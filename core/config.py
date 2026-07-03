"""Application configuration from environment variables."""

from functools import lru_cache
from pathlib import Path
from typing import Optional

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    """Central configuration loaded from environment."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_env: str = "development"
    app_host: str = "0.0.0.0"
    app_port: int = 8000
    log_level: str = "INFO"
    base_url: str = "http://localhost:8000"

    database_url: str = "postgresql+asyncpg://fedramp:fedramp@localhost:5432/fedramp_advisor"
    redis_url: str = "redis://localhost:6379/0"
    celery_broker_url: str = "redis://localhost:6379/1"
    celery_result_backend: str = "redis://localhost:6379/2"

    github_rules_repo: str = "FedRAMP/rules"
    github_rules_branch: str = "main"
    github_rules_path: str = "fedramp-consolidated-rules.json"
    github_schema_path: str = "schemas/fedramp-consolidated-rules.schema.json"
    github_webhook_secret: str = ""
    sync_interval_hours: int = 6

    s3_endpoint_url: Optional[str] = "http://localhost:9000"
    s3_access_key: str = "minioadmin"
    s3_secret_key: str = "minioadmin"
    s3_bucket: str = "fedramp-rules"
    s3_region: str = "us-east-1"

    rules_cache_path: Path = Field(default=Path("/tmp/fedramp-consolidated-rules.json"))
    schema_cache_path: Path = Field(
        default=PROJECT_ROOT / "data_files/schemas/fedramp-consolidated-rules.schema.json"
    )
    rules_fresh_max_hours: float = 168.0

    auth_required: bool = False
    auth0_domain: str = ""
    auth0_audience: str = ""
    auth0_algorithms: str = "RS256"

    enforce_licensing: bool = False
    default_org_tier: str = "community"
    enable_benchmarking: bool = False
    enable_assessment_planner: bool = False
    upgrade_url: str = "https://advisor.fedramp.ai/billing/upgrade"

    anthropic_api_key: str = ""
    openai_api_key: str = ""
    llm_primary_model: str = "claude-sonnet-4-20250514"
    llm_fallback_model: str = "gpt-4"
    llm_max_calls_per_min: int = 5
    llm_monthly_alert_usd: float = 100.0

    audit_encryption_key: str = ""

    pagerduty_routing_key: str = ""
    slack_bot_token: str = ""
    slack_signing_secret: str = ""
    slack_advisor_channel: str = "fedramp-updates"

    admin_api_key: str = ""

    @property
    def github_raw_base(self) -> str:
        return f"https://raw.githubusercontent.com/{self.github_rules_repo}/{self.github_rules_branch}"


@lru_cache
def get_settings() -> Settings:
    return Settings()
