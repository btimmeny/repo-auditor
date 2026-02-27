"""Pipeline orchestrator — scans repos, runs adversarial audits, generates deltas."""

from __future__ import annotations

import logging
import time
from datetime import datetime, timezone

from adversarial import AdversarialRunner, DeltaEngine
from auditors import ALL_AUDITORS, BaseAuditor
from config import Config
from models import AuditCategory, AuditRun, PipelineRun, RunStatus
from scanner import build_file_summary, build_tree_string, scan_repo

logger = logging.getLogger(__name__)


async def run_audit_for_repo(
    repo_path: str,
    categories: list[AuditCategory] | None = None,
    models: list[dict[str, str]] | None = None,
) -> AuditRun:
    """Run all requested audit categories for a single repository.

    1. Scan the repo
    2. For each category, run the audit across all models (adversarial)
    3. Compute delta/comparison reports
    4. Return the completed AuditRun
    """
    audit = AuditRun(repo_path=repo_path, status=RunStatus.RUNNING)
    audit.started_at = datetime.now(timezone.utc)

    cats = categories or list(AuditCategory)

    try:
        # Step 1: Scan
        logger.info("Scanning repo: %s", repo_path)
        scan = scan_repo(repo_path, max_file_size=Config.MAX_FILE_SIZE)
        tree_str = build_tree_string(scan["tree"])
        file_summary = build_file_summary(scan["files"], max_chars=Config.MAX_CONTEXT_CHARS)
        logger.info(
            "Scanned %d files (%d analyzable, %d total lines)",
            scan["total_files"], scan["analyzable_files"], scan["total_lines"],
        )

        # Step 2: Build auditors
        auditors: list[BaseAuditor] = []
        for cat in cats:
            auditor_cls = ALL_AUDITORS.get(cat.value)
            if auditor_cls:
                auditors.append(auditor_cls())

        # Step 3: Run adversarial audits
        runner = AdversarialRunner(models=models)
        all_results = await runner.run_all_audits(
            auditors=auditors,
            tree=tree_str,
            file_summary=file_summary,
            repo_path=repo_path,
        )
        audit.model_results = {
            k: [r.model_dump() for r in v] for k, v in all_results.items()
        }

        # Step 4: Compute deltas
        delta_engine = DeltaEngine()
        deltas = delta_engine.compare_all(repo_path, all_results)
        audit.delta_reports = {k: v.model_dump() for k, v in deltas.items()}

        # Overall score = average of all delta average scores
        scores = [d.average_score for d in deltas.values() if d.average_score > 0]
        audit.overall_score = sum(scores) / len(scores) if scores else 0.0

        audit.status = RunStatus.COMPLETED

    except Exception as e:
        logger.error("Audit failed for %s: %s", repo_path, e, exc_info=True)
        audit.status = RunStatus.FAILED
        audit.error = str(e)

    audit.completed_at = datetime.now(timezone.utc)
    return audit


async def run_pipeline(
    repo_paths: list[str] | None = None,
    categories: list[AuditCategory] | None = None,
    models: list[dict[str, str]] | None = None,
) -> PipelineRun:
    """Run the full audit pipeline across multiple repositories.

    Args:
        repo_paths: Repos to audit. Defaults to Config.TARGET_REPOS.
        categories: Audit categories. Defaults to all.
        models: LLM models to use. Defaults to all configured.
    """
    repos = repo_paths or Config.TARGET_REPOS
    if not repos:
        raise ValueError(
            "No repos to audit. Set TARGET_REPOS in .env or pass repo_paths."
        )

    pipeline = PipelineRun(
        repos=repos,
        status=RunStatus.RUNNING,
        started_at=datetime.now(timezone.utc),
    )

    logger.info(
        "Starting audit pipeline: %d repos, categories=%s",
        len(repos),
        [c.value for c in (categories or list(AuditCategory))],
    )

    total_start = time.monotonic()

    for repo_path in repos:
        logger.info("=" * 60)
        logger.info("Auditing: %s", repo_path)
        logger.info("=" * 60)

        audit = await run_audit_for_repo(
            repo_path=repo_path,
            categories=categories,
            models=models,
        )
        pipeline.audit_runs[repo_path] = audit

        if audit.status == RunStatus.FAILED:
            logger.warning("Audit failed for %s: %s", repo_path, audit.error)

    elapsed = time.monotonic() - total_start
    pipeline.status = RunStatus.COMPLETED
    pipeline.completed_at = datetime.now(timezone.utc)

    # Check if any audits failed
    failed = [r for r in pipeline.audit_runs.values() if r.status == RunStatus.FAILED]
    if failed:
        pipeline.status = RunStatus.COMPLETED  # pipeline completed, some audits failed

    logger.info(
        "Pipeline complete: %d repos audited in %.1fs (%d failed)",
        len(repos), elapsed, len(failed),
    )

    return pipeline
