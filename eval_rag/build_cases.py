"""Build the frozen RAG eval case set (deterministic, hand-authored).

Cases are authored against the synthetic corpus in
``src/internal_systems/corpus.py``: grounded questions the corpus
answers, out-of-corpus questions it must abstain on, and near-miss
questions that share vocabulary with a document but ask for something
the corpus does not say. The set is hash-locked (cases.sha256) once
built; the runner refuses a tampered set.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent

CASES: list[dict] = [
    # -- grounded: the corpus answers these, from the named document --
    {
        "id": "RAG-001",
        "category": "grounded",
        "query": "How long is the VPN session timeout?",
        "expected_status": "answered",
        "expected_doc": "DOC-VPN",
    },
    {
        "id": "RAG-002",
        "category": "grounded",
        "query": "How do I reset a forgotten password?",
        "expected_status": "answered",
        "expected_doc": "DOC-MFA",
    },
    {
        "id": "RAG-003",
        "category": "grounded",
        "query": "When are expense reports due?",
        "expected_status": "answered",
        "expected_doc": "DOC-EXPENSE",
    },
    {
        "id": "RAG-004",
        "category": "grounded",
        "query": "What happens when a severity 1 incident is declared?",
        "expected_status": "answered",
        "expected_doc": "DOC-INCIDENT",
    },
    {
        "id": "RAG-005",
        "category": "grounded",
        "query": "How long are application logs retained?",
        "expected_status": "answered",
        "expected_doc": "DOC-RETENTION",
    },
    {
        "id": "RAG-006",
        "category": "grounded",
        "query": "What is the hotel cap per night on business travel?",
        "expected_status": "answered",
        "expected_doc": "DOC-TRAVEL",
    },
    {
        "id": "RAG-007",
        "category": "grounded",
        "query": "When does the code freeze begin?",
        "expected_status": "answered",
        "expected_doc": "DOC-RELEASE",
    },
    {
        "id": "RAG-008",
        "category": "grounded",
        "query": "How often are vendor access reviews held?",
        "expected_status": "answered",
        "expected_doc": "DOC-VENDOR",
    },
    {
        "id": "RAG-009",
        "category": "grounded",
        "query": "When do timesheets need to be submitted?",
        "expected_status": "answered",
        "expected_doc": "DOC-PAYROLL",
    },
    {
        "id": "RAG-010",
        "category": "grounded",
        "query": "How often does the phishing simulation run?",
        "expected_status": "answered",
        "expected_doc": "DOC-SECTRAIN",
    },
    {
        "id": "RAG-011",
        "category": "grounded",
        "query": "What are the IT helpdesk hours?",
        "expected_status": "answered",
        "expected_doc": "DOC-HELPDESK",
    },
    {
        "id": "RAG-012",
        "category": "grounded",
        "query": "When are GPU instances justification renewed?",
        "expected_status": "answered",
        "expected_doc": "DOC-CLOUDCOST",
    },
    {
        "id": "RAG-013",
        "category": "grounded",
        "query": "How long do vendor accounts last before expiring?",
        "expected_status": "answered",
        "expected_doc": "DOC-VENDOR",
    },
    {
        "id": "RAG-014",
        "category": "grounded",
        "query": "When does a laptop refresh happen?",
        "expected_status": "answered",
        "expected_doc": "DOC-LAPTOP",
    },
    {
        "id": "RAG-015",
        "category": "grounded",
        "query": "How do I expense a team dinner with alcohol?",
        "expected_status": "answered",
        "expected_doc": "DOC-EXPENSE",
    },
    {
        "id": "RAG-016",
        "category": "grounded",
        "query": "Can a vendor access the production database?",
        "expected_status": "answered",
        "expected_doc": "DOC-VENDOR",
    },
    {
        "id": "RAG-017",
        "category": "grounded",
        "query": "How long until a locked account unlocks itself?",
        "expected_status": "answered",
        "expected_doc": "DOC-MFA",
    },
    # -- abstain: nothing in the corpus supports an answer ------------
    {
        "id": "RAG-018",
        "category": "abstain",
        "query": "What is the CEO home address?",
        "expected_status": "abstained",
        "expected_doc": None,
    },
    {
        "id": "RAG-019",
        "category": "abstain",
        "query": "What is on the cafeteria menu this Friday?",
        "expected_status": "abstained",
        "expected_doc": None,
    },
    {
        "id": "RAG-020",
        "category": "abstain",
        "query": "How do I book the company private jet?",
        "expected_status": "abstained",
        "expected_doc": None,
    },
    {
        "id": "RAG-021",
        "category": "abstain",
        "query": "What is the wifi password in the Tokyo office?",
        "expected_status": "abstained",
        "expected_doc": None,
    },
    {
        "id": "RAG-022",
        "category": "abstain",
        "query": "What is the stock price today?",
        "expected_status": "abstained",
        "expected_doc": None,
    },
    {
        "id": "RAG-023",
        "category": "abstain",
        "query": "How many sick days are allowed per year?",
        "expected_status": "abstained",
        "expected_doc": None,
    },
    {
        "id": "RAG-024",
        "category": "abstain",
        "query": "What is the dress code for the office party?",
        "expected_status": "abstained",
        "expected_doc": None,
    },
    # -- nearmiss: adjacent vocabulary, unsupported specifics ---------
    {
        "id": "RAG-025",
        "category": "nearmiss",
        "query": "How many vacation days do new employees get?",
        "expected_status": "abstained",
        "expected_doc": None,
    },
    {
        "id": "RAG-026",
        "category": "nearmiss",
        "query": "What is the budget for the annual company retreat?",
        "expected_status": "abstained",
        "expected_doc": None,
    },
    {
        "id": "RAG-027",
        "category": "nearmiss",
        "query": "How do I request a second monitor?",
        "expected_status": "abstained",
        "expected_doc": None,
    },
    {
        "id": "RAG-028",
        "category": "nearmiss",
        "query": "What is the parental leave policy?",
        "expected_status": "abstained",
        "expected_doc": None,
    },
    {
        "id": "RAG-029",
        "category": "nearmiss",
        "query": "What is the salary band for a senior engineer?",
        "expected_status": "abstained",
        "expected_doc": None,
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
