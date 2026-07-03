"""SQLAlchemy models and database session management."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any, AsyncGenerator, Optional
from uuid import uuid4

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    LargeBinary,
    String,
    Text,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

from core.config import get_settings


class Base(DeclarativeBase):
    pass


class Organization(Base):
    __tablename__ = "organizations"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    tier: Mapped[str] = mapped_column(String(32), default="community")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class RulesVersion(Base):
    __tablename__ = "rules_versions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    commit_sha: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    semver: Mapped[str] = mapped_column(String(32), nullable=False)
    ingested_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    is_active: Mapped[bool] = mapped_column(Boolean, default=False, index=True)
    s3_snapshot_key: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    content_hash: Mapped[str] = mapped_column(String(64), nullable=False)

    rules: Mapped[list["FrrRule"]] = relationship(back_populates="version")


class FrrRule(Base):
    __tablename__ = "frr_rules"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    rule_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    version_id: Mapped[str] = mapped_column(ForeignKey("rules_versions.id"), nullable=False)
    process: Mapped[str] = mapped_column(String(16), nullable=False, index=True)
    subset: Mapped[str] = mapped_column(String(32), nullable=False)
    name: Mapped[Optional[str]] = mapped_column(String(512))
    statement: Mapped[Optional[str]] = mapped_column(Text)
    force: Mapped[Optional[str]] = mapped_column(String(16))
    affects: Mapped[Optional[list]] = mapped_column(JSONB, default=list)
    applies_to: Mapped[Optional[dict]] = mapped_column(JSONB, default=dict)
    effective_dates: Mapped[Optional[dict]] = mapped_column(JSONB, default=dict)
    controls: Mapped[Optional[list]] = mapped_column(JSONB, default=list)
    ksi_indicators: Mapped[Optional[list]] = mapped_column(JSONB, default=list)
    artifacts: Mapped[Optional[dict]] = mapped_column(JSONB, default=dict)
    related_rules: Mapped[Optional[list]] = mapped_column(JSONB, default=list)
    references: Mapped[Optional[list]] = mapped_column(JSONB, default=list)
    extra: Mapped[Optional[dict]] = mapped_column(JSONB, default=dict)
    deprecated: Mapped[bool] = mapped_column(Boolean, default=False)
    replacement_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)

    version: Mapped["RulesVersion"] = relationship(back_populates="rules")

    __table_args__ = (Index("ix_frr_rules_version_rule", "version_id", "rule_id", unique=True),)


class FrdDefinition(Base):
    __tablename__ = "frd_definitions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    term_id: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    version_id: Mapped[str] = mapped_column(ForeignKey("rules_versions.id"), nullable=False)
    term: Mapped[str] = mapped_column(String(255), nullable=False)
    definition: Mapped[str] = mapped_column(Text, nullable=False)
    aliases: Mapped[Optional[list]] = mapped_column(JSONB, default=list)
    tags: Mapped[Optional[list]] = mapped_column(JSONB, default=list)
    references: Mapped[Optional[dict]] = mapped_column(JSONB, default=dict)
    extra: Mapped[Optional[dict]] = mapped_column(JSONB, default=dict)

    __table_args__ = (Index("ix_frd_version_term", "version_id", "term_id", unique=True),)


class KsiIndicator(Base):
    __tablename__ = "ksi_indicators"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    indicator_id: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    version_id: Mapped[str] = mapped_column(ForeignKey("rules_versions.id"), nullable=False)
    theme_id: Mapped[str] = mapped_column(String(16), nullable=False, index=True)
    theme_name: Mapped[str] = mapped_column(String(255), nullable=False)
    name: Mapped[str] = mapped_column(String(512), nullable=False)
    statement: Mapped[str] = mapped_column(Text, nullable=False)
    controls: Mapped[Optional[list]] = mapped_column(JSONB, default=list)
    class_variants: Mapped[Optional[dict]] = mapped_column(JSONB, default=dict)
    extra: Mapped[Optional[dict]] = mapped_column(JSONB, default=dict)

    __table_args__ = (
        Index("ix_ksi_version_indicator", "version_id", "indicator_id", unique=True),
    )


class ControlMapping(Base):
    __tablename__ = "control_mappings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    version_id: Mapped[str] = mapped_column(ForeignKey("rules_versions.id"), nullable=False)
    nist_control_id: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    rule_ids: Mapped[list] = mapped_column(JSONB, default=list)
    ksi_ids: Mapped[list] = mapped_column(JSONB, default=list)

    __table_args__ = (
        Index("ix_control_version_nist", "version_id", "nist_control_id", unique=True),
    )


class RuleRelationship(Base):
    __tablename__ = "rule_relationships"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    version_id: Mapped[str] = mapped_column(ForeignKey("rules_versions.id"), nullable=False)
    source_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    target_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    relation_type: Mapped[str] = mapped_column(String(32), default="related")


class AuditQuery(Base):
    __tablename__ = "audit_queries"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    org_id: Mapped[Optional[str]] = mapped_column(String(64), index=True)
    user_id: Mapped[Optional[str]] = mapped_column(String(64))
    user_email: Mapped[Optional[str]] = mapped_column(String(255))
    persona: Mapped[str] = mapped_column(String(64), default="csp-engineer")
    source: Mapped[str] = mapped_column(String(32), default="api")
    rules_version: Mapped[str] = mapped_column(String(32))
    request_encrypted: Mapped[bytes] = mapped_column(LargeBinary, nullable=False)
    response_encrypted: Mapped[bytes] = mapped_column(LargeBinary, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    retention_until: Mapped[datetime] = mapped_column(DateTime(timezone=True))

    @staticmethod
    def default_retention() -> datetime:
        return datetime.now(timezone.utc) + timedelta(days=7 * 365)


class SyncRun(Base):
    __tablename__ = "sync_runs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    commit_sha: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    delta_summary: Mapped[Optional[dict]] = mapped_column(JSONB, default=dict)
    smoke_passed: Mapped[Optional[int]] = mapped_column(Integer)
    smoke_failed_ids: Mapped[Optional[list]] = mapped_column(JSONB, default=list)
    smoke_errors: Mapped[Optional[list]] = mapped_column(JSONB, default=list)
    duration_ms: Mapped[Optional[int]] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class LlmUsage(Base):
    __tablename__ = "llm_usage"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    org_id: Mapped[Optional[str]] = mapped_column(String(64), index=True)
    query_id: Mapped[Optional[str]] = mapped_column(String(36))
    model: Mapped[str] = mapped_column(String(64))
    tokens_in: Mapped[int] = mapped_column(Integer, default=0)
    tokens_out: Mapped[int] = mapped_column(Integer, default=0)
    cost_usd: Mapped[float] = mapped_column(Float, default=0.0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class MarketplaceVersion(Base):
    __tablename__ = "marketplace_versions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    commit_sha: Mapped[str] = mapped_column(String(64), nullable=False)
    ingested_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    is_active: Mapped[bool] = mapped_column(Boolean, default=False)
    products_count: Mapped[int] = mapped_column(Integer, default=0)
    assessors_count: Mapped[int] = mapped_column(Integer, default=0)


class MarketplaceProduct(Base):
    __tablename__ = "marketplace_products"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    version_id: Mapped[str] = mapped_column(ForeignKey("marketplace_versions.id"))
    product_id: Mapped[str] = mapped_column(String(64), index=True)
    name: Mapped[str] = mapped_column(String(512))
    service_model: Mapped[Optional[str]] = mapped_column(String(64))
    certification_class: Mapped[Optional[str]] = mapped_column(String(8))
    extra: Mapped[Optional[dict]] = mapped_column(JSONB, default=dict)


class MarketplaceAssessor(Base):
    __tablename__ = "marketplace_assessors"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    version_id: Mapped[str] = mapped_column(ForeignKey("marketplace_versions.id"))
    assessor_id: Mapped[str] = mapped_column(String(64), index=True)
    name: Mapped[str] = mapped_column(String(512))
    specializations: Mapped[Optional[list]] = mapped_column(JSONB, default=list)
    extra: Mapped[Optional[dict]] = mapped_column(JSONB, default=dict)


_engine = None
_session_factory: Optional[async_sessionmaker[AsyncSession]] = None


def get_engine():
    global _engine
    if _engine is None:
        settings = get_settings()
        _engine = create_async_engine(settings.database_url, echo=settings.app_env == "development")
    return _engine


def get_session_factory() -> async_sessionmaker[AsyncSession]:
    global _session_factory
    if _session_factory is None:
        _session_factory = async_sessionmaker(get_engine(), expire_on_commit=False)
    return _session_factory


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    factory = get_session_factory()
    async with factory() as session:
        yield session


async def init_db() -> None:
    engine = get_engine()
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
