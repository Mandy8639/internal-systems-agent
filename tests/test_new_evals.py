"""The new frozen suites, run as tests: RAG, components, IaC structure.

Each runner verifies its case set's SHA-256 before evaluating, so a
tampered set fails here as loudly as it does in CI.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))


def _load_runner(name: str, directory: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / directory / "run_eval.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_rag_eval_is_perfect_on_the_frozen_set():
    runner = _load_runner("rag_eval", "eval_rag")
    report = runner.evaluate(runner.load_cases())
    assert report["failures"] == []
    assert report["grounded"] == "17/17"
    assert report["abstention"] == "12/12"
    assert report["citation_support"].split("/")[0] == report["citation_support"].split("/")[1]
    assert report["trace_completeness"] == "29/29"


def test_component_eval_and_reuse_proof_pass():
    runner = _load_runner("components_eval", "eval_components")
    report = runner.evaluate(runner.load_cases())
    assert report["failures"] == []
    assert report["cases_passed"] == report["total"]
    assert report["reuse_proof"]["passed"]


def test_terraform_module_structure_and_framing():
    runner = _load_runner("infra_eval", "eval_infra")
    ok, detail = runner.structural_check(ROOT / "infra" / "terraform")
    assert ok, detail
