"""WriterAgent: drafts an answer from question + evidence, citing HSNs used."""
from __future__ import annotations

from .provider import ModelProvider
from .state import EvidenceItem


class WriterAgent:
    name = "writer"

    def __init__(self, provider: ModelProvider) -> None:
        self._provider = provider

    def run(
        self,
        question: str,
        evidence: list[EvidenceItem],
        feedback: str | None = None,
    ) -> str:
        evidence_lines = "\n".join(
            f"- {item.text}" + (f" [HSN {item.hsn}]" if item.hsn else "")
            for item in evidence
        )
        prompt = (
            f"Question: {question}\nEvidence:\n{evidence_lines}\n"
            "Write a short answer citing the HSN code(s) you used."
        )
        if feedback:
            prompt += f"\nReviewer feedback to address: {feedback}"

        generated = self._provider.generate(prompt)

        cited = sorted({item.hsn for item in evidence if item.hsn})
        citations = ", ".join(f"HSN {code}" for code in cited) if cited else "no HSN"
        draft = f"{generated} Sources cited: {citations}."
        if feedback:
            draft += " (Revised after reviewer feedback.)"
        return draft
