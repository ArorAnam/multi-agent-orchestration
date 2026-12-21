"""GST search tool: calls the Project 1 GST RAG API (POST /search).

Base URL from env GST_RAG_BASE_URL (default http://127.0.0.1:8000).
Every failure — unreachable, timeout, non-200, empty results — raises
one clean GstSearchError with a human message. No raw httpx traceback
escapes this module.
"""
from __future__ import annotations

import os

import httpx

from ..state import EvidenceItem

DEFAULT_BASE_URL = "http://127.0.0.1:8000"
TIMEOUT_SECONDS = 5.0


class GstSearchError(Exception):
    """Single typed error for every GST search failure mode."""


def _normalise_hsn(raw: object) -> str | None:
    if raw is None:
        return None
    text = str(raw).strip()
    if not text:
        return None
    # Preserve leading zeros: pad short numeric codes to 4 digits
    # (0405 must never become 405).
    if text.isdigit() and len(text) < 4:
        text = text.zfill(4)
    return text


def _normalise_rate(raw: object) -> str | None:
    if raw is None:
        return None
    if isinstance(raw, (int, float)):
        return f"{float(raw):g}%"
    text = str(raw).strip()
    if not text:
        return None
    return text if text.endswith("%") else f"{text}%"


def _fmt_rate_value(raw: object) -> str | None:
    if raw is None:
        return None
    if isinstance(raw, (int, float)):
        return f"{float(raw):g}%"
    text = str(raw).strip()
    return text if text.endswith("%") else f"{text}%"


def _map_result(row: dict) -> EvidenceItem:
    description = row.get("description")
    hsn = _normalise_hsn(row.get("hsn"))
    gst_rate = _normalise_rate(row.get("gst_rate"))
    notification = row.get("notification")
    schedule = row.get("schedule")
    serial_no = row.get("serial_no")
    score_raw = row.get("score")
    score = float(score_raw) if score_raw is not None else None

    parts = []
    if description:
        parts.append(str(description))
    if hsn:
        parts.append(f"HSN {hsn}")
    if gst_rate:
        parts.append(f"GST {gst_rate}")
    if notification:
        parts.append(f"Notification {notification}")
    text = " — ".join(parts) if parts else "GST entry"

    return EvidenceItem(
        text=text,
        hsn=hsn,
        gst_rate=gst_rate,
        source="gst-rag-api",
        description=str(description) if description is not None else None,
        notification=str(notification) if notification is not None else None,
        schedule=str(schedule) if schedule is not None else None,
        serial_no=str(serial_no) if serial_no is not None else None,
        score=score,
        cgst=_fmt_rate_value(row.get("cgst")),
        sgst=_fmt_rate_value(row.get("sgst")),
        igst=_fmt_rate_value(row.get("igst")),
    )


class GstSearchTool:
    """Thin httpx client for POST /search. Transport injectable for tests."""

    def __init__(
        self,
        base_url: str | None = None,
        transport: httpx.BaseTransport | None = None,
        timeout: float = TIMEOUT_SECONDS,
    ) -> None:
        self.base_url = (
            base_url or os.environ.get("GST_RAG_BASE_URL") or DEFAULT_BASE_URL
        ).rstrip("/")
        self._transport = transport
        self._timeout = timeout

    def search(self, query: str, k: int = 5) -> list[EvidenceItem]:
        url = f"{self.base_url}/search"
        try:
            with httpx.Client(transport=self._transport, timeout=self._timeout) as client:
                response = client.post(url, json={"query": query, "k": k})
        except httpx.TimeoutException as exc:
            raise GstSearchError(
                f"GST search API timed out after {self._timeout:g}s at {self.base_url}. "
                "Is the GST RAG API running? Start it with: "
                "uv run uvicorn api.main:app --port 8000 (in ../gst-rag)"
            ) from exc
        except httpx.HTTPError as exc:
            raise GstSearchError(
                f"GST search API unreachable at {self.base_url} ({type(exc).__name__}). "
                "Is the GST RAG API running? Start it with: "
                "uv run uvicorn api.main:app --port 8000 (in ../gst-rag)"
            ) from exc

        if response.status_code != 200:
            detail = ""
            try:
                detail = str(response.json().get("detail", ""))[:200]
            except Exception:
                detail = response.text[:200]
            raise GstSearchError(
                f"GST search API returned HTTP {response.status_code} from {url}"
                + (f": {detail}" if detail else "")
            )

        try:
            payload = response.json()
        except Exception as exc:
            raise GstSearchError(
                f"GST search API returned invalid JSON from {url}."
            ) from exc

        results = payload.get("results") if isinstance(payload, dict) else None
        if not results:
            raise GstSearchError(
                f"GST search returned no results for query {query!r}."
            )

        return [_map_result(row) for row in results if isinstance(row, dict)]
