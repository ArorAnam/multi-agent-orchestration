"""Typed state shared by all agents. No loose dicts cross agent boundaries."""
from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class EvidenceItem(BaseModel):
    text: str
    hsn: str | None = None
    gst_rate: str | None = None
    source: str = "fixture"
    # M2: optional fields populated from the GST RAG /search response.
    # All default to None so M1 fixture construction keeps working.
    description: str | None = None
    notification: str | None = None
    schedule: str | None = None
    serial_no: str | None = None
    score: float | None = None
    cgst: str | None = None
    sgst: str | None = None
    igst: str | None = None


class StepRecord(BaseModel):
    agent: str
    input_summary: str
    output_summary: str
    started_at: datetime
    duration_ms: float
    ok: bool
    error: str | None = None


class ReviewResult(BaseModel):
    verdict: Literal["approved", "needs_revision"]
    reason: str


TaskStatus = Literal["running", "needs_revision", "approved", "failed"]


class TaskState(BaseModel):
    question: str
    evidence: list[EvidenceItem] = Field(default_factory=list)
    draft: str | None = None
    review_verdict: Literal["approved", "needs_revision"] | None = None
    review_reason: str | None = None
    revision_count: int = 0
    status: TaskStatus = "running"
    trace: list[StepRecord] = Field(default_factory=list)
    failure_reason: str | None = None
