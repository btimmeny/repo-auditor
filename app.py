"""Repo Auditor — Multi-model adversarial compliance & code review platform.

FastAPI application exposing REST endpoints to trigger audits, view results,
and compare delta reports across multiple LLM models.
"""

from __future__ import annotations

import asyncio
import logging
import os
from contextlib import asynccontextmanager
from datetime import datetime, timezone

from fastapi import BackgroundTasks, FastAPI, HTTPException
from fastapi.responses import PlainTextResponse

from config import Config
from llm_client import get_available_models
from models import AuditCategory, AuditRequest, AuditResponse, PipelineRun, RunStatus
from pipeline import run_pipeline
from reports import generate_pipeline_report, save_reports

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)

# In-memory store (keyed by run ID)
RUNS: dict[str, PipelineRun] = {}


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Repo Auditor starting on %s:%d", Config.HOST, Config.PORT)
    models = get_available_models()
    logger.info(
        "Configured models: %s",
        [f"{m['provider']}/{m['model']}" for m in models],
    )
    logger.info("Target repos: %s", Config.TARGET_REPOS)
    yield
    logger.info("Repo Auditor shutting down")


app = FastAPI(
    title="Repo Auditor",
    description=(
        "Multi-model adversarial audit platform. "
        "Runs security, regulatory, specification, and code review audits "
        "across multiple LLMs and compares their findings."
    ),
    version="1.0.0",
    lifespan=lifespan,
)


# ---------------------------------------------------------------------------
# Background pipeline runner
# ---------------------------------------------------------------------------

async def _run_pipeline_bg(
    run_id: str,
    repo_paths: list[str],
    categories: list[AuditCategory],
    models: list[dict[str, str]] | None,
):
    """Execute the pipeline in the background and update the stored run."""
    try:
        result = await run_pipeline(
            repo_paths=repo_paths,
            categories=categories,
            models=models,
        )
        result.id = run_id
        RUNS[run_id] = result

        report_dir = save_reports(result)
        logger.info("Reports saved to %s", report_dir)
    except Exception as e:
        logger.error("Pipeline run %s failed: %s", run_id, e, exc_info=True)
        if run_id in RUNS:
            RUNS[run_id].status = RunStatus.FAILED
            RUNS[run_id].error = str(e)
            RUNS[run_id].completed_at = datetime.now(timezone.utc)


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------

@app.get("/health")
async def health():
    """Health check."""
    models = get_available_models()
    return {
        "status": "ok",
        "models_configured": len(models),
        "models": [f"{m['provider']}/{m['model']}" for m in models],
        "target_repos": Config.TARGET_REPOS,
    }


@app.post("/audit/start", response_model=AuditResponse)
async def start_audit(request: AuditRequest, background_tasks: BackgroundTasks):
    """Start an adversarial audit pipeline.

    If no repo_paths provided, uses TARGET_REPOS from config.
    If no categories provided, runs all 4 audit types.
    If no models provided, uses all configured providers.
    """
    repos = request.repo_paths or Config.TARGET_REPOS
    if not repos:
        raise HTTPException(
            status_code=400,
            detail="No repos specified. Set TARGET_REPOS in .env or pass repo_paths.",
        )

    categories = request.categories or list(AuditCategory)

    models = None
    if request.models:
        available = get_available_models()
        models = [m for m in available if m["model"] in request.models]

    pipeline = PipelineRun(
        repos=repos,
        status=RunStatus.RUNNING,
        started_at=datetime.now(timezone.utc),
    )
    RUNS[pipeline.id] = pipeline

    background_tasks.add_task(
        _run_pipeline_bg, pipeline.id, repos, categories, models,
    )

    return AuditResponse(
        run_id=pipeline.id,
        status=RunStatus.RUNNING,
        repos=repos,
        message=(
            f"Audit started: {len(repos)} repo(s), "
            f"{len(categories)} categories, "
            f"{len(models or get_available_models())} models"
        ),
    )


@app.get("/audit/runs")
async def list_runs():
    """List all audit pipeline runs."""
    return [
        {
            "id": r.id,
            "status": r.status,
            "repos": r.repos,
            "started_at": r.started_at,
            "completed_at": r.completed_at,
        }
        for r in RUNS.values()
    ]


@app.get("/audit/runs/{run_id}")
async def get_run(run_id: str):
    """Get full details for a specific audit run."""
    if run_id not in RUNS:
        raise HTTPException(status_code=404, detail="Run not found")
    return RUNS[run_id]


@app.get("/audit/runs/{run_id}/summary", response_class=PlainTextResponse)
async def get_run_summary(run_id: str):
    """Get the Markdown summary for a completed run."""
    if run_id not in RUNS:
        raise HTTPException(status_code=404, detail="Run not found")

    pipeline = RUNS[run_id]
    if pipeline.status != RunStatus.COMPLETED:
        return PlainTextResponse(
            f"Run {run_id} is still {pipeline.status.value}. Check back later.",
            status_code=202,
        )

    return generate_pipeline_report(pipeline)


@app.get("/audit/runs/{run_id}/delta/{category}")
async def get_delta(run_id: str, category: str):
    """Get the delta report for a specific category across all repos."""
    if run_id not in RUNS:
        raise HTTPException(status_code=404, detail="Run not found")

    pipeline = RUNS[run_id]
    results = {}
    for repo_path, audit in pipeline.audit_runs.items():
        if isinstance(audit.delta_reports, dict) and category in audit.delta_reports:
            results[repo_path] = audit.delta_reports[category]

    if not results:
        raise HTTPException(
            status_code=404,
            detail=f"No delta report for category '{category}' in run {run_id}",
        )
    return results


@app.get("/models")
async def list_models():
    """List all configured LLM models."""
    return get_available_models()


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "app:app",
        host=Config.HOST,
        port=Config.PORT,
        reload=True,
    )
