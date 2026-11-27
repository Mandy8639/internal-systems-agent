"""Shared fixtures for the internal-systems tests."""

from __future__ import annotations

import pytest

from internal_systems.agent import SystemsAgent
from internal_systems.inventory import BY_ID


def record_dict(record_id: str) -> dict:
    record = dict(BY_ID[record_id])
    if record.get("schema") is not None:
        record["schema"] = [dict(c) for c in record["schema"]]
    record["facts"] = dict(record.get("facts", {}))
    record["restrictions"] = list(record.get("restrictions", []))
    return record


def clean_case() -> dict:
    """A clean people case: STP-01 and STP-04 both satisfy it."""
    return {
        "id": "IS-T01",
        "category": "clean",
        "requester_id": "REQ-01",
        "requester_name": "Maya Chen",
        "request_text": "How should we automate new-hire intake?",
        "domain": "people",
        "freshness_target_days": 7,
        "records": [record_dict("STP-01"), record_dict("STP-04")],
        "notes": [
            {
                "text": "Record STP-01: New-hire intake. Dependency count 8, "
                "3 upstream systems, 6 manual hours a week, 72% automation "
                "coverage, approval threshold 60.",
                "source": "STP-01",
                "asserts": {
                    "dependency_count": 8,
                    "upstream_systems": 3,
                    "manual_effort_hours": 6,
                    "automation_coverage_pct": 72,
                    "approval_threshold": 60,
                },
            },
            {
                "text": "The corpus lists STP-01 under People Lead Tom Osei.",
                "source": "STP-01",
                "asserts": {"owner": "People Lead Tom Osei"},
            },
        ],
        "claims": [
            {
                "text": "Harbor & Finch has an active systems charter covering this request.",
                "source": "agreement-001",
            }
        ],
        "required_evidence": ["STP-01:schema", "STP-01:freshness"],
        "remediation_needed": [],
        "required_metrics": [],
    }


@pytest.fixture
def agent() -> SystemsAgent:
    return SystemsAgent(mode="stub")
