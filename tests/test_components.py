"""Tests for the component library and the config-assembled workflows."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from internal_systems.components import (  # noqa: E402
    KNOWLEDGE_QA_CONFIG,
    REGISTRY,
    RUNBOOK_ASSIST_CONFIG,
    assemble,
    registry_manifest,
)


def test_registry_manifest_is_complete():
    manifest = registry_manifest()
    assert {entry["name"] for entry in manifest} == set(REGISTRY)
    for entry in manifest:
        assert entry["version"] and entry["owner"]


def test_shared_blocks_are_the_same_class_objects():
    qa = assemble(KNOWLEDGE_QA_CONFIG)
    rb = assemble(RUNBOOK_ASSIST_CONFIG)
    qa_classes = {b.name: type(b) for b in qa.blocks}
    rb_classes = {b.name: type(b) for b in rb.blocks}
    shared = set(qa_classes) & set(rb_classes)
    assert len(shared) >= 3
    for name in shared:
        assert qa_classes[name] is rb_classes[name]
        assert qa_classes[name] is REGISTRY[name]


def test_runbook_assist_drafts_only_behind_approval():
    workflow = assemble(RUNBOOK_ASSIST_CONFIG)
    query = "What happens when a severity 1 incident is declared?"
    denied = workflow.run(query, approved=False)
    assert denied.status == "awaiting_approval"
    assert denied.draft == ""
    approved = workflow.run(query, approved=True)
    assert approved.status == "drafted"
    assert "DOC-INCIDENT" in approved.citations
    assert approved.draft


def test_runbook_assist_abstains_before_the_gate_on_unsupported():
    workflow = assemble(RUNBOOK_ASSIST_CONFIG)
    ctx = workflow.run("How do I book the company private jet?", approved=True)
    assert ctx.status == "abstained"
    assert ctx.draft == ""


def test_knowledge_qa_workflow_answers_and_abstains():
    workflow = assemble(KNOWLEDGE_QA_CONFIG)
    answered = workflow.run("How long are application logs retained?")
    assert answered.status == "answered"
    assert "DOC-RETENTION" in answered.citations
    abstained = workflow.run("What is the parental leave policy?")
    assert abstained.status == "abstained"
