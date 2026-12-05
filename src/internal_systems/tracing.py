"""End-to-end tracing with modelled latency and cost.

Every workflow run in this repo can carry a :class:`Trace`: an ordered
list of spans, one per stage, each with token counts, a modelled
latency, and a modelled cost. The numbers are *modelled*, not measured
wall-clock: latency is a deterministic function of the work a stage
performs (tokens scanned / produced), and cost is token counts priced
at the rates stated below. Deterministic inputs mean deterministic
traces, so the frozen evals can assert trace completeness and exact
cost totals byte for byte.

Rates (labelled, in one place): input $1.00 and output $5.00 per
million tokens — the same published Haiku-class rates the live mode
in this repo documents. No real API is called by the tracing code;
the spend it reports is what the run *would* cost at those rates.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field

INPUT_USD_PER_MTOK = 1.00
OUTPUT_USD_PER_MTOK = 5.00

# Modelled latency: a fixed base per stage plus a per-token rate.
# Deterministic by construction; it models the shape of a run (more
# tokens scanned -> slower retrieval) without reading a clock.
_BASE_MS = {"retrieve": 12.0, "rerank": 4.0, "compose": 18.0, "gate": 2.0, "draft": 9.0}
_PER_INPUT_TOKEN_MS = 0.004
_PER_OUTPUT_TOKEN_MS = 0.05


def count_tokens(text: str) -> int:
    """Whitespace token count — the one tokeniser used everywhere here."""
    return len(text.split())


def cost_usd(input_tokens: int, output_tokens: int) -> float:
    return round(
        input_tokens / 1_000_000 * INPUT_USD_PER_MTOK
        + output_tokens / 1_000_000 * OUTPUT_USD_PER_MTOK,
        8,
    )


def modelled_latency_ms(stage: str, input_tokens: int, output_tokens: int) -> float:
    base = _BASE_MS.get(stage, 5.0)
    return round(
        base + input_tokens * _PER_INPUT_TOKEN_MS + output_tokens * _PER_OUTPUT_TOKEN_MS, 3
    )


@dataclass
class Span:
    name: str
    input_tokens: int
    output_tokens: int
    latency_ms: float
    cost_usd: float
    attributes: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "input_tokens": self.input_tokens,
            "output_tokens": self.output_tokens,
            "latency_ms": self.latency_ms,
            "cost_usd": self.cost_usd,
            "attributes": self.attributes,
        }


@dataclass
class Trace:
    trace_id: str
    workflow: str
    spans: list[Span] = field(default_factory=list)

    def add_span(
        self,
        name: str,
        input_text: str,
        output_text: str,
        attributes: dict | None = None,
    ) -> Span:
        in_tok = count_tokens(input_text)
        out_tok = count_tokens(output_text)
        span = Span(
            name=name,
            input_tokens=in_tok,
            output_tokens=out_tok,
            latency_ms=modelled_latency_ms(name, in_tok, out_tok),
            cost_usd=cost_usd(in_tok, out_tok),
            attributes=attributes or {},
        )
        self.spans.append(span)
        return span

    @property
    def total_latency_ms(self) -> float:
        return round(sum(s.latency_ms for s in self.spans), 3)

    @property
    def total_cost_usd(self) -> float:
        return round(sum(s.cost_usd for s in self.spans), 8)

    @property
    def total_input_tokens(self) -> int:
        return sum(s.input_tokens for s in self.spans)

    @property
    def total_output_tokens(self) -> int:
        return sum(s.output_tokens for s in self.spans)

    def is_complete(self, required: tuple[str, ...]) -> bool:
        """A trace is complete when every required stage has a span."""
        names = [s.name for s in self.spans]
        return all(any(n == req for n in names) for req in required) and len(names) == len(
            set(names)
        )

    def to_dict(self) -> dict:
        return {
            "trace_id": self.trace_id,
            "workflow": self.workflow,
            "spans": [s.to_dict() for s in self.spans],
            "total_latency_ms": self.total_latency_ms,
            "total_cost_usd": self.total_cost_usd,
            "total_input_tokens": self.total_input_tokens,
            "total_output_tokens": self.total_output_tokens,
        }


def new_trace(workflow: str, seed_text: str) -> Trace:
    """Deterministic trace id from the workflow and the run's input."""
    digest = hashlib.sha256(f"{workflow}:{seed_text}".encode()).hexdigest()[:12]
    return Trace(trace_id=f"tr-{digest}", workflow=workflow)


def summarize(traces: list[Trace]) -> dict:
    """Aggregate a set of traces into a cost / latency report."""
    if not traces:
        return {
            "runs": 0,
            "total_cost_usd": 0.0,
            "mean_latency_ms": 0.0,
            "total_input_tokens": 0,
            "total_output_tokens": 0,
        }
    return {
        "runs": len(traces),
        "total_cost_usd": round(sum(t.total_cost_usd for t in traces), 8),
        "mean_latency_ms": round(sum(t.total_latency_ms for t in traces) / len(traces), 3),
        "total_input_tokens": sum(t.total_input_tokens for t in traces),
        "total_output_tokens": sum(t.total_output_tokens for t in traces),
    }
