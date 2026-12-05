"""Tests for the tracing / observability module."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from internal_systems.tracing import new_trace, summarize  # noqa: E402


def test_trace_totals_and_completeness():
    trace = new_trace("demo", "a query")
    trace.add_span("retrieve", "a query", "DOC-1 DOC-2")
    trace.add_span("compose", "DOC-1", "an answer")
    assert trace.is_complete(("retrieve", "compose"))
    assert not trace.is_complete(("retrieve", "rerank"))
    assert trace.total_input_tokens == 3
    assert trace.total_output_tokens == 4
    assert trace.total_cost_usd > 0


def test_duplicate_span_names_break_completeness():
    trace = new_trace("demo", "q")
    trace.add_span("retrieve", "q", "x")
    trace.add_span("retrieve", "q", "y")
    assert not trace.is_complete(("retrieve",))


def test_summarize_aggregates():
    traces = []
    for seed in ("one", "two"):
        trace = new_trace("demo", seed)
        trace.add_span("retrieve", seed, "DOC-1")
        traces.append(trace)
    summary = summarize(traces)
    assert summary["runs"] == 2
    assert summary["total_input_tokens"] == 2
    assert summarize([])["runs"] == 0
