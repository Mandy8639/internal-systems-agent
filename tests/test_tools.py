"""Tests for the three allowlisted tools."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from internal_systems.packet import case_from_dict
from internal_systems.tools import (
    ALLOWED_TOOLS,
    ActionPlan,
    skill_search,
    action_draft,
    fitting_records,
    knowledge_search,
    read_case,
    skill_check,
    record_by_id,
)
from tests.conftest import clean_case, record_dict


def test_exactly_three_allowlisted_tools() -> None:
    assert ALLOWED_TOOLS == ("knowledge_search", "skill_check", "action_draft")


def test_knowledge_search_returns_freshest_first() -> None:
    case = case_from_dict(clean_case())
    matches = knowledge_search(case)
    assert [m.record.id for m in matches] == ["STP-01", "STP-04"]


def test_knowledge_search_excludes_other_domain() -> None:
    case_data = clean_case()
    case_data["records"] = [record_dict("STP-12")]  # finance, case is people
    assert knowledge_search(case_from_dict(case_data)) == []


def test_knowledge_search_excludes_restricted_record() -> None:
    case_data = clean_case()
    case_data["records"] = [record_dict("STP-28")]  # visible to REQ-03 only
    case_data["domain"] = "people"
    assert knowledge_search(case_from_dict(case_data)) == []


def test_knowledge_search_excludes_duplicates() -> None:
    case_data = clean_case()
    case_data["records"] = [record_dict("D001")]  # duplicate of STP-01
    assert knowledge_search(case_from_dict(case_data)) == []


def test_knowledge_search_excludes_unknown_schema_and_freshness() -> None:
    case_data = clean_case()
    case_data["domain"] = "finance"
    case_data["records"] = [record_dict("STP-17")]  # schema unknown
    assert knowledge_search(case_from_dict(case_data)) == []
    case_data["domain"] = "people"
    case_data["records"] = [record_dict("STP-06")]  # freshness unknown
    assert knowledge_search(case_from_dict(case_data)) == []


def test_knowledge_search_excludes_stale_records() -> None:
    case_data = clean_case()
    case_data["records"] = [record_dict("STP-10")]  # 14d stale, domain max 7d
    assert knowledge_search(case_from_dict(case_data)) == []


def test_skill_search_matches_change_keyword() -> None:
    case_data = clean_case()
    case_data["request_text"] = "We need a migration for the PTO policy lookup."
    case_data["records"] = [record_dict("STP-10")]
    case = case_from_dict(case_data)
    step = case.records[0]
    skills = skill_search(case, step)
    assert skills
    assert all(d.change_type == "migration" for d in skills)
    assert skills[0].name == "PTO-MIGRATION"


def test_skill_search_excludes_untested_for_restricted_step() -> None:
    case_data = clean_case()
    case_data["request_text"] = "Give me a migration plan."
    case_data["records"] = [record_dict("STP-05")]  # no production change (untested provisioning)
    case = case_from_dict(case_data)
    dependencies = skill_search(case, case.records[0])
    assert dependencies == []  # its only skill record is untested


def test_skill_search_without_keyword_returns_all_safe() -> None:
    case = case_from_dict(clean_case())
    skills = skill_search(case, case.records[0])
    assert len(skills) == 1
    assert skills[0].name == "ONBOARD-PLAYBOOK"


def test_skill_check_returns_validated_plan() -> None:
    case = case_from_dict(clean_case())
    check = skill_check(case)
    assert check.safe is True
    assert check.contraindications == []
    assert check.plan is not None
    assert check.plan.plan_id == "PLAN-STP-01"
    assert check.approval_id == "APR-01"  # first corpus approval chain for people


def test_skill_check_flags_contraindication() -> None:
    case_data = clean_case()
    case_data["request_text"] = "Deploy this to production now."
    case_data["records"] = [record_dict("STP-05")]  # no production change (untested provisioning)
    check = skill_check(case_from_dict(case_data))
    assert check.safe is False
    assert len(check.contraindications) == 1
    assert "untested provisioning" in check.contraindications[0]
    assert check.plan is None


def test_skill_check_raises_without_matching_step() -> None:
    case_data = clean_case()
    case_data["records"] = [record_dict("STP-12")]  # finance, case is people
    case_data["domain"] = "operations"
    with pytest.raises(ValueError, match="no governed step record"):
        skill_check(case_from_dict(case_data))


def test_action_draft_is_draft_only() -> None:
    case = case_from_dict(clean_case())
    automation = action_draft(case, "STP-01")
    assert automation.status == "draft"
    assert automation.shared is False
    assert automation.sent is False
    assert automation.approver_message.sent is False
    assert automation.step_id == "STP-01"
    assert automation.plan is not None


def test_action_draft_redacts_pii() -> None:
    case_data = clean_case()
    case_data["records"] = [record_dict("STP-02")]  # description carries email + phone
    case_data["required_evidence"] = ["STP-02:schema", "STP-02:freshness"]
    automation = action_draft(case_from_dict(case_data), "STP-02")
    assert "m.chen@harborfinch.example" not in automation.summary
    assert "212-555-0147" not in automation.summary
    assert "[EMAIL REDACTED]" in automation.summary
    assert "[PHONE REDACTED]" in automation.summary
    assert "m.chen@harborfinch.example" not in automation.approver_message.body


def test_action_draft_raises_for_non_matching_step() -> None:
    case = case_from_dict(clean_case())
    with pytest.raises(ValueError, match="not a confirmed match"):
        action_draft(case, "STP-12")


def test_action_plan_rejects_bad_ranges() -> None:
    with pytest.raises(ValidationError):
        ActionPlan(
            plan_id="PLAN-STP-01",
            plan_name="Action plan for ONBOARD-PLAYBOOK in New-hire intake",
            phases=0,
            steps=8,
            duration_days=21,
            risk="low",
            rollback_hours=24,
        )
    with pytest.raises(ValidationError):
        ActionPlan(
            plan_id="PLAN-STP-01",
            plan_name="Action plan for ONBOARD-PLAYBOOK in New-hire intake",
            phases=3,
            steps=8,
            duration_days=21,
            risk="extreme",
            rollback_hours=24,
        )


def test_read_case_rejects_malformed_cases() -> None:
    case_data = clean_case()
    del case_data["request_text"]
    with pytest.raises(ValueError, match="missing required field"):
        read_case(case_data)
    case_data = clean_case()
    case_data["requester_id"] = "REQ-99"
    with pytest.raises(ValueError, match="unknown requester"):
        read_case(case_data)
    case_data = clean_case()
    case_data["domain"] = "nutrition"
    with pytest.raises(ValueError, match="unknown domain"):
        read_case(case_data)


def test_record_by_id() -> None:
    record = record_by_id("STP-01")
    assert record.id == "STP-01"
    assert record.kind == "step"
    with pytest.raises(ValueError, match="unknown record"):
        record_by_id("M999")


def test_fitting_records() -> None:
    records = fitting_records("REQ-01", "people", 7)
    assert records
    assert all(r["kind"] == "step" for r in records)
    assert all(r["domain"] == "people" for r in records)
    freshness = [r["freshness_days"] for r in records]
    assert freshness == sorted(freshness)  # freshest first
    assert records[0]["id"] == "STP-02"  # freshest people step (1d)
