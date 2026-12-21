"""Model provider interface + deterministic MockProvider (no network, no key).

A real provider can be added later by implementing ModelProvider and
selecting it via the MODEL_PROVIDER environment variable in get_provider().
No API key is hard-coded anywhere.
"""
from __future__ import annotations

import os
import re
from typing import Protocol, runtime_checkable


@runtime_checkable
class ModelProvider(Protocol):
    def generate(self, prompt: str) -> str:
        ...


class MockProvider:
    """Deterministic canned provider for offline M1 runs and tests."""

    name = "mock"

    def generate(self, prompt: str) -> str:
        hsn_match = re.search(r"HSN\s*(\d{4})", prompt)
        rate_match = re.search(r"GST\s*(\d+(?:\.\d+)?%)", prompt, re.IGNORECASE)
        if hsn_match and rate_match:
            return (
                f"The GST rate is {rate_match.group(1)} for the item under "
                f"HSN {hsn_match.group(1)} (mock-generated, fixture evidence)."
            )
        if hsn_match:
            return f"The item falls under HSN {hsn_match.group(1)} (mock-generated)."
        return "Mock response: no specific GST rate found in the evidence provided."


def get_provider() -> ModelProvider:
    """Select provider via MODEL_PROVIDER env var (default: mock)."""
    name = os.environ.get("MODEL_PROVIDER", "mock").strip().lower()
    if name == "mock":
        return MockProvider()
    raise ValueError(
        f"Unknown MODEL_PROVIDER {name!r}. Only 'mock' is available in M1; "
        "real providers are added in a later milestone."
    )
