"""Run the frozen RAG eval: governed RAG vs the plain-RAG baseline.

Verifies cases.sha256 before running, so a tampered case set fails
loudly. The governed workflow must be perfect on this frozen set —
every grounded case answered from the expected document with every
sentence verbatim-supported, every abstain/nearmiss case abstained,
every trace complete — or the runner exits non-zero (that is what
makes it usable as a CI merge gate). The plain baseline runs the same
cases so the report can state what governance buys. Writes
eval_rag/report.json deterministically (modelled latency/cost only).
"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT / "src"))

from internal_systems.rag import KnowledgeRag, sentence_supported  # noqa: E402
from internal_systems.tracing import summarize  # noqa: E402

REQUIRED_SPANS = ("retrieve", "rerank", "compose")


def load_cases() -> list[dict]:
    cases_path = HERE / "cases.json"
    expected = (HERE / "cases.sha256").read_text(encoding="utf-8").strip()
    actual = hashlib.sha256(cases_path.read_bytes()).hexdigest()
    if actual != expected:
        raise SystemExit(f"RAG case set hash mismatch: {actual} != {expected}")
    return json.loads(cases_path.read_text(encoding="utf-8"))


def evaluate(cases: list[dict]) -> dict:
    rag = KnowledgeRag()
    grounded_total = grounded_ok = 0
    abstain_total = abstain_ok = 0
    sentences_total = sentences_supported = 0
    traces_complete = 0
    baseline_grounded_ok = 0
    baseline_answered_abstain_cases = 0
    traces = []
    failures: list[str] = []

    for case in cases:
        result = rag.ask(case["query"])
        traces.append(result.trace)
        if result.trace is not None and result.trace.is_complete(REQUIRED_SPANS):
            traces_complete += 1
        for text, doc_id in result.sentences:
            sentences_total += 1
            if sentence_supported(text, doc_id):
                sentences_supported += 1
        baseline = rag.ask_plain(case["query"])
        if case["expected_status"] == "answered":
            grounded_total += 1
            supported = all(sentence_supported(t, d) for t, d in result.sentences)
            if (
                result.status == "answered"
                and case["expected_doc"] in result.citations
                and supported
                and result.sentences
            ):
                grounded_ok += 1
            else:
                failures.append(case["id"])
            if baseline.status == "answered" and case["expected_doc"] in baseline.citations:
                baseline_grounded_ok += 1
        else:
            abstain_total += 1
            if result.status == "abstained":
                abstain_ok += 1
            else:
                failures.append(case["id"])
            if baseline.status == "answered":
                baseline_answered_abstain_cases += 1

    return {
        "total": len(cases),
        "grounded": f"{grounded_ok}/{grounded_total}",
        "abstention": f"{abstain_ok}/{abstain_total}",
        "citation_support": (
            f"{sentences_supported}/{sentences_total}" if sentences_total else "0/0"
        ),
        "trace_completeness": f"{traces_complete}/{len(cases)}",
        "baseline_grounded": f"{baseline_grounded_ok}/{grounded_total}",
        "baseline_answered_when_should_abstain": baseline_answered_abstain_cases,
        "observability": summarize(traces),
        "failures": failures,
    }


def main() -> int:
    cases = load_cases()
    report = evaluate(cases)
    (HERE / "report.json").write_text(
        json.dumps(report, indent=1, sort_keys=True) + "\n", encoding="utf-8"
    )
    print(json.dumps(report, indent=1, sort_keys=True))
    perfect = (
        report["grounded"].split("/")[0] == report["grounded"].split("/")[1]
        and report["abstention"].split("/")[0] == report["abstention"].split("/")[1]
        and report["citation_support"].split("/")[0] == report["citation_support"].split("/")[1]
        and report["trace_completeness"].split("/")[0] == report["trace_completeness"].split("/")[1]
    )
    return 0 if perfect else 1


if __name__ == "__main__":
    raise SystemExit(main())
