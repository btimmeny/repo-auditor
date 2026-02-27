"""Report generation — produces Markdown and JSON reports from audit results."""

from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from pathlib import Path

from config import Config
from models import DeltaReport, PipelineRun, Severity


SEVERITY_EMOJI = {
    Severity.CRITICAL: "🔴",
    Severity.HIGH: "🟠",
    Severity.MEDIUM: "🟡",
    Severity.LOW: "🔵",
    Severity.INFO: "⚪",
}


def _ensure_report_dir(run_id: str) -> Path:
    """Create and return the report directory for a run."""
    report_dir = Path(Config.REPORT_DIR) / run_id
    report_dir.mkdir(parents=True, exist_ok=True)
    return report_dir


def generate_delta_markdown(delta: DeltaReport) -> str:
    """Generate a Markdown report for a single delta (one category, one repo)."""
    lines: list[str] = []
    cat = delta.category if isinstance(delta.category, str) else delta.category.value

    lines.append(f"# {cat.replace('_', ' ').title()} Audit — Delta Report")
    lines.append(f"**Repository**: `{delta.repo_path}`")
    lines.append(f"**Models**: {', '.join(delta.models_used)}")
    lines.append(f"**Generated**: {delta.generated_at}")
    lines.append("")

    # Score comparison
    lines.append("## Score Comparison")
    lines.append("")
    lines.append("| Model | Score |")
    lines.append("|-------|-------|")
    scores = delta.scores_by_model
    if isinstance(scores, dict):
        for model, score in scores.items():
            lines.append(f"| {model} | **{score:.1f}**/10 |")
    lines.append("")

    spread = delta.score_spread
    avg = delta.average_score
    lines.append(f"- **Average**: {avg:.1f}/10")
    lines.append(f"- **Spread**: {spread:.1f} (lower is better — models agree)")
    lines.append(f"- **Consensus rate**: {delta.consensus_rate:.0%}")
    lines.append("")

    # Consensus findings
    consensus = delta.consensus_findings
    if consensus:
        lines.append(f"## Consensus Findings ({len(consensus)})")
        lines.append("*These issues were flagged by 2+ models — high confidence.*")
        lines.append("")

        for i, cf in enumerate(consensus, 1):
            sev = cf.max_severity if isinstance(cf.max_severity, str) else cf.max_severity.value
            emoji = SEVERITY_EMOJI.get(
                cf.max_severity if isinstance(cf.max_severity, Severity) else Severity(sev),
                "⚪",
            )
            lines.append(f"### {i}. {emoji} {cf.canonical_title}")
            lines.append(f"**Severity**: {sev.upper()} | **Flagged by**: {', '.join(cf.flagged_by)}")
            lines.append("")

            # Show each model's take
            if cf.descriptions:
                lines.append("**Model perspectives:**")
                for model, desc in cf.descriptions.items():
                    lines.append(f"- **{model}**: {desc[:300]}")
                lines.append("")

            if cf.recommendations:
                lines.append("**Recommendations:**")
                for model, rec in cf.recommendations.items():
                    if rec:
                        lines.append(f"- **{model}**: {rec[:200]}")
                lines.append("")

            # Severity disagreements
            severities = cf.severity_by_model
            if isinstance(severities, dict) and len(set(str(v) for v in severities.values())) > 1:
                lines.append("**⚠️ Severity disagreement:**")
                for model, s in severities.items():
                    sv = s if isinstance(s, str) else s.value
                    lines.append(f"- {model}: {sv}")
                lines.append("")

    # Unique findings
    unique = delta.unique_findings
    if unique:
        total_unique = sum(len(v) for v in unique.values()) if isinstance(unique, dict) else 0
        lines.append(f"## Unique Findings ({total_unique})")
        lines.append("*These issues were caught by only one model — review carefully.*")
        lines.append("")

        if isinstance(unique, dict):
            for model, findings in unique.items():
                lines.append(f"### Unique to {model}")
                for f in findings:
                    sev = f.severity if isinstance(f.severity, str) else f.severity.value
                    lines.append(f"- **{sev.upper()}**: {f.title}")
                    if f.description:
                        lines.append(f"  - {f.description[:200]}")
                    if f.file_path:
                        lines.append(f"  - File: `{f.file_path}`")
                lines.append("")

    return "\n".join(lines)


def generate_pipeline_report(pipeline: PipelineRun) -> str:
    """Generate a top-level Markdown summary for the entire pipeline run."""
    lines: list[str] = []

    lines.append("# Adversarial Audit Pipeline Report")
    lines.append(f"**Run ID**: `{pipeline.id}`")
    lines.append(f"**Status**: {pipeline.status}")
    lines.append(f"**Started**: {pipeline.started_at}")
    lines.append(f"**Completed**: {pipeline.completed_at}")
    lines.append(f"**Repos audited**: {len(pipeline.repos)}")
    lines.append("")

    # Summary table
    lines.append("## Repository Scores")
    lines.append("")
    lines.append("| Repository | Overall Score | Status |")
    lines.append("|------------|--------------|--------|")

    for repo_path, audit in pipeline.audit_runs.items():
        repo_name = os.path.basename(repo_path)
        status_str = audit.status if isinstance(audit.status, str) else audit.status.value
        score = audit.overall_score if hasattr(audit, "overall_score") else 0.0
        lines.append(f"| `{repo_name}` | **{score:.1f}**/10 | {status_str} |")
    lines.append("")

    # Per-repo details
    for repo_path, audit in pipeline.audit_runs.items():
        repo_name = os.path.basename(repo_path)
        lines.append(f"## {repo_name}")
        lines.append(f"**Path**: `{repo_path}`")
        lines.append("")

        deltas = audit.delta_reports
        if isinstance(deltas, dict):
            for cat, delta_data in deltas.items():
                delta = delta_data if isinstance(delta_data, DeltaReport) else DeltaReport(**delta_data)
                cat_name = cat.replace("_", " ").title()

                consensus_count = len(delta.consensus_findings)
                unique_count = sum(
                    len(v) for v in delta.unique_findings.values()
                ) if isinstance(delta.unique_findings, dict) else 0

                lines.append(f"### {cat_name}")
                lines.append(f"- **Average score**: {delta.average_score:.1f}/10")
                lines.append(f"- **Score spread**: {delta.score_spread:.1f}")
                lines.append(f"- **Consensus findings**: {consensus_count}")
                lines.append(f"- **Unique findings**: {unique_count}")
                lines.append(f"- **Consensus rate**: {delta.consensus_rate:.0%}")
                lines.append("")

    return "\n".join(lines)


def save_reports(pipeline: PipelineRun) -> str:
    """Save all reports (JSON + Markdown) to disk. Returns the report directory."""
    report_dir = _ensure_report_dir(pipeline.id)

    # Save full JSON
    json_path = report_dir / "pipeline_run.json"
    json_path.write_text(pipeline.model_dump_json(indent=2))

    # Save pipeline summary markdown
    summary_md = generate_pipeline_report(pipeline)
    (report_dir / "SUMMARY.md").write_text(summary_md)

    # Save per-repo per-category delta reports
    for repo_path, audit in pipeline.audit_runs.items():
        repo_name = os.path.basename(repo_path)
        repo_dir = report_dir / repo_name
        repo_dir.mkdir(exist_ok=True)

        deltas = audit.delta_reports
        if isinstance(deltas, dict):
            for cat, delta_data in deltas.items():
                delta = delta_data if isinstance(delta_data, DeltaReport) else DeltaReport(**delta_data)
                md = generate_delta_markdown(delta)
                (repo_dir / f"{cat}_delta.md").write_text(md)

                # Also save delta as JSON
                delta_json = delta.model_dump_json(indent=2) if isinstance(delta, DeltaReport) else json.dumps(delta_data, indent=2, default=str)
                (repo_dir / f"{cat}_delta.json").write_text(delta_json)

    return str(report_dir)
