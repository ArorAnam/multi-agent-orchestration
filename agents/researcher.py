"""ResearcherAgent: returns evidence items for a question.

M1 uses a small built-in FIXTURE list (labelled as fixtures). No GST API
or network call yet — that arrives in a later milestone. The provider is
accepted for interface consistency; fixture lookup does not need an LLM.
"""
from __future__ import annotations

from .provider import ModelProvider
from .state import EvidenceItem

# --- M1 FIXTURES (not real GST API data) ---
FIXTURES: list[EvidenceItem] = [
    EvidenceItem(
        text="[FIXTURE] Butter: HSN 0405, GST 5%",
        hsn="0405",
        gst_rate="5%",
        source="fixture",
    ),
    EvidenceItem(
        text="[FIXTURE] Laptop: HSN 8471, GST 18%",
        hsn="8471",
        gst_rate="18%",
        source="fixture",
    ),
    EvidenceItem(
        text="[FIXTURE] Bare HSN 0405 entry (dairy produce heading, no rate in fixture)",
        hsn="0405",
        gst_rate=None,
        source="fixture",
    ),
]


class ResearcherAgent:
    name = "researcher"

    def __init__(self, provider: ModelProvider) -> None:
        self._provider = provider

    def run(self, question: str) -> list[EvidenceItem]:
        q = question.lower()
        if "butter" in q:
            return [item for item in FIXTURES if "Butter" in item.text or "Bare HSN" in item.text]
        if "laptop" in q:
            return [item for item in FIXTURES if "Laptop" in item.text]
        # Generic fallback: return all fixtures so writer/reviewer still work.
        return list(FIXTURES)
