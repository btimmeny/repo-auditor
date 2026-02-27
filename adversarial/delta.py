"""Delta engine — compares audit results across models to find agreements and disagreements."""

from __future__ import annotations

import logging
from difflib import SequenceMatcher

from models import (
    AuditCategory,
    DeltaReport,
    Finding,
    FindingAlignment,
    ModelAuditResult,
    Severity,
)

logger = logging.getLogger(__name__)

# Severity ordering for comparison
SEVERITY_ORDER = {
    Severity.CRITICAL: 5,
    Severity.HIGH: 4,
    Severity.MEDIUM: 3,
    Severity.LOW: 2,
    Severity.INFO: 1,
}


def _similarity(a: str, b: str) -> float:
    """Compute string similarity ratio (0-1)."""
    return SequenceMatcher(None, a.lower(), b.lower()).ratio()


def _max_severity(severities: list[Severity]) -> Severity:
    """Return the highest severity from a list."""
    if not severities:
        return Severity.INFO
    return max(severities, key=lambda s: SEVERITY_ORDER.get(s, 0))


class DeltaEngine:
    """Compare audit results from multiple models and produce delta reports."""

    def __init__(self, similarity_threshold: float = 0.55):
        self.similarity_threshold = similarity_threshold

    def compare(
        self,
        category: AuditCategory,
        repo_path: str,
        model_results: list[ModelAuditResult],
    ) -> DeltaReport:
        """Compare results from N models for a single audit category.

        Aligns findings across models by title/description similarity,
        then produces consensus findings, unique findings, and score deltas.
        """
        models_used = [f"{r.provider}/{r.model_name}" for r in model_results]

        report = DeltaReport(
            category=category,
            repo_path=repo_path,
            models_used=models_used,
        )

        # Collect scores
        for r in model_results:
            key = f"{r.provider}/{r.model_name}"
            report.scores_by_model[key] = r.score
            report.total_findings_by_model[key] = len(r.findings)

        scores = list(report.scores_by_model.values())
        if scores:
            report.score_spread = max(scores) - min(scores)
            report.average_score = sum(scores) / len(scores)

        # Build a pool of all findings tagged by model
        tagged: list[tuple[str, Finding]] = []
        for r in model_results:
            model_key = f"{r.provider}/{r.model_name}"
            for f in r.findings:
                tagged.append((model_key, f))

        if not tagged:
            report.consensus_rate = 1.0
            return report

        # Greedy alignment: match findings across models by similarity
        aligned_groups: list[list[tuple[str, Finding]]] = []
        used: set[int] = set()

        for i, (model_a, finding_a) in enumerate(tagged):
            if i in used:
                continue

            group = [(model_a, finding_a)]
            used.add(i)

            for j, (model_b, finding_b) in enumerate(tagged):
                if j in used:
                    continue
                if model_b == model_a:
                    continue  # don't align within the same model

                # Compare by title + description
                title_sim = _similarity(finding_a.title, finding_b.title)
                desc_sim = _similarity(
                    finding_a.description[:200], finding_b.description[:200]
                )
                combined = 0.6 * title_sim + 0.4 * desc_sim

                if combined >= self.similarity_threshold:
                    group.append((model_b, finding_b))
                    used.add(j)

            aligned_groups.append(group)

        # Categorize into consensus vs unique
        for group in aligned_groups:
            models_in_group = [m for m, _ in group]
            unique_models = set(models_in_group)

            if len(unique_models) >= 2:
                # Consensus finding
                alignment = FindingAlignment(
                    canonical_title=group[0][1].title,
                    flagged_by=list(unique_models),
                    consensus_count=len(unique_models),
                )
                for model_key, finding in group:
                    alignment.severity_by_model[model_key] = finding.severity
                    alignment.descriptions[model_key] = finding.description
                    alignment.recommendations[model_key] = finding.recommendation

                alignment.max_severity = _max_severity(
                    list(alignment.severity_by_model.values())
                )
                report.consensus_findings.append(alignment)
            else:
                # Unique finding (only one model caught it)
                model_key = group[0][0]
                if model_key not in report.unique_findings:
                    report.unique_findings[model_key] = []
                report.unique_findings[model_key].append(group[0][1])

        # Compute consensus rate
        total_groups = len(aligned_groups)
        consensus_groups = len(report.consensus_findings)
        report.consensus_rate = (
            consensus_groups / total_groups if total_groups > 0 else 0.0
        )

        # Sort consensus findings by severity (critical first)
        report.consensus_findings.sort(
            key=lambda a: SEVERITY_ORDER.get(a.max_severity, 0), reverse=True
        )

        logger.info(
            "Delta for %s/%s: %d consensus, %d unique, spread=%.1f, consensus_rate=%.0f%%",
            repo_path,
            category.value,
            len(report.consensus_findings),
            sum(len(v) for v in report.unique_findings.values()),
            report.score_spread,
            report.consensus_rate * 100,
        )

        return report

    def compare_all(
        self,
        repo_path: str,
        all_results: dict[str, list[ModelAuditResult]],
    ) -> dict[str, DeltaReport]:
        """Compare results for all audit categories."""
        deltas: dict[str, DeltaReport] = {}
        for category_str, model_results in all_results.items():
            category = AuditCategory(category_str)
            deltas[category_str] = self.compare(category, repo_path, model_results)
        return deltas
