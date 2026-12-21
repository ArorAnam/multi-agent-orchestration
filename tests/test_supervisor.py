"""Offline tests for M1. All run with MockProvider, no network."""
import pytest

from agents.cli import main
from agents.provider import MockProvider
from agents.researcher import ResearcherAgent
from agents.reviewer import ReviewerAgent
from agents.state import EvidenceItem
from agents.supervisor import Supervisor


def make_supervisor(**overrides) -> Supervisor:
    # M2: default researcher hits the real GST API, so M1 offline tests
    # explicitly use the fixture researcher (same evidence, [FIXTURE]).
    provider = MockProvider()
    overrides.setdefault("researcher", ResearcherAgent(provider, use_fixture=True))
    return Supervisor(provider=provider, **overrides)


# 1. Happy path -----------------------------------------------------------
def test_happy_path_butter_approved():
    state = make_supervisor().run("GST rate on butter")
    assert state.status == "approved"
    assert state.draft is not None and "0405" in state.draft
    assert len(state.trace) == 3
    assert [r.agent for r in state.trace] == ["researcher", "writer", "reviewer"]
    assert all(r.ok for r in state.trace)


# 2. Revision path: wrong HSN first, corrected on revision -> approved ----
class WrongThenRightWriter:
    name = "writer"

    def __init__(self):
        self.calls = 0

    def run(self, question, evidence, feedback=None):
        self.calls += 1
        if self.calls == 1:
            return "Butter is taxed under HSN 9999 at 99%."
        return "Butter is taxed under HSN 0405 at 5%. Sources cited: HSN 0405."


def test_revision_path_recovers_after_wrong_hsn():
    """Revision behaviour implemented: sent back ONCE, then approved."""
    supervisor = make_supervisor(writer=WrongThenRightWriter())
    state = supervisor.run("GST rate on butter")
    assert state.status == "approved"
    assert state.revision_count == 1
    assert len(state.trace) == 5  # researcher, writer, reviewer, writer, reviewer
    assert all(r.ok for r in state.trace)


def test_revision_exhausted_fails_after_second_review():
    class AlwaysWrongWriter:
        name = "writer"

        def run(self, question, evidence, feedback=None):
            return "Butter is taxed under HSN 9999 at 99%."

    supervisor = make_supervisor(writer=AlwaysWrongWriter())
    state = supervisor.run("GST rate on butter")
    assert state.status == "failed"
    assert state.revision_count == 1
    assert state.failure_reason is not None and "9999" in state.failure_reason


# 3. Failure path ---------------------------------------------------------
class RaisingResearcher:
    name = "researcher"

    def run(self, question):
        raise RuntimeError("boom: researcher exploded")


def test_failure_path_agent_raises_no_exception_escapes():
    supervisor = make_supervisor(researcher=RaisingResearcher())
    state = supervisor.run("GST rate on butter")  # must not raise
    assert state.status == "failed"
    assert len(state.trace) == 1
    assert state.trace[0].ok is False
    assert state.trace[0].error is not None and "boom" in state.trace[0].error
    assert state.failure_reason is not None and "boom" in state.failure_reason


# 4. Empty question -------------------------------------------------------
def test_empty_question_rejected_cleanly():
    with pytest.raises(ValueError, match="must not be empty"):
        make_supervisor().run("")
    with pytest.raises(ValueError, match="must not be empty"):
        make_supervisor().run("   ")


def test_cli_empty_question_no_traceback(capsys):
    code = main([""])
    captured = capsys.readouterr()
    assert code == 2
    assert "must not be empty" in captured.err
    assert "Traceback" not in captured.err


# Extra: reviewer unit check ---------------------------------------------
def test_reviewer_rejects_hsn_not_in_evidence():
    reviewer = ReviewerAgent(MockProvider())
    evidence = [EvidenceItem(text="[FIXTURE] Butter HSN 0405 GST 5%", hsn="0405", gst_rate="5%")]
    result = reviewer.run("Draft citing HSN 8471.", evidence)
    assert result.verdict == "needs_revision"
    assert "8471" in result.reason
