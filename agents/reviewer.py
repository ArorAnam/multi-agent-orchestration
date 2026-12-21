"""ReviewerAgent: plain-code checks (not via the model).

1. Every HSN cited in the draft must appear in the evidence (M1).
2. Every GST rate cited next to an HSN must match that evidence
   item's rate (M2). A rate mismatch is an unsupported claim.
"""
from __future__ import annotations

import re

from .provider import ModelProvider
from .state import EvidenceItem, ReviewResult

_HSN_RE = re.compile(r"HSN\s*(\d{4})")
# Rate cited immediately after an HSN: "HSN 0405, GST 5%" / "HSN 0405 at 5%".
_HSN_RATE_RE = re.compile(r"HSN\s*(\d{4})\s*(?:,?\s*GST\s*|\s+at\s+)(\d+(?:\.\d+)?%)", re.IGNORECASE)


def _normalise_rate(rate: str) -> str:
    return f"{float(rate.rstrip('%')):g}%"


class ReviewerAgent:
    name = "reviewer"

    def __init__(self, provider: ModelProvider) -> None:
        # Accepted for interface consistency; the check is plain code.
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

        # M2: rate next to each HSN must match the evidence rate.
        rates_by_hsn: dict[str, set[str]] = {}
        for item in evidence:
            if item.hsn and item.gst_rate:
                rates_by_hsn.setdefault(item.hsn, set()).add(_normalise_rate(item.gst_rate))

        for hsn, rate in _HSN_RATE_RE.findall(draft or ""):
            expected = rates_by_hsn.get(hsn)
            if not expected:
                continue  # HSN present but evidence lists no rate for it
            if _normalise_rate(rate) not in expected:
                return ReviewResult(
                    verdict="needs_revision",
                    reason=(
                        f"Draft cites GST {rate} for HSN {hsn}, but the evidence "
                        f"rate for HSN {hsn} is {', '.join(sorted(expected))}."
                    ),
                )

        return ReviewResult(
            verdict="approved",
            reason=f"All cited HSN codes ({', '.join(sorted(cited))}) appear in the evidence.",
        )
