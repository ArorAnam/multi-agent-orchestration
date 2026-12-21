"""ReviewerAgent: plain-code check (not via the model) that every HSN
cited in the draft appears in the evidence.
"""
from __future__ import annotations

import re

from .provider import ModelProvider
from .state import EvidenceItem, ReviewResult

_HSN_RE = re.compile(r"HSN\s*(\d{4})")


class ReviewerAgent:
    name = "reviewer"

    def __init__(self, provider: ModelProvider) -> None:
        # Accepted for interface consistency; the M1 check is plain code.
        self._provider = provider

    def run(self, draft: str, evidence: list[EvidenceItem]) -> ReviewResult:
        cited = set(_HSN_RE.findall(draft or ""))
        allowed = {item.hsn for item in evidence if item.hsn}
        unknown = sorted(cited - allowed)
        if unknown:
            return ReviewResult(
                verdict="needs_revision",
                reason=(
                    f"Draft cites HSN {', '.join(unknown)} which does not "
                    f"appear in the evidence (allowed: {', '.join(sorted(allowed)) or 'none'})."
                ),
            )
        if not cited:
            return ReviewResult(
                verdict="needs_revision",
                reason="Draft cites no HSN code; an HSN citation is required.",
            )
        return ReviewResult(
            verdict="approved",
            reason=f"All cited HSN codes ({', '.join(sorted(cited))}) appear in the evidence.",
        )
