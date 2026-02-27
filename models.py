"""Data models for audit findings, delta reports, and pipeline runs."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field


# ---------------------------------------------------------------------------
# Enums
# ---------------------------------------------------------------------------

class Severity(str, Enum):
    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    INFO = "info"


class AuditCategory(str, Enum):
    SECURITY = "security"
    REGULATORY = "regulatory"
    SPECIFICATION = "specification"
    CODE_REVIEW = "code_review"


class RunStatus(str, Enum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"


# ---------------------------------------------------------------------------
# Single finding from one model
# ---------------------------------------------------------------------------

class Finding(BaseModel):
    """A single issue found by one model during an audit."""
    id: str = Field(default_factory=lambda: uuid.uuid4().hex[:12])
    title: str
    description: str
    severity: Severity
    category: AuditCategory
    file_path: Optional[str] = None
    line_range: Optional[str] = None
    recommendation: str = ""
    confidence: float = Field(default=0.0, ge=0.0, le=1.0)
    references: list[str] = Field(default_factory=list)


# ---------------------------------------------------------------------------
# Model-specific audit result
# ---------------------------------------------------------------------------

class ModelAuditResult(BaseModel):
    """Complete audit result from a single model for one category."""
    model_config = {"protected_namespaces": ()}
    model_name: str
    provider: str          # openai | anthropic | google
    category: AuditCategory
    findings: list[Finding] = Field(default_factory=list)
    summary: str = ""
    score: float = Field(default=0.0, ge=0.0, le=10.0)
    raw_response: str = ""
    duration_sec: float = 0.0
    error: Optional[str] = None


# ---------------------------------------------------------------------------
# Delta / comparison
# ---------------------------------------------------------------------------

class FindingAlignment(BaseModel):
    """A finding that has been aligned across models."""
    canonical_title: str
    severity_by_model: dict[str, Severity] = Field(default_factory=dict)
    flagged_by: list[str] = Field(default_factory=list)
    consensus_count: int = 0          # how many models agree
    max_severity: Severity = Severity.INFO
    descriptions: dict[str, str] = Field(default_factory=dict)
    recommendations: dict[str, str] = Field(default_factory=dict)


class DeltaReport(BaseModel):
    """Comparison of audit results across multiple models for one category."""
    category: AuditCategory
    repo_path: str
    models_used: list[str] = Field(default_factory=list)

    # Consensus findings (2+ models agree)
    consensus_findings: list[FindingAlignment] = Field(default_factory=list)
    # Unique findings (only one model caught it)
    unique_findings: dict[str, list[Finding]] = Field(default_factory=dict)

    # Scores
    scores_by_model: dict[str, float] = Field(default_factory=dict)
    score_spread: float = 0.0          # max - min score
    average_score: float = 0.0

    # Summary stats
    total_findings_by_model: dict[str, int] = Field(default_factory=dict)
    consensus_rate: float = 0.0        # % of findings with 2+ model agreement

    generated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


# ---------------------------------------------------------------------------
# Full audit run
# ---------------------------------------------------------------------------

class AuditRun(BaseModel):
    """A complete audit run across all categories and models for one repo."""
    model_config = {"protected_namespaces": ()}
    id: str = Field(default_factory=lambda: uuid.uuid4().hex[:16])
    repo_path: str
    status: RunStatus = RunStatus.PENDING
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None

    # Raw results per category per model
    model_results: dict[str, list[ModelAuditResult]] = Field(default_factory=dict)

    # Delta reports per category
    delta_reports: dict[str, DeltaReport] = Field(default_factory=dict)

    # Overall
    overall_score: float = 0.0
    error: Optional[str] = None


# ---------------------------------------------------------------------------
# Pipeline run (spans multiple repos)
# ---------------------------------------------------------------------------

class PipelineRun(BaseModel):
    """A full pipeline run across multiple repos."""
    id: str = Field(default_factory=lambda: uuid.uuid4().hex[:16])
    status: RunStatus = RunStatus.PENDING
    repos: list[str] = Field(default_factory=list)
    audit_runs: dict[str, AuditRun] = Field(default_factory=dict)
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    error: Optional[str] = None


# ---------------------------------------------------------------------------
# API request/response
# ---------------------------------------------------------------------------

class AuditRequest(BaseModel):
    """Request to start an audit pipeline."""
    repo_paths: list[str] = Field(default_factory=list)
    categories: list[AuditCategory] = Field(
        default_factory=lambda: list(AuditCategory)
    )
    models: list[str] = Field(default_factory=list)  # empty = use all configured


class AuditResponse(BaseModel):
    """Response after starting an audit pipeline."""
    run_id: str
    status: RunStatus
    repos: list[str]
    message: str = ""
