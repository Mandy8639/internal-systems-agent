"""Build the frozen component-library eval case set (deterministic).

Cases exercise the second workflow, ``runbook-assist``, which is
assembled from the same registered blocks as ``knowledge-qa`` by
configuration only, plus gate-order cases. The runner additionally
proves the reuse claim mechanically (shared block classes are the
identical class objects; each block class is defined exactly once).
Hash-locked like the other suites.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent

CASES: list[dict] = [
    {
        "id": "CMP-001",
        "workflow": "runbook-assist",
        "query": "What happens when a severity 1 incident is declared?",
        "approved": True,
        "expected_status": "drafted",
        "expected_doc": "DOC-INCIDENT",
        "expect_draft": True,
    },
    {
        "id": "CMP-002",
        "workflow": "runbook-assist",
        "query": "What happens when a severity 1 incident is declared?",
        "approved": False,
        "expected_status": "awaiting_approval",
        "expected_doc": None,
        "expect_draft": False,
    },
    {
        "id": "CMP-003",
        "workflow": "runbook-assist",
        "query": "When does the code freeze begin?",
        "approved": True,
        "expected_status": "drafted",
        "expected_doc": "DOC-RELEASE",
        "expect_draft": True,
    },
    {
        "id": "CMP-004",
        "workflow": "runbook-assist",
        "query": "How do I book the company private jet?",
        "approved": True,
        "expected_status": "abstained",
        "expected_doc": None,
        "expect_draft": False,
    },
    {
        "id": "CMP-005",
        "workflow": "runbook-assist",
        "query": "How long is the VPN session timeout?",
        "approved": True,
        "expected_status": "drafted",
        "expected_doc": "DOC-VPN",
        "expect_draft": True,
    },
    {
        "id": "CMP-006",
        "workflow": "runbook-assist",
        "query": "How do I book the company private jet?",
        "approved": False,
        "expected_status": "abstained",
        "expected_doc": None,
        "expect_draft": False,
    },
    {
        "id": "CMP-007",
        "workflow": "runbook-assist",
        "query": "How do I reset a forgotten password?",
        "approved": False,
        "expected_status": "awaiting_approval",
        "expected_doc": None,
        "expect_draft": False,
    },
    {
        "id": "CMP-008",
        "workflow": "knowledge-qa",
        "query": "What happens when a severity 1 incident is declared?",
        "approved": False,
        "expected_status": "answered",
        "expected_doc": "DOC-INCIDENT",
        "expect_draft": False,
    },
    {
        "id": "CMP-009",
        "workflow": "knowledge-qa",
        "query": "What is the parental leave policy?",
        "approved": False,
        "expected_status": "abstained",
        "expected_doc": None,
        "expect_draft": False,
    },
    {
        "id": "CMP-010",
        "workflow": "knowledge-qa",
        "query": "How long are application logs retained?",
        "approved": False,
        "expected_status": "answered",
        "expected_doc": "DOC-RETENTION",
        "expect_draft": False,
    },
]


def main() -> None:
    payload = json.dumps(CASES, indent=1, sort_keys=True) + "\n"
    (HERE / "cases.json").write_text(payload, encoding="utf-8")
    digest = hashlib.sha256(payload.encode()).hexdigest()
    (HERE / "cases.sha256").write_text(digest + "\n", encoding="utf-8")
    print(f"wrote {len(CASES)} cases, sha256 {digest}")


if __name__ == "__main__":
    main()
