"""Adversarial runner — executes the same audit across multiple LLM models."""

from __future__ import annotations

import asyncio
import logging
import time

from auditors.base import BaseAuditor
from llm_client import LLMResponse, call_all_models, get_available_models
from models import AuditCategory, ModelAuditResult

logger = logging.getLogger(__name__)


class AdversarialRunner:
    """Run a single audit type against N models and collect structured results."""

    def __init__(self, models: list[dict[str, str]] | None = None):
        self.models = models or get_available_models()
        if len(self.models) < 2:
            logger.warning(
                "Only %d model(s) configured — adversarial comparison requires 2+. "
                "Set additional API keys (OPENAI_API_KEY, ANTHROPIC_API_KEY, GOOGLE_API_KEY).",
                len(self.models),
            )

    async def run_audit(
        self,
        auditor: BaseAuditor,
        tree: str,
        file_summary: str,
        repo_path: str,
    ) -> list[ModelAuditResult]:
        """Run a single audit category across all configured models.

        Returns one ModelAuditResult per model.
        """
        system = auditor.system_prompt()
        user = auditor.user_prompt(tree, file_summary, repo_path)

        logger.info(
            "Running %s audit across %d models for %s",
            auditor.category.value,
            len(self.models),
            repo_path,
        )

        # Fire all models in parallel
        responses: list[LLMResponse] = await call_all_models(
            system=system,
            user=user,
            temperature=0.2,
            max_tokens=8192,
            models=self.models,
        )

        # Parse each response into structured results
        results: list[ModelAuditResult] = []
        for resp in responses:
            result = auditor.parse_response(
                raw=resp.content,
                model_name=resp.model,
                provider=resp.provider,
            )
            result.duration_sec = resp.duration_sec
            if resp.error:
                result.error = resp.error
            results.append(result)

            logger.info(
                "  %s/%s: score=%.1f, findings=%d, duration=%.1fs%s",
                resp.provider,
                resp.model,
                result.score,
                len(result.findings),
                resp.duration_sec,
                f" ERROR: {resp.error}" if resp.error else "",
            )

        return results

    async def run_all_audits(
        self,
        auditors: list[BaseAuditor],
        tree: str,
        file_summary: str,
        repo_path: str,
    ) -> dict[str, list[ModelAuditResult]]:
        """Run all audit categories across all models.

        Returns a dict keyed by category name → list of ModelAuditResult.
        """
        results: dict[str, list[ModelAuditResult]] = {}

        for auditor in auditors:
            category = auditor.category.value
            start = time.monotonic()
            results[category] = await self.run_audit(
                auditor, tree, file_summary, repo_path,
            )
            elapsed = time.monotonic() - start
            logger.info(
                "Completed %s audit in %.1fs (%d models)",
                category, elapsed, len(results[category]),
            )

        return results
