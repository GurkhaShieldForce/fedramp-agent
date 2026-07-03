"""Build and maintain queryable in-memory + Redis indexes."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from core.logger import get_logger
from data.cache import cache_set, flush_query_cache
from data.models import (
    ControlMapping,
    FrdDefinition,
    FrrRule,
    KsiIndicator,
    RuleRelationship,
    RulesVersion,
)

logger = get_logger(__name__)


@dataclass
class RuleIndexes:
    frr_index: dict[str, dict] = field(default_factory=dict)
    frd_index: dict[str, dict] = field(default_factory=dict)
    ksi_index: dict[str, dict] = field(default_factory=dict)
    control_map: dict[str, dict] = field(default_factory=dict)
    relationship_graph: dict[str, list[str]] = field(default_factory=dict)
    rules_version: str = ""
    commit_sha: str = ""
    ingested_at: Optional[str] = None


_indexes: Optional[RuleIndexes] = None


def get_indexes() -> RuleIndexes:
    global _indexes
    if _indexes is None:
        _indexes = RuleIndexes()
    return _indexes


def set_indexes(indexes: RuleIndexes) -> None:
    global _indexes
    _indexes = indexes


class IndexBuilder:
    """Rebuild indexes from PostgreSQL."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def rebuild(self, version: Optional[RulesVersion] = None) -> RuleIndexes:
        if version is None:
            result = await self.session.execute(
                select(RulesVersion).where(RulesVersion.is_active.is_(True)).limit(1)
            )
            version = result.scalar_one_or_none()
            if not version:
                logger.warning("No active rules version; empty indexes")
                return RuleIndexes()

        version_id = version.id
        indexes = RuleIndexes(
            rules_version=version.semver,
            commit_sha=version.commit_sha,
            ingested_at=version.ingested_at.isoformat() if version.ingested_at else None,
        )

        rules_result = await self.session.execute(
            select(FrrRule).where(FrrRule.version_id == version_id, FrrRule.deprecated.is_(False))
        )
        for rule in rules_result.scalars():
            indexes.frr_index[rule.rule_id] = {
                "id": rule.rule_id,
                "process": rule.process,
                "subset": rule.subset,
                "name": rule.name,
                "statement": rule.statement,
                "force": rule.force,
                "affects": rule.affects or [],
                "applies_to": rule.applies_to or {},
                "effective_dates": rule.effective_dates or {},
                "controls": rule.controls or [],
                "ksi_indicators": rule.ksi_indicators or [],
                "artifacts": rule.artifacts or {},
                "related_rules": rule.related_rules or [],
                "references": rule.references or [],
                "extra": rule.extra or {},
                "deprecated": rule.deprecated,
            }

        frd_result = await self.session.execute(
            select(FrdDefinition).where(FrdDefinition.version_id == version_id)
        )
        for defn in frd_result.scalars():
            indexes.frd_index[defn.term_id] = {
                "id": defn.term_id,
                "term": defn.term,
                "definition": defn.definition,
                "aliases": defn.aliases or [],
                "tags": defn.tags or [],
                "references": defn.references or {},
            }

        ksi_result = await self.session.execute(
            select(KsiIndicator).where(KsiIndicator.version_id == version_id)
        )
        for ksi in ksi_result.scalars():
            indexes.ksi_index[ksi.indicator_id] = {
                "id": ksi.indicator_id,
                "theme_id": ksi.theme_id,
                "theme_name": ksi.theme_name,
                "name": ksi.name,
                "statement": ksi.statement,
                "controls": ksi.controls or [],
                "class_variants": ksi.class_variants or {},
            }

        ctrl_result = await self.session.execute(
            select(ControlMapping).where(ControlMapping.version_id == version_id)
        )
        for cm in ctrl_result.scalars():
            indexes.control_map[cm.nist_control_id] = {
                "nist_control_id": cm.nist_control_id,
                "rule_ids": cm.rule_ids or [],
                "ksi_ids": cm.ksi_ids or [],
            }

        rel_result = await self.session.execute(
            select(RuleRelationship).where(RuleRelationship.version_id == version_id)
        )
        for rel in rel_result.scalars():
            indexes.relationship_graph.setdefault(rel.source_id, []).append(rel.target_id)

        set_indexes(indexes)
        await cache_set("indexes:meta", {
            "rules_version": indexes.rules_version,
            "commit_sha": indexes.commit_sha,
            "rule_count": len(indexes.frr_index),
        }, ttl=86400)
        await flush_query_cache()
        logger.info(
            "Indexes rebuilt: %d FRR, %d FRD, %d KSI, version %s",
            len(indexes.frr_index),
            len(indexes.frd_index),
            len(indexes.ksi_index),
            indexes.rules_version,
        )
        return indexes

    async def rebuild_from_version_id(self, version_id: str) -> RuleIndexes:
        result = await self.session.execute(
            select(RulesVersion).where(RulesVersion.id == version_id)
        )
        version = result.scalar_one_or_none()
        if not version:
            raise ValueError(f"Version {version_id} not found")
        return await self.rebuild(version)
