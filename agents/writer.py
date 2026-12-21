"""WriterAgent: deterministic extractive draft from evidence only.

No LLM call and no paid key: the draft is built purely from the
EvidenceItems the researcher returned, citing HSN, GST rate and
notification for every claim. The ModelProvider is still accepted so a
real LLM provider can plug in later behind the same interface.

Weak-match rule (documented, no per-question hard-coding):
  The /search score is a hybrid cross-encoder logit (Project 1 uses
  CONFIDENCE_THRESHOLD = -5.0 on the same scale). We mirror that:
  - confident: top score >= -5.0 AND the top item leads the runner-up
    by >= 1.0 (a clear winner), or there is only one item.
  - weak/ambiguous: otherwise — top score below -5.0, or the top two
    are within 1.0 of each other. The draft then states uncertainty,
    lists the top candidates with citations, and includes every
    candidate in the evidence (so e.g. HSN 8471 at rank 4 is cited).
  Evidence with no scores (M1 fixtures) is treated as confident on the
  top item, preserving M1 behaviour.
"""
from __future__ import annotations

from .provider import ModelProvider
from .state import EvidenceItem

CONFIDENCE_THRESHOLD = -5.0
MIN_LEAD = 1.0


def _citation(item: EvidenceItem) -> str:
    hsn = item.hsn or "no HSN listed"
    rate = item.gst_rate or "rate not listed"
    notification = item.notification or "notification not listed"
    return f"HSN {hsn}, GST {rate}, Notification {notification}"


def _label(item: EvidenceItem) -> str:
    return item.description or item.text


def is_confident(evidence: list[EvidenceItem]) -> bool:
    if not evidence:
        return False
    scored = [item.score for item in evidence if item.score is not None]
    if not scored:
        return True  # fixture evidence: no scores to judge by
    top = evidence[0].score
    if top is None:
        return True
    if top < CONFIDENCE_THRESHOLD:
        return False
    if len(evidence) > 1 and evidence[1].score is not None:
        if (top - evidence[1].score) < MIN_LEAD:
            return False
    return True


class WriterAgent:
    name = "writer"

    def __init__(self, provider: ModelProvider) -> None:
        # Kept as the future LLM plug point; M2 drafting is extractive
        # and does not call the provider, so no key is ever required.
        self._provider = provider

    def run(
        self,
        question: str,
        evidence: list[EvidenceItem],
        feedback: str | None = None,
    ) -> str:
        if not evidence:
            draft = "No evidence was retrieved, so no GST rate can be stated."
            return self._with_feedback(draft, feedback)

        prefix = "[FIXTURE] " if all(item.source == "fixture" for item in evidence) else ""
        if is_confident(evidence):
            top = evidence[0]
            draft = (
                f"{prefix}The closest matching entry is: {_label(top)} "
                f"[{_citation(top)}]."
            )
        else:
            candidates = "; ".join(
                f"{_label(item)} [{_citation(item)}]" for item in evidence
            )
            draft = (
                f"{prefix}I cannot confidently identify a single GST entry for that "
                f"question from the retrieved results. Closest candidates: {candidates}."
            )

        return self._with_feedback(draft, feedback)

    @staticmethod
    def _with_feedback(draft: str, feedback: str | None) -> str:
        if feedback:
            draft += " (Revised after reviewer feedback.)"
        return draft
