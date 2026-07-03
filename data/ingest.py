"""GitHub ingestion, schema validation, delta detection, and S3 archival."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

import httpx
import jsonschema
from sqlalchemy import delete, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from core.config import Settings, get_settings
from core.exceptions import SchemaValidationError, StartupError
from core.logger import get_logger
from data.models import (
    ControlMapping,
    FrdDefinition,
    FrrRule,
    KsiIndicator,
    RuleRelationship,
    RulesVersion,
    SyncRun,
)

logger = get_logger(__name__)

RULE_FIELDS = {
    "name", "statement", "force", "affects", "artifacts", "related",
    "controls", "terms", "updated", "effective", "applies_to", "schema",
    "notes", "note", "danger", "timeframe", "pain_timeframes",
    "notification_requirements", "following_information", "references",
}


@dataclass
class Delta:
    added: list[str] = field(default_factory=list)
    modified: list[str] = field(default_factory=list)
    removed: list[str] = field(default_factory=list)

    def summary(self) -> dict[str, int]:
        return {
            "added": len(self.added),
            "modified": len(self.modified),
            "removed": len(self.removed),
        }


@dataclass
class IngestResult:
    version_id: str
    commit_sha: str
    semver: str
    delta: Delta
    rules_count: int


def _content_hash(content: dict) -> str:
    raw = json.dumps(content, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(raw.encode()).hexdigest()


def _is_rule_object(obj: Any) -> bool:
    return isinstance(obj, dict) and ("statement" in obj or "force" in obj) and "name" in obj


def _iter_frr_rules(frr_section: dict) -> list[tuple[str, str, str, dict]]:
    """Yield (rule_id, process, subset, rule_data) from nested FRR structure."""
    results: list[tuple[str, str, str, dict]] = []
    for process, doc in frr_section.items():
        if not isinstance(doc, dict) or "data" not in doc:
            continue
        for subset, subset_data in doc.get("data", {}).items():
            if not isinstance(subset_data, dict):
                continue
            for key, value in subset_data.items():
                if _is_rule_object(value):
                    rule_id = key if "-" in key else f"{process}-{subset}-{key}".upper()
                    if "-" not in key and len(key) <= 4:
                        rule_id = f"{process}-{subset}-{key}"
                    results.append((rule_id, process, subset, value))
                elif isinstance(value, dict):
                    for nested_id, nested_rule in value.items():
                        if _is_rule_object(nested_rule):
                            rid = nested_id if "-" in nested_id else f"{process}-{subset}-{nested_id}"
                            results.append((rid, process, subset, nested_rule))
    return results


class FedrampRulesSyncEngine:
    """Sync engine for FedRAMP consolidated rules."""

    def __init__(self, settings: Optional[Settings] = None) -> None:
        self.settings = settings or get_settings()
        self._schema: Optional[dict] = None

    def load_schema(self) -> dict:
        if self._schema:
            return self._schema
        path = self.settings.schema_cache_path
        if path.exists():
            self._schema = json.loads(path.read_text())
            return self._schema
        raise FileNotFoundError(f"Schema not found at {path}")

    async def download_from_github(self) -> tuple[dict, str]:
        base = self.settings.github_raw_base
        async with httpx.AsyncClient(timeout=120.0) as client:
            rules_url = f"{base}/{self.settings.github_rules_path}"
            resp = await client.get(rules_url)
            resp.raise_for_status()
            rules = resp.json()
            sha_resp = await client.get(
                f"https://api.github.com/repos/{self.settings.github_rules_repo}"
                f"/commits/{self.settings.github_rules_branch}"
            )
            sha_resp.raise_for_status()
            commit_sha = sha_resp.json()["sha"][:12]
        return rules, commit_sha

    def validate_schema(self, rules_json: dict) -> None:
        schema = self.load_schema()
        try:
            jsonschema.validate(rules_json, schema)
        except jsonschema.ValidationError as e:
            raise SchemaValidationError(str(e.message)) from e

    def save_cache(self, rules_json: dict) -> None:
        path = Path(self.settings.rules_cache_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(rules_json))

    def load_cache(self) -> Optional[dict]:
        path = Path(self.settings.rules_cache_path)
        if path.exists():
            return json.loads(path.read_text())
        return None

    def compute_delta(self, old_rules: dict[str, dict], new_rules: dict[str, dict]) -> Delta:
        old_ids = set(old_rules.keys())
        new_ids = set(new_rules.keys())
        added = sorted(new_ids - old_ids)
        removed = sorted(old_ids - new_ids)
        modified = sorted(
            rid for rid in old_ids & new_ids
            if json.dumps(old_rules[rid], sort_keys=True) != json.dumps(new_rules[rid], sort_keys=True)
        )
        return Delta(added=added, modified=modified, removed=removed)

    def _parse_rules_map(self, rules_json: dict) -> dict[str, dict]:
        parsed: dict[str, dict] = {}
        for rule_id, process, subset, data in _iter_frr_rules(rules_json.get("FRR", {})):
            entry = dict(data)
            entry["_process"] = process
            entry["_subset"] = subset
            parsed[rule_id] = entry
        return parsed

    def _check_referential_integrity(self, rules_map: dict[str, dict], ksi_ids: set[str]) -> list[str]:
        errors: list[str] = []
        all_ids = set(rules_map.keys()) | ksi_ids
        for rule_id, data in rules_map.items():
            for related in data.get("related", []) or []:
                if related not in all_ids:
                    errors.append(f"{rule_id}: related rule {related} not found")
        return errors

    async def archive_to_s3(self, rules_json: dict, commit_sha: str) -> str:
        key = f"rules/{commit_sha}/fedramp-consolidated-rules.json"
        try:
            import boto3
            from botocore.client import Config

            s3 = boto3.client(
                "s3",
                endpoint_url=self.settings.s3_endpoint_url,
                aws_access_key_id=self.settings.s3_access_key,
                aws_secret_access_key=self.settings.s3_secret_key,
                region_name=self.settings.s3_region,
                config=Config(signature_version="s3v4"),
            )
            body = json.dumps(rules_json).encode()
            s3.put_object(Bucket=self.settings.s3_bucket, Key=key, Body=body)
            return key
        except Exception as e:
            logger.warning("S3 archive failed (non-fatal): %s", e)
            return ""

    async def ingest_rules(
        self,
        session: AsyncSession,
        rules_json: dict,
        commit_sha: str,
        *,
        activate: bool = False,
    ) -> IngestResult:
        self.validate_schema(rules_json)
        semver = rules_json.get("info", {}).get("version", datetime.now(timezone.utc).strftime("%Y.%m.%d"))
        content_hash = _content_hash(rules_json)
        rules_map = self._parse_rules_map(rules_json)

        ksi_entries: list[tuple[str, str, str, dict]] = []
        for theme_key, theme in rules_json.get("KSI", {}).items():
            if not isinstance(theme, dict):
                continue
            theme_name = theme.get("name", theme_key)
            for ind_id, ind_data in theme.get("indicators", {}).items():
                if isinstance(ind_data, dict):
                    ksi_entries.append((ind_id, theme_key, theme_name, ind_data))

        ksi_ids = {k[0] for k in ksi_entries}
        integrity_errors = self._check_referential_integrity(rules_map, ksi_ids)
        if integrity_errors:
            logger.warning("Referential integrity warnings: %s", integrity_errors[:5])

        s3_key = await self.archive_to_s3(rules_json, commit_sha)

        version = RulesVersion(
            commit_sha=commit_sha,
            semver=semver,
            is_active=False,
            s3_snapshot_key=s3_key or None,
            content_hash=content_hash,
        )
        session.add(version)
        await session.flush()

        for rule_id, process, subset, data in _iter_frr_rules(rules_json.get("FRR", {})):
            extra = {k: v for k, v in data.items() if k not in RULE_FIELDS and not k.startswith("_")}
            rule = FrrRule(
                rule_id=rule_id,
                version_id=version.id,
                process=process,
                subset=subset,
                name=data.get("name"),
                statement=data.get("statement"),
                force=data.get("force"),
                affects=data.get("affects", []),
                applies_to=data.get("applies_to", {}),
                effective_dates=data.get("effective", {}),
                controls=data.get("controls", []),
                artifacts=data.get("artifacts", {}),
                related_rules=data.get("related", []),
                references=data.get("references", []),
                extra=extra,
            )
            session.add(rule)
            for related in data.get("related", []) or []:
                session.add(
                    RuleRelationship(
                        version_id=version.id,
                        source_id=rule_id,
                        target_id=related,
                        relation_type="related",
                    )
                )

        frd_data = rules_json.get("FRD", {}).get("data", {})
        for container in frd_data.values():
            if not isinstance(container, dict):
                continue
            for term_id, term_data in container.items():
                if isinstance(term_data, dict) and "definition" in term_data:
                    session.add(
                        FrdDefinition(
                            term_id=term_id,
                            version_id=version.id,
                            term=term_data.get("term", term_id),
                            definition=term_data["definition"],
                            aliases=term_data.get("alts", []),
                            tags=[term_data.get("tag")] if term_data.get("tag") else [],
                            references={
                                "url": term_data.get("reference_url"),
                                "name": term_data.get("reference"),
                            },
                            extra={k: v for k, v in term_data.items()
                                   if k not in ("term", "definition", "alts", "tag", "reference", "reference_url")},
                        )
                    )

        control_map: dict[str, dict[str, list]] = {}
        for ind_id, theme_key, theme_name, ind_data in ksi_entries:
            session.add(
                KsiIndicator(
                    indicator_id=ind_id,
                    version_id=version.id,
                    theme_id=theme_key,
                    theme_name=theme_name,
                    name=ind_data.get("name", ind_id),
                    statement=ind_data.get("statement", ""),
                    controls=ind_data.get("controls", []),
                    class_variants=ind_data.get("class_variants", {}),
                    extra={k: v for k, v in ind_data.items()
                           if k not in ("name", "statement", "controls", "class_variants")},
                )
            )
            for ctrl in ind_data.get("controls", []) or []:
                ctrl_norm = ctrl.lower().replace("_", "-")
                if ctrl_norm not in control_map:
                    control_map[ctrl_norm] = {"rule_ids": [], "ksi_ids": []}
                control_map[ctrl_norm]["ksi_ids"].append(ind_id)

        for rule_id, data in rules_map.items():
            for ctrl in data.get("controls", []) or []:
                ctrl_norm = ctrl.lower().replace("_", "-")
                if ctrl_norm not in control_map:
                    control_map[ctrl_norm] = {"rule_ids": [], "ksi_ids": []}
                control_map[ctrl_norm]["rule_ids"].append(rule_id)

        for nist_id, mapping in control_map.items():
            session.add(
                ControlMapping(
                    version_id=version.id,
                    nist_control_id=nist_id,
                    rule_ids=list(set(mapping["rule_ids"])),
                    ksi_ids=list(set(mapping["ksi_ids"])),
                )
            )

        if activate:
            await session.execute(update(RulesVersion).values(is_active=False))
            version.is_active = True

        await session.flush()
        self.save_cache(rules_json)

        return IngestResult(
            version_id=version.id,
            commit_sha=commit_sha,
            semver=semver,
            delta=Delta(added=list(rules_map.keys())),
            rules_count=len(rules_map),
        )

    async def get_active_version(self, session: AsyncSession) -> Optional[RulesVersion]:
        result = await session.execute(
            select(RulesVersion).where(RulesVersion.is_active.is_(True)).limit(1)
        )
        return result.scalar_one_or_none()

    async def bootstrap_or_sync(self, session: AsyncSession) -> Optional[RulesVersion]:
        """
        Startup sequence:
        1. If active version in PG → return it (fast path)
        2. Else try cache → ingest
        3. Else fetch GitHub → ingest
        4. If GitHub fails and PG empty → StartupError
        """
        active = await self.get_active_version(session)
        if active:
            logger.info("Loaded active rules version %s from PostgreSQL", active.semver)
            return active

        rules_json: Optional[dict] = None
        commit_sha = "cached"

        cached = self.load_cache()
        if cached:
            logger.info("Seeding from /tmp cache")
            rules_json = cached
        else:
            try:
                rules_json, commit_sha = await self.download_from_github()
                logger.info("Fetched rules from GitHub commit %s", commit_sha)
            except Exception as e:
                logger.error("GitHub fetch failed: %s", e)
                raise StartupError("Could not load rules from GitHub or cache") from e

        result = await self.ingest_rules(session, rules_json, commit_sha, activate=True)
        await session.commit()
        logger.info("Ingested %d rules, version %s", result.rules_count, result.semver)
        return await self.get_active_version(session)

    async def record_sync_run(
        self,
        session: AsyncSession,
        *,
        commit_sha: str,
        status: str,
        delta: Optional[Delta] = None,
        smoke_passed: Optional[int] = None,
        smoke_failed_ids: Optional[list] = None,
        smoke_errors: Optional[list] = None,
        duration_ms: Optional[int] = None,
    ) -> None:
        run = SyncRun(
            commit_sha=commit_sha,
            status=status,
            delta_summary=delta.summary() if delta else {},
            smoke_passed=smoke_passed,
            smoke_failed_ids=smoke_failed_ids or [],
            smoke_errors=smoke_errors or [],
            duration_ms=duration_ms,
        )
        session.add(run)
        await session.commit()

    async def rollback_to_version(self, session: AsyncSession, version_id: str) -> None:
        await session.execute(update(RulesVersion).values(is_active=False))
        await session.execute(
            update(RulesVersion).where(RulesVersion.id == version_id).values(is_active=True)
        )
        await session.commit()

    async def delete_version_data(self, session: AsyncSession, version_id: str) -> None:
        for model in (RuleRelationship, ControlMapping, KsiIndicator, FrdDefinition, FrrRule):
            await session.execute(delete(model).where(model.version_id == version_id))
        await session.execute(delete(RulesVersion).where(RulesVersion.id == version_id))
