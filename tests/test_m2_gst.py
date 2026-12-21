"""Offline M2 tests. No live GST API: httpx MockTransport / stub tools."""
import httpx
import pytest

from agents.provider import MockProvider
from agents.researcher import ResearcherAgent
from agents.reviewer import ReviewerAgent
from agents.state import EvidenceItem
from agents.supervisor import Supervisor
from agents.tools.gst_search import GstSearchError, GstSearchTool
from agents.writer import WriterAgent

BUTTER_RESPONSE = {
    "query": "GST rate on butter",
    "mode": "hybrid",
    "results": [
        {
            "description": "Butter",
            "hsn": "0405",
            "gst_rate": 5.0,
            "cgst": 2.5,
            "sgst": 2.5,
            "igst": 5.0,
            "notification": "1/2017-Central Tax (Rate)",
            "schedule": "I",
            "serial_no": "11",
            "score": 8.2,
        },
        {
            "description": "Other dairy produce",
            "hsn": "0406",
            "gst_rate": 5.0,
            "cgst": 2.5,
            "sgst": 2.5,
            "igst": 5.0,
            "notification": "1/2017-Central Tax (Rate)",
            "schedule": "I",
            "serial_no": "12",
            "score": 2.1,
        },
    ],
}

LAPTOP_EVIDENCE = [
    EvidenceItem(text="TV / monitors", hsn="8528", gst_rate="18%", source="gst-rag-api",
                 description="Television set / Computer Monitors", notification="1/2017-Central Tax (Rate)", score=-2.0),
    EvidenceItem(text="Tools", hsn="8206", gst_rate="18%", source="gst-rag-api",
                 description="Hand tools", notification="1/2017-Central Tax (Rate)", score=-2.4),
    EvidenceItem(text="Other", hsn="8473", gst_rate="18%", source="gst-rag-api",
                 description="Parts of computers", notification="1/2017-Central Tax (Rate)", score=-3.1),
    EvidenceItem(text="Computers", hsn="8471", gst_rate="18%", source="gst-rag-api",
                 description="Automatic data processing machines (computers)", notification="1/2017-Central Tax (Rate)", score=-6.5),
    EvidenceItem(text="Other2", hsn="8517", gst_rate="18%", source="gst-rag-api",
                 description="Telephone sets", notification="1/2017-Central Tax (Rate)", score=-7.0),
]


def _tool(handler) -> GstSearchTool:
    return GstSearchTool(base_url="http://testserver", transport=httpx.MockTransport(handler))


# 1. Tool mapping ----------------------------------------------------------
def test_tool_mapping_hsn_leading_zero_and_fields():
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/search"
        return httpx.Response(200, json=BUTTER_RESPONSE)

    items = _tool(handler).search("GST rate on butter", k=5)
    assert len(items) == 2
    top = items[0]
    assert top.hsn == "0405"  # leading zero survives
    assert top.gst_rate == "5%"
    assert top.description == "Butter"
    assert top.notification == "1/2017-Central Tax (Rate)"
    assert top.schedule == "I"
    assert top.serial_no == "11"
    assert top.score == pytest.approx(8.2)
    assert top.source == "gst-rag-api"


def test_tool_mapping_hsn_int_gets_zero_padded():
    payload = {"results": [{"description": "Butter", "hsn": 405, "gst_rate": 5,
                             "notification": "1/2017", "schedule": "I", "serial_no": "11", "score": 1.0}]}
    items = _tool(lambda r: httpx.Response(200, json=payload)).search("butter")
    assert items[0].hsn == "0405"


# 2. Clean typed errors + supervisor failure -------------------------------
def test_tool_api_down_raises_clean_error():
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("connection refused", request=request)

    with pytest.raises(GstSearchError, match="unreachable"):
        _tool(handler).search("GST rate on butter")


def test_tool_non_200_raises_clean_error():
    tool = _tool(lambda r: httpx.Response(503, json={"detail": "Database is unavailable."}))
    with pytest.raises(GstSearchError, match="503"):
        tool.search("GST rate on butter")


def test_tool_empty_results_raises_clean_error():
    tool = _tool(lambda r: httpx.Response(200, json={"query": "x", "results": []}))
    with pytest.raises(GstSearchError, match="no results"):
        tool.search("GST rate on butter")


def test_supervisor_api_down_fails_cleanly_no_exception():
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("connection refused", request=request)

    researcher = ResearcherAgent(MockProvider(), tool=_tool(handler))
    supervisor = Supervisor(provider=MockProvider(), researcher=researcher)
    state = supervisor.run("GST rate on butter")  # must not raise
    assert state.status == "failed"
    assert state.trace[0].agent == "researcher"
    assert state.trace[0].ok is False
    assert state.failure_reason is not None and "unreachable" in state.failure_reason


def test_writer_butter_cites_hsn_rate_notification():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=BUTTER_RESPONSE)

    researcher = ResearcherAgent(MockProvider(), tool=_tool(handler))
    supervisor = Supervisor(provider=MockProvider(), researcher=researcher)
    state = supervisor.run("GST rate on butter")
    assert state.status == "approved"
    assert state.draft is not None
    assert "HSN 0405" in state.draft
    assert "5%" in state.draft
    assert "1/2017-Central Tax (Rate)" in state.draft


# 3. Writer weak / ambiguous case ------------------------------------------
def test_writer_weak_laptop_evidence_states_uncertainty_and_cites_8471():
    draft = WriterAgent(MockProvider()).run("GST rate on a laptop computer", LAPTOP_EVIDENCE)
    assert "cannot confidently" in draft.lower()
    assert "HSN 8471" in draft
    assert "HSN 8528" in draft  # rank-1 candidate listed, not presented as certain


def test_writer_confident_butter_not_uncertain():
    evidence = [
        EvidenceItem(text="Butter", hsn="0405", gst_rate="5%", source="gst-rag-api",
                     description="Butter", notification="1/2017-Central Tax (Rate)", score=8.2),
        EvidenceItem(text="Other", hsn="0406", gst_rate="5%", source="gst-rag-api",
                     description="Cheese", notification="1/2017-Central Tax (Rate)", score=1.0),
    ]
    draft = WriterAgent(MockProvider()).run("GST rate on butter", evidence)
    assert "cannot confidently" not in draft.lower()
    assert "HSN 0405" in draft and "5%" in draft


# 4. Reviewer rate check -----------------------------------------------------
def test_reviewer_rejects_rate_not_in_evidence():
    reviewer = ReviewerAgent(MockProvider())
    evidence = [EvidenceItem(text="Butter", hsn="0405", gst_rate="5%", description="Butter",
                             notification="1/2017-Central Tax (Rate)")]
    result = reviewer.run("Butter is under HSN 0405, GST 18%, Notification 1/2017-Central Tax (Rate).", evidence)
    assert result.verdict == "needs_revision"
    assert "18%" in result.reason and "0405" in result.reason


def test_reviewer_approves_matching_rate():
    reviewer = ReviewerAgent(MockProvider())
    evidence = [EvidenceItem(text="Butter", hsn="0405", gst_rate="5%", description="Butter",
                             notification="1/2017-Central Tax (Rate)")]
    result = reviewer.run("Butter is under HSN 0405, GST 5%, Notification 1/2017-Central Tax (Rate).", evidence)
    assert result.verdict == "approved"


# 5. Fixture mode still offline ---------------------------------------------
def test_fixture_researcher_labelled_and_approved():
    researcher = ResearcherAgent(MockProvider(), use_fixture=True)
    evidence = researcher.run("GST rate on butter")
    assert evidence and all("[FIXTURE]" in item.text for item in evidence)
    supervisor = Supervisor(provider=MockProvider(), researcher=researcher)
    state = supervisor.run("GST rate on butter")
    assert state.status == "approved"
