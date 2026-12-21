"""Supervisor: explicit state machine researcher -> writer -> reviewer.

- approved        -> status approved, stop
- needs_revision  -> back to writer ONCE (revision_count), review again;
                     second failure -> status failed with reviewer reason
- any exception   -> StepRecord ok=false with error, status failed,
                     clean message, no exception escapes run()
"""
from __future__ import annotations

import time
from datetime import datetime, timezone
from typing import Callable

from .provider import ModelProvider
from .researcher import ResearcherAgent
from .reviewer import ReviewerAgent
from .state import StepRecord, TaskState
from .writer import WriterAgent

MAX_REVISIONS = 1


class Supervisor:
    def __init__(
        self,
        provider: ModelProvider,
        researcher=None,
        writer=None,
        reviewer=None,
    ) -> None:
        self._researcher = researcher or ResearcherAgent(provider)
        self._writer = writer or WriterAgent(provider)
        self._reviewer = reviewer or ReviewerAgent(provider)

    # -- helpers ---------------------------------------------------------
    def _step(self, state: TaskState, agent: str, input_summary: str,
              fn: Callable[[], object]) -> object:
        started = datetime.now(timezone.utc)
        t0 = time.perf_counter()
        try:
            result = fn()
        except Exception as exc:  # recorded, never re-raised
            duration = (time.perf_counter() - t0) * 1000
            state.trace.append(StepRecord(
                agent=agent, input_summary=input_summary,
                output_summary=f"failed: {exc}", started_at=started,
                duration_ms=round(duration, 3), ok=False, error=str(exc),
            ))
            raise
        duration = (time.perf_counter() - t0) * 1000
        state.trace.append(StepRecord(
            agent=agent, input_summary=input_summary,
            output_summary=self._summarise(result), started_at=started,
            duration_ms=round(duration, 3), ok=True,
        ))
        return result

    @staticmethod
    def _summarise(result: object) -> str:
        if isinstance(result, list):
            return f"{len(result)} evidence item(s)"
        if hasattr(result, "verdict"):
            return f"{result.verdict}: {result.reason}"  # type: ignore[attr-defined]
        text = str(result)
        return text[:120] + ("..." if len(text) > 120 else "")

    def _fail(self, state: TaskState, agent: str, exc: Exception) -> TaskState:
        state.status = "failed"
        state.failure_reason = f"{agent} failed: {exc}"
        return state

    # -- main loop -------------------------------------------------------
    def run(self, question: str) -> TaskState:
        if not question or not question.strip():
            raise ValueError("question must not be empty")

        state = TaskState(question=question.strip(), status="running")

        # 1. Researcher
        try:
            state.evidence = self._step(  # type: ignore[assignment]
                state, self._researcher.name,
                f"question={state.question!r}",
                lambda: self._researcher.run(state.question),
            )
        except Exception as exc:
            return self._fail(state, self._researcher.name, exc)

        feedback: str | None = None
        while True:
            # 2. Writer
            try:
                state.draft = self._step(  # type: ignore[assignment]
                    state, self._writer.name,
                    f"question + {len(state.evidence)} evidence item(s)"
                    + (f"; feedback={feedback!r}" if feedback else ""),
                    lambda: self._writer.run(state.question, state.evidence, feedback),
                )
            except Exception as exc:
                return self._fail(state, self._writer.name, exc)

            # 3. Reviewer
            try:
                review = self._step(
                    state, self._reviewer.name,
                    f"draft + {len(state.evidence)} evidence item(s)",
                    lambda: self._reviewer.run(state.draft or "", state.evidence),
                )
            except Exception as exc:
                return self._fail(state, self._reviewer.name, exc)

            state.review_verdict = review.verdict  # type: ignore[attr-defined]
            state.review_reason = review.reason  # type: ignore[attr-defined]

            if review.verdict == "approved":  # type: ignore[attr-defined]
                state.status = "approved"
                return state

            # needs_revision
            if state.revision_count >= MAX_REVISIONS:
                state.status = "failed"
                state.failure_reason = review.reason  # type: ignore[attr-defined]
                return state

            state.revision_count += 1
            state.status = "needs_revision"
            feedback = review.reason  # type: ignore[attr-defined]
