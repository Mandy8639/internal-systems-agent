"""Build the static demo snapshot for docs/ (GitHub Pages).

Runs the real workflows and eval runners, freezes the results into
``docs/data.json``, and embeds the same JSON into ``docs/index.html``
between the SNAPSHOT markers so the page renders its data even when
the fetch of data.json fails. No network, no clocks: every number is
recomputed deterministically from the frozen suites.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from internal_systems.components import (  # noqa: E402
    KNOWLEDGE_QA_CONFIG,
    RUNBOOK_ASSIST_CONFIG,
    assemble,
    registry_manifest,
)
from internal_systems.rag import KnowledgeRag  # noqa: E402


def _report(name: str) -> dict:
    return json.loads((ROOT / name / "report.json").read_text(encoding="utf-8"))


def build_snapshot() -> dict:
    rag = KnowledgeRag()
    samples = []
    for query in (
        "How long is the VPN session timeout?",
        "What happens when a severity 1 incident is declared?",
        "How do I expense a team dinner with alcohol?",
        "How many vacation days do new employees get?",
        "How do I book the company private jet?",
    ):
        result = rag.ask(query)
        samples.append(
            {
                "query": query,
                "status": result.status,
                "answer": result.answer,
                "reason": result.reason,
                "citations": result.citations,
                "trace": result.trace.to_dict() if result.trace else None,
            }
        )
    runbook = assemble(RUNBOOK_ASSIST_CONFIG)
    ctx = runbook.run(
        "What happens when a severity 1 incident is declared?", approved=True
    )
    qa = assemble(KNOWLEDGE_QA_CONFIG)
    return {
        "original_eval": _report("eval"),
        "rag_eval": _report("eval_rag"),
        "components_eval": _report("eval_components"),
        "infra_eval": _report("eval_infra"),
        "rag_samples": samples,
        "registry": registry_manifest(),
        "workflows": {
            "knowledge_qa_blocks": [b.name for b in qa.blocks],
            "runbook_assist_blocks": [b.name for b in runbook.blocks],
        },
        "runbook_sample": {
            "query": ctx.query,
            "status": ctx.status,
            "citations": ctx.citations,
            "draft": ctx.draft,
        },
    }


def main() -> None:
    snapshot = build_snapshot()
    payload = json.dumps(snapshot, indent=1, sort_keys=True)
    docs = ROOT / "docs"
    docs.mkdir(exist_ok=True)
    (docs / "data.json").write_text(payload + "\n", encoding="utf-8")
    index = docs / "index.html"
    html = index.read_text(encoding="utf-8")
    embedded = (
        "<!-- SNAPSHOT_BEGIN -->\n"
        '<script id="snapshot" type="application/json">\n'
        + payload
        + "\n</script>\n<!-- SNAPSHOT_END -->"
    )
    new_html, count = re.subn(
        r"<!-- SNAPSHOT_BEGIN -->.*?<!-- SNAPSHOT_END -->",
        lambda _m: embedded,
        html,
        flags=re.DOTALL,
    )
    if count != 1:
        raise SystemExit("snapshot markers not found exactly once in docs/index.html")
    index.write_text(new_html, encoding="utf-8")
    print(f"snapshot written: {len(payload)} bytes")


if __name__ == "__main__":
    main()
