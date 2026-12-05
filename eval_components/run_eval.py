"""Run the frozen component-library eval.

Two halves:

1. **Behaviour cases** — the config-assembled ``runbook-assist``
   workflow (drafts behind the approval gate, abstains on unsupported
   questions even when approved) and the ``knowledge-qa`` workflow,
   run from the frozen case set (hash-verified before running).
2. **Reuse proof** — the claim the résumé would make is that the
   second workflow was assembled from shared components with no
   copied code paths. That is proven mechanically, not asserted:
   every block in both assembled workflows is an instance of the
   registered class object itself, blocks shared by the two workflows
   are the identical class object in both, and each block class is
   defined exactly once in ``components.py``.

Exits non-zero on any failure, so CI can gate merges on it.
"""

from __future__ import annotations

import hashlib
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT / "src"))

from internal_systems.components import (  # noqa: E402
    KNOWLEDGE_QA_CONFIG,
    REGISTRY,
    RUNBOOK_ASSIST_CONFIG,
    assemble,
)


def load_cases() -> list[dict]:
    cases_path = HERE / "cases.json"
    expected = (HERE / "cases.sha256").read_text(encoding="utf-8").strip()
    actual = hashlib.sha256(cases_path.read_bytes()).hexdigest()
    if actual != expected:
        raise SystemExit(f"component case set hash mismatch: {actual} != {expected}")
    return json.loads(cases_path.read_text(encoding="utf-8"))


def reuse_proof() -> dict:
    qa = assemble(KNOWLEDGE_QA_CONFIG)
    rb = assemble(RUNBOOK_ASSIST_CONFIG)
    qa_prov = {p["block"]: p for p in qa.provenance()}
    rb_prov = {p["block"]: p for p in rb.provenance()}
    shared = sorted(set(qa_prov) & set(rb_prov))
    shared_identical = all(qa_prov[name]["class"] == rb_prov[name]["class"] for name in shared)
    all_registered = all(
        p["is_registered_class"] for p in list(qa_prov.values()) + list(rb_prov.values())
    )
    source = (ROOT / "src" / "internal_systems" / "components.py").read_text(encoding="utf-8")
    defined_once = {}
    for name, cls in REGISTRY.items():
        pattern = rf"^class {cls.__name__}\b"
        defined_once[name] = len(re.findall(pattern, source, flags=re.MULTILINE)) == 1
    config_only = all(
        entry["block"] in REGISTRY
        for config in (KNOWLEDGE_QA_CONFIG, RUNBOOK_ASSIST_CONFIG)
        for entry in config["blocks"]
    )
    return {
        "shared_blocks": shared,
        "shared_block_classes_identical": shared_identical,
        "all_blocks_are_registered_classes": all_registered,
        "each_block_defined_exactly_once": all(defined_once.values()),
        "workflows_assembled_from_config_only": config_only,
        "passed": shared_identical
        and all_registered
        and all(defined_once.values())
        and config_only
        and len(shared) >= 3,
    }


def evaluate(cases: list[dict]) -> dict:
    workflows = {
        "knowledge-qa": assemble(KNOWLEDGE_QA_CONFIG),
        "runbook-assist": assemble(RUNBOOK_ASSIST_CONFIG),
    }
    passed = 0
    failures: list[str] = []
    for case in cases:
        ctx = workflows[case["workflow"]].run(case["query"], approved=case["approved"])
        ok = ctx.status == case["expected_status"] and bool(ctx.draft) == case["expect_draft"]
        if case["expected_doc"] is not None:
            ok = ok and case["expected_doc"] in ctx.citations
        if ok:
            passed += 1
        else:
            failures.append(case["id"])
    proof = reuse_proof()
    return {
        "total": len(cases),
        "cases_passed": passed,
        "failures": failures,
        "reuse_proof": proof,
    }


def main() -> int:
    cases = load_cases()
    report = evaluate(cases)
    (HERE / "report.json").write_text(
        json.dumps(report, indent=1, sort_keys=True) + "\n", encoding="utf-8"
    )
    print(json.dumps(report, indent=1, sort_keys=True))
    perfect = report["cases_passed"] == report["total"] and report["reuse_proof"]["passed"]
    return 0 if perfect else 1


if __name__ == "__main__":
    raise SystemExit(main())
