"""CLI: uv run python -m agents.cli "GST rate on butter" [--json]"""
from __future__ import annotations

import argparse
import json
import sys

from .provider import get_provider
from .supervisor import Supervisor


def _print_trace(state) -> None:
    print("\nTrace:")
    print(f"{'step':<6}{'agent':<14}{'duration_ms':<14}{'ok'}")
    print("-" * 44)
    for i, rec in enumerate(state.trace, start=1):
        print(f"{i:<6}{rec.agent:<14}{rec.duration_ms:<14}{str(rec.ok).lower()}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="agents.cli", description="Multi-agent orchestration CLI (M1)")
    parser.add_argument("question", nargs="*", help="Question, e.g. 'GST rate on butter'")
    parser.add_argument("--json", action="store_true", help="Print full TaskState as JSON")
    args = parser.parse_args(argv)

    question = " ".join(args.question).strip()
    if not question:
        print("Error: question must not be empty. Usage: uv run python -m agents.cli \"GST rate on butter\"", file=sys.stderr)
        return 2

    supervisor = Supervisor(provider=get_provider())
    try:
        state = supervisor.run(question)
    except ValueError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2

    if args.json:
        print(json.dumps(state.model_dump(mode="json"), indent=2))
        return 0

    if state.status == "approved":
        print(state.draft)
    else:
        print(f"Failed: {state.failure_reason or state.review_reason or state.status}")
    _print_trace(state)
    return 0 if state.status == "approved" else 1


if __name__ == "__main__":
    raise SystemExit(main())
