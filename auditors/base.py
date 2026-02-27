"""Base auditor class — defines the interface all audit types implement."""

from __future__ import annotations

import json
import logging
from abc import ABC, abstractmethod

from models import AuditCategory, Finding, ModelAuditResult, Severity

logger = logging.getLogger(__name__)


class BaseAuditor(ABC):
    """Abstract base for all audit types.

    Each subclass defines:
      - category: which AuditCategory it covers
      - system_prompt(): the system prompt for the LLM
      - user_prompt(context): the user prompt given repo context
    """

    category: AuditCategory

    @abstractmethod
    def system_prompt(self) -> str:
        """Return the system prompt for this audit type."""
        ...

    @abstractmethod
    def user_prompt(self, tree: str, file_summary: str, repo_path: str) -> str:
        """Return the user prompt for this audit type given repo context."""
        ...

    def parse_response(self, raw: str, model_name: str, provider: str) -> ModelAuditResult:
        """Parse an LLM response into a structured ModelAuditResult.

        Expected JSON format from the LLM:
        {
          "score": 7.5,
          "summary": "...",
          "findings": [
            {
              "title": "...",
              "description": "...",
              "severity": "high",
              "file_path": "src/app.py",
              "line_range": "10-25",
              "recommendation": "...",
              "confidence": 0.9,
              "references": ["CWE-79", "OWASP A7"]
            }
          ]
        }
        """
        result = ModelAuditResult(
            model_name=model_name,
            provider=provider,
            category=self.category,
            raw_response=raw,
        )

        try:
            # Try to extract JSON from the response (handle markdown fences)
            text = raw.strip()
            if "```json" in text:
                text = text.split("```json", 1)[1].split("```", 1)[0]
            elif "```" in text:
                text = text.split("```", 1)[1].split("```", 1)[0]

            data = json.loads(text)

            result.score = float(data.get("score", 0.0))
            result.summary = data.get("summary", "")

            for f in data.get("findings", []):
                try:
                    finding = Finding(
                        title=f.get("title", "Untitled"),
                        description=f.get("description", ""),
                        severity=Severity(f.get("severity", "info").lower()),
                        category=self.category,
                        file_path=f.get("file_path"),
                        line_range=f.get("line_range"),
                        recommendation=f.get("recommendation", ""),
                        confidence=float(f.get("confidence", 0.5)),
                        references=f.get("references", []),
                    )
                    result.findings.append(finding)
                except Exception as e:
                    logger.warning("Failed to parse finding from %s: %s", model_name, e)

        except (json.JSONDecodeError, KeyError, IndexError) as e:
            logger.warning(
                "Failed to parse JSON from %s (%s): %s — treating as summary only",
                model_name, provider, e,
            )
            result.summary = raw[:2000]
            result.score = 0.0

        return result
