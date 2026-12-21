"""ResearcherAgent: returns evidence items for a question.

M2 default: real evidence from the GST RAG API via GstSearchTool.
M1 fixtures remain available only when explicitly requested
(use_fixture=True, via the CLI --fixture flag or in tests) and stay
labelled [FIXTURE]. There is NO silent fallback: if the API is down in
default mode, GstSearchError propagates to the supervisor, which records
it in the trace (ok=false) and fails the run honestly.
"""
from __future__ import annotations

from typing import Callable

from .provider import ModelProvider
from .state import EvidenceItem
from .tools.gst_search import GstSearchTool

# --- M1 FIXTURES (not real GST API data) ---
FIXTURES: list[EvidenceItem] = [
    EvidenceItem(
        text="[FIXTURE] Butter: HSN 0405, GST 5%",
        hsn="0405",
        gst_rate="5%",
        source="fixture",
        description="Butter",
        notification="1/2017-Central Tax (Rate)",
    ),
    EvidenceItem(
        text="[FIXTURE] Laptop: HSN 8471, GST 18%",
        hsn="8471",
        gst_rate="18%",
        source="fixture",
        description="Laptop",
        notification="1/2017-Central Tax (Rate)",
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

    def __init__(
        self,
        provider: ModelProvider,
        tool: GstSearchTool | None = None,
        search_fn: Callable[[str], list[EvidenceItem]] | None = None,
        use_fixture: bool = False,
    ) -> None:
        # provider accepted for interface consistency; lookup needs no LLM.
        self._provider = provider
        self._tool = tool
        self._search_fn = search_fn
        self._use_fixture = use_fixture

    def run(self, question: str) -> list[EvidenceItem]:
        if self._use_fixture:
            return self._fixture_lookup(question)
        if self._search_fn is not None:
            return self._search_fn(question)
        tool = self._tool or GstSearchTool()
        return tool.search(question, k=5)

    @staticmethod
    def _fixture_lookup(question: str) -> list[EvidenceItem]:
        q = question.lower()
        if "butter" in q:
            return [item for item in FIXTURES if "Butter" in item.text or "Bare HSN" in item.text]
        if "laptop" in q:
            return [item for item in FIXTURES if "Laptop" in item.text]
        # Generic fallback: return all fixtures so writer/reviewer still work.
        return list(FIXTURES)
