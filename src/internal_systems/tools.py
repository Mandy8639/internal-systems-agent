"""The three allowlisted tools. Nothing else may touch a case.

1. knowledge_search — governed system-corpus records the requester
   may see, freshest first. Skill search over the local skill library
   runs inside it as its evidence step (``skill_search``, a helper,
   not a tool): it finds skill-library records for the request over
   governed data only, so the draft is the only place a skill can be
   cited from.
2. skill_check — the approval chain for the case's domain,
   fit-gap, risk, approvals, and a Pydantic-validated structured
   action plan. Checks only; it changes no system and sends
   nothing.
3. action_draft — an action plan plus a handoff playbook
   draft for a human approver to approve. Draft only: it never
   applies a system change, never messages a person, and never claims
   an automation is ready without evidence. The structured action
   plan travels inside the draft, and the approver message travels inside
   the draft too.

The skill search and the skill check are helpers of the tools,
not a fourth tool: keeping the tool surface at three keeps the evidence
attached to the thing being approved.
"""

from __future__ import annotations

from dataclasses import dataclass

from pydantic import BaseModel, Field

from internal_systems import guardrail
from internal_systems.inventory import APPROVALS, RECORDS, SKILL_RECORDS
from internal_systems.packet import (
    Case,
    Record,
    case_from_dict,
    record_from_dict,
    record_to_dict,
)

ALLOWED_TOOLS = (
    "knowledge_search",
    "skill_check",
    "action_draft",
)

MESSAGE_PURPOSES = (
    "request_approval",
    "request_info",
    "escalation_notice",
)

# Request words that mark a production-change intent. A step whose
# restrictions forbid production changes gets a contraindication, not a
# action plan, when the request asks for one.
PRODUCTION_KEYWORDS = (
    "production",
    "go-live",
    "go live",
    "cutover",
)

# Request words mapped to the change type they ask about.
CHANGE_KEYWORDS = {
    "migration": "migration",
    "migrate": "migration",
    "integration": "integration",
    "integrate": "integration",
    "report": "report",
    "reporting": "report",
    "workflow": "workflow",
    "playbook": "playbook",
    "onboarding": "playbook",
    "renewal": "report",
    "questionnaire": "report",
    "provisioning": "report",
    "billing": "migration",
    "template": "template",
    "enhancement": "enhancement",
    "enhance": "enhancement",
}


@dataclass(frozen=True)
class StepMatch:
    """One step record that can satisfy the case, with its source."""

    record: Record
    source: str


@dataclass(frozen=True)
class SkillRecord:
    """One skill-library record from the local corpus."""

    id: str
    name: str
    change_type: str
    complexity: int
    tested: bool
    step: str


class ActionPlan(BaseModel):
    """A structured action plan. Pydantic-validated: ranges are
    enforced here, and the agent only ever plans around a skill
    the skill search returned for this step."""

    plan_id: str
    plan_name: str
    phases: int = Field(ge=1, le=6)
    steps: int = Field(ge=1, le=30)
    duration_days: int = Field(ge=1, le=90)
    risk: str = Field(pattern="^(low|moderate|high)$")
    rollback_hours: int = Field(ge=1, le=72)


@dataclass(frozen=True)
class SkillCheck:
    """The result of skill_check. Check only: it changes no system
    and sends nothing. ``plan`` is None when the request is
    contraindicated or no safe skill exists."""

    approval_id: str
    approval_name: str
    contraindications: list[str]
    safe: bool
    plan: ActionPlan | None


@dataclass(frozen=True)
class Draft:
    """A drafted message to the step's approver. ``sent`` is
    always False: it sends nothing."""

    to_approver: str
    to_requester_id: str
    purpose: str
    subject: str
    body: str
    sent: bool = False


@dataclass(frozen=True)
class ActionDraft:
    """A drafted action plan plus handoff playbook. Status is
    always 'draft': it applies no system change and messages no
    person.

    ``shared`` and ``sent`` are always False on the draft itself —
    only human confirmations (gates 1 and 2) may flip them on the agent
    result. The action is draft-only by construction: it cites
    knowledge evidence only, and any production change, data-migration
    risk or red-flag signal pauses the run before a draft is ever built.
    """

    step_id: str
    requester_id: str
    summary: str
    plan: ActionPlan | None
    approval_id: str
    steps: list[str]
    approver_message: Draft
    status: str = "draft"
    shared: bool = False
    sent: bool = False


def knowledge_search(case: Case) -> list[StepMatch]:
    """Tool 1: step records that can satisfy the case, freshest first.

    A record matches only when every fact is known and passes: it is a
    step record, visible to the case's requester (per-requester
    isolation), its domain matches, its schema and freshness are known,
    and its freshness is within its domain's ceiling and the case's
    target. Unknown facts exclude the record (G3) rather than being
    guessed.
    """
    matches = []
    for record in case.records:
        if record.kind != "step":
            continue
        if record.visible_to not in ("shared", case.requester_id):
            continue
        if record.domain != case.domain:
            continue
        if record.duplicate_of is not None:
            continue
        if record.schema is None or record.freshness_days is None:
            continue
        if record.freshness_days > guardrail.DOMAIN_MAX_STALENESS[record.domain]:
            continue
        if record.freshness_days > case.freshness_target_days:
            continue
        matches.append(StepMatch(record=record, source=record.id))
    matches.sort(key=lambda match: (match.record.freshness_days or 0, match.record.id))
    return matches


def skill_search(case: Case, step: Record) -> list[SkillRecord]:
    """Skill search over the local skill library (helper, not a tool).

    Skill-library records are matched by change-type keywords in the
    request; with no keyword every skill on the step is a candidate.
    Untested skill-library records are excluded for a step whose restrictions
    forbid them. The search never invents a skill: it returns only
    rows from the corpus.
    """
    request = case.request_text.lower()
    wanted = {ctype for word, ctype in CHANGE_KEYWORDS.items() if word in request}
    untested_forbidden = any("untested" in r.lower() for r in step.restrictions)
    results = []
    for data in SKILL_RECORDS:
        facts = data["facts"]
        if facts["step"] != step.id:
            continue
        if wanted and facts["change_type"] not in wanted:
            continue
        if untested_forbidden and not facts["tested"]:
            continue
        results.append(
            SkillRecord(
                id=data["id"],
                name=data["name"],
                change_type=facts["change_type"],
                complexity=facts["complexity"],
                tested=facts["tested"],
                step=facts["step"],
            )
        )
    results.sort(key=lambda code: (code.complexity, code.id))
    return results


def _approval_for_domain(case: Case) -> dict | None:
    """The approval record in the case for the case's domain, if any."""
    for record in case.records:
        if record.kind == "approval" and record.domain == case.domain:
            return {
                "id": record.id,
                "name": record.name,
                "facts": record.facts,
            }
    return None


def skill_check(case: Case) -> SkillCheck:
    """Tool 2: the approval chain, fit-gap, risk, approvals, and a
    Pydantic-validated structured action plan.

    The check runs only on a case with a matching governed step
    record. It checks only: it changes no system and sends nothing. A
    request that asks for a production change a step restriction
    forbids is a contraindication, and the plan is withheld.
    """
    matches = knowledge_search(case)
    if not matches:
        raise ValueError("no governed step record matches this case")
    step = matches[0].record
    approval = _approval_for_domain(case)
    if approval is None:
        defaults = [a for a in APPROVALS if a["domain"] == case.domain]
        if not defaults:
            raise ValueError(f"no approval chain for domain {case.domain!r}")
        approval = {"id": defaults[0]["id"], "name": defaults[0]["name"], "facts": {}}
    request = case.request_text.lower()
    contraindications = []
    if any(keyword in request for keyword in PRODUCTION_KEYWORDS):
        for restriction in step.restrictions:
            if "no production change" in restriction.lower():
                contraindications.append(f"Production change is contraindicated: {restriction}.")
    plan = None
    if not contraindications:
        skills = skill_search(case, step)
        if skills:
            best = skills[0]
            coverage = step.facts.get("automation_coverage_pct") or 0
            risk = "low" if coverage >= 90 else "moderate" if coverage >= 80 else "high"
            plan = ActionPlan(
                plan_id=f"PLAN-{step.id}",
                plan_name=f"Action plan for {best.name} in {step.name}",
                phases=3,
                steps=4 + best.complexity,
                duration_days=14 + best.complexity,
                risk=risk,
                rollback_hours=24,
            )
    return SkillCheck(
        approval_id=approval["id"],
        approval_name=approval["name"],
        contraindications=contraindications,
        safe=not contraindications,
        plan=plan,
    )


def approver_message(case: Case, step: Record, purpose: str) -> Draft:
    """Build a message draft to the step's approver. It is never sent.

    The body cites corpus facts only — never a fact the corpus does
    not know — and any sensitive data quoted from the record is redacted
    before the draft leaves the corpus (G3).
    """
    if purpose not in MESSAGE_PURPOSES:
        raise ValueError(f"unknown message purpose: {purpose!r}")
    description = guardrail.redact_pii(step.description)
    if purpose == "request_approval":
        subject = f"Action plan to approve — {step.name} ({step.id})"
        body = (
            f"Hello {step.owner}, please review this action plan draft for "
            f"{case.requester_name} ('{case.request_text}'). "
            f"Corpus note: {description} The draft changes no system until "
            "you confirm it — nothing is sent to a person until a second "
            "confirmation. "
            f"Freshness target: {case.freshness_target_days}d."
        )
    elif purpose == "request_info":
        subject = f"More information needed — {step.name} ({step.id})"
        body = (
            f"Hello {step.owner}, we need one more detail to draft an "
            f"action plan for {case.requester_name} ('{case.request_text}'). "
            f"Corpus note: {description} Could you confirm which approval "
            "chain this should follow?"
        )
    else:  # escalation_notice
        subject = f"Escalation — {step.name} ({step.id})"
        body = (
            f"Hello {step.owner}, {step.id} ({step.name}) has been "
            "escalated to a human approver for review. "
            f"Corpus note: {description} We will update you once they have "
            "looked at it."
        )
    return Draft(
        to_approver=step.owner,
        to_requester_id=case.requester_id,
        purpose=purpose,
        subject=subject,
        body=body,
    )


def action_draft(case: Case, step_id: str) -> ActionDraft:
    """Tool 3: draft an action plan plus handoff playbook for one
    matching step.

    The draft is a draft: it applies no system change and messages no
    person. Only a step returned by knowledge_search may be drafted.
    The structured action plan travels inside the draft (built by
    skill_check), and the approver message travels inside the draft too.
    """
    matches = {match.record.id: match for match in knowledge_search(case)}
    if step_id not in matches:
        raise ValueError(f"step {step_id!r} is not a confirmed match for this case")
    step = matches[step_id].record
    check = skill_check(case)
    steps = [
        f"Answer the request with the governed step record {step.id} "
        f"({step.name}): {step.facts.get('dependency_count')} dependencies, "
        f"{step.facts.get('upstream_systems')} upstream systems, "
        f"{step.facts.get('automation_coverage_pct')}% automation coverage, "
        f"{step.facts.get('manual_effort_hours')} manual hours a week.",
    ]
    if check.plan is not None:
        steps.append(
            f"Structured action plan (Pydantic-validated): "
            f"{check.plan.plan_name} ({check.plan.plan_id}), "
            f"{check.plan.phases} phases, {check.plan.steps} steps, "
            f"{check.plan.duration_days} days, {check.plan.risk} risk."
        )
    steps.append(f"Approval chain followed: {check.approval_name} ({check.approval_id}).")
    steps.append(
        "Handoff playbook draft: rollout steps, team onboarding, "
        "and adoption signals to surface, for the approver to adapt."
    )
    if step.requires:
        steps.append(f"Pre-change step (human): {step.requires}")
    steps.append(
        "Approver confirmation required before sharing with the team, "
        "and a second confirmation before any system change is applied or "
        "any person message is sent."
    )
    summary = guardrail.redact_pii(step.description)
    return ActionDraft(
        step_id=step.id,
        requester_id=case.requester_id,
        summary=summary,
        plan=check.plan,
        approval_id=check.approval_id,
        steps=steps,
        approver_message=approver_message(case, step, "request_approval"),
    )


def read_case(data: dict) -> Case:
    """Load and validate a case. Raises ValueError if malformed."""
    return case_from_dict(data)


def record_by_id(record_id: str) -> Record:
    """Look a corpus record up by id (for tests and the MCP server)."""
    for data in RECORDS:
        if data["id"] == record_id:
            return record_from_dict(data)
    raise ValueError(f"unknown record: {record_id!r}")


def fitting_records(requester_id: str, domain: str, freshness_target_days: int) -> list[dict]:
    """Records that can satisfy a request, with every fact known."""
    case = case_from_dict(
        {
            "id": "IS-FIT",
            "category": "clean",
            "requester_id": requester_id,
            "requester_name": "fit check",
            "request_text": "fit check",
            "domain": domain,
            "freshness_target_days": freshness_target_days,
            "records": [
                {
                    **r,
                    "schema": None if r.get("schema") is None else [dict(c) for c in r["schema"]],
                }
                for r in RECORDS
            ],
        }
    )
    return [record_to_dict(m.record) for m in knowledge_search(case)]
