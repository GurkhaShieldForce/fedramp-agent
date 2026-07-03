"""LLM integration with Claude primary and OpenAI fallback."""

from __future__ import annotations

from typing import Any, Optional

from sqlalchemy.ext.asyncio import AsyncSession

from core.config import get_settings
from core.logger import get_logger
from data.models import LlmUsage
from engine.hallucination_guard import HallucinationGuard
from engine.rules_engine import RulesEngine
from engine.schemas import AdvisorResponse

logger = get_logger(__name__)

COST_PER_1K = {
    "claude-sonnet-4-20250514": {"in": 0.003, "out": 0.015},
    "gpt-4": {"in": 0.03, "out": 0.06},
}


class LlmIntegration:
    """Natural language queries with validation."""

    def __init__(self, rules_engine: Optional[RulesEngine] = None) -> None:
        self.settings = get_settings()
        self.rules_engine = rules_engine or RulesEngine()
        self.guard = HallucinationGuard(self.rules_engine)

    def classify_intent(self, query: str) -> str:
        q = query.strip().upper()
        ql = query.lower()
        if self.rules_engine.RULE_ID_PATTERN.match(q.split()[-1] if " " in q else q):
            return "rule_lookup"
        for word in q.split():
            if self.rules_engine.rule_exists(word):
                return "rule_lookup"
        if any(kw in ql for kw in ("scope", "in scope", "out of scope", "need fedramp")):
            return "scope"
        if any(kw in ql for kw in ("timeline", "how long", "months to cert")):
            return "timeline"
        if any(kw in ql for kw in ("evidence", "artifact", "checklist", "what do i need")):
            return "evidence"
        return "natural_language"

    def _parse_cert_class(self, query: str) -> str:
        ql = query.lower()
        for cls in ("a", "b", "c", "d"):
            if f"class {cls}" in ql or f"class {cls.upper()}" in query:
                return cls.upper()
        return "B"

    async def answer_query(
        self,
        query: str,
        persona: str = "csp-engineer",
        session: Optional[AsyncSession] = None,
        org_id: Optional[str] = None,
        query_id: Optional[str] = None,
    ) -> AdvisorResponse:
        intent = self.classify_intent(query)
        if intent == "rule_lookup":
            for rid in self.rules_engine.extract_rule_id_candidates(query):
                if self.rules_engine.rule_exists(rid):
                    return self.rules_engine.lookup(rid, persona)
        if intent == "evidence":
            from engine.evidence_generator import EvidenceGenerator
            cert_class = self._parse_cert_class(query)
            process = "VDR" if "vulnerab" in query.lower() else None
            result = EvidenceGenerator().checklist(
                cert_class=cert_class, process=process, persona=persona
            )
            vdr_rules = self.rules_engine.search(keyword="vulnerability", process=process, limit=10)
            checklist = result.data.get("artifact_checklist", [])
            if checklist:
                result.answer = (
                    f"Evidence checklist for Class {cert_class}"
                    + (f" ({process} process)" if process else "")
                    + f": {len(checklist)} rules with required artifacts."
                )
            elif vdr_rules:
                lines = [
                    f"Class {cert_class} vulnerability detection requirements (canonical rules):"
                ]
                for r in vdr_rules[:8]:
                    stmt = (r.get("statement") or r.get("name") or "")[:300]
                    lines.append(f"- {r['id']} ({r.get('force', 'MUST')}): {stmt}")
                result.answer = "\n".join(lines)
                for r in vdr_rules:
                    try:
                        lookup = self.rules_engine.lookup(r["id"], persona)
                        result.evidence.rules.extend(lookup.evidence.rules)
                    except Exception:
                        pass
            else:
                result.answer = (
                    f"No artifact checklist or matching rules found for Class {cert_class}"
                    + (f" / {process}" if process else "")
                    + ". Try GET /api/v1/rules/VDR-CSO-DET."
                )
            result.confidence = "HIGH"
            if vdr_rules:
                result.evidence.rule_ids = [r["id"] for r in vdr_rules]
            return result

        initial = await self._generate_llm_answer(query, persona)
        validated = self.guard.validate_response(initial, persona)

        if session and validated.confidence != "UNKNOWN":
            await self._log_usage(session, org_id, query_id, validated)

        return validated

    async def _generate_llm_answer(self, query: str, persona: str) -> AdvisorResponse:
        prompt = self._build_prompt(query, persona)
        try:
            text, model, tokens_in, tokens_out = await self._call_claude(prompt)
        except Exception as e:
            logger.warning("Claude failed: %s, trying OpenAI", e)
            try:
                text, model, tokens_in, tokens_out = await self._call_openai(prompt)
            except Exception as e2:
                logger.error("All LLM providers failed: %s", e2)
                return AdvisorResponse(
                    persona=persona,
                    confidence="UNKNOWN",
                    answer="I'm unable to process this query right now. Please try a direct rule lookup.",
                    next_steps=["Use GET /api/v1/rules/{id} for deterministic answers"],
                )

        resp = AdvisorResponse(
            rules_version=self.rules_engine.indexes.rules_version,
            persona=persona,
            confidence="MEDIUM",
            answer=text,
        )
        resp.data = {"model": model, "tokens_in": tokens_in, "tokens_out": tokens_out}
        return resp

    def _build_prompt(self, query: str, persona: str) -> str:
        context_rules = self.rules_engine.search(
            keyword=query.split()[0] if query else "", limit=8
        )
        if not context_rules:
            context_rules = self.rules_engine.search(keyword="provider", limit=5)
        rule_context = "\n".join(
            f"- {r['id']}: {r.get('statement', r.get('name', ''))[:200]}"
            for r in context_rules[:8]
        )
        return f"""You are the FedRAMP Advisor Agent for a {persona} user.
Answer ONLY using the FedRAMP Consolidated Rules below. Cite exact rule IDs from this list only.
Format: PROCESS-SUBSET-ID (e.g. VDR-CSO-DET, CDS-CSO-PUB). NEVER invent IDs like VDR-B-DET.
FedRAMP 2026 uses certification Classes A/B/C/D — there is no "Class B rule ID prefix".
If uncertain, say you cannot verify and do not invent rules.

Rules version: {self.rules_engine.indexes.rules_version}

Canonical rules (cite ONLY these IDs):
{rule_context}

User question: {query}
"""

    async def _call_claude(self, prompt: str) -> tuple[str, str, int, int]:
        if not self.settings.anthropic_api_key:
            raise RuntimeError("No Anthropic API key")
        import anthropic

        client = anthropic.AsyncAnthropic(api_key=self.settings.anthropic_api_key)
        model = self.settings.llm_primary_model
        msg = await client.messages.create(
            model=model,
            max_tokens=2048,
            messages=[{"role": "user", "content": prompt}],
        )
        text = msg.content[0].text if msg.content else ""
        return text, model, msg.usage.input_tokens, msg.usage.output_tokens

    async def _call_openai(self, prompt: str) -> tuple[str, str, int, int]:
        if not self.settings.openai_api_key:
            raise RuntimeError("No OpenAI API key")
        from openai import AsyncOpenAI

        client = AsyncOpenAI(api_key=self.settings.openai_api_key)
        model = self.settings.llm_fallback_model
        resp = await client.chat.completions.create(
            model=model,
            messages=[{"role": "user", "content": prompt}],
            max_tokens=2048,
        )
        text = resp.choices[0].message.content or ""
        return text, model, resp.usage.prompt_tokens if resp.usage else 0, resp.usage.completion_tokens if resp.usage else 0

    async def _log_usage(
        self,
        session: AsyncSession,
        org_id: Optional[str],
        query_id: Optional[str],
        response: AdvisorResponse,
    ) -> None:
        data = response.data or {}
        model = data.get("model", "unknown")
        tokens_in = data.get("tokens_in", 0)
        tokens_out = data.get("tokens_out", 0)
        rates = COST_PER_1K.get(model, {"in": 0.01, "out": 0.03})
        cost = (tokens_in / 1000 * rates["in"]) + (tokens_out / 1000 * rates["out"])
        usage = LlmUsage(
            org_id=org_id,
            query_id=query_id or response.id,
            model=model,
            tokens_in=tokens_in,
            tokens_out=tokens_out,
            cost_usd=cost,
        )
        session.add(usage)
        await session.commit()
