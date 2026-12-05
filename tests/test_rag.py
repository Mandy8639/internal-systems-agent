"""Tests for the governed RAG workflow and its plain baseline."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from internal_systems.rag import KnowledgeRag, sentence_supported  # noqa: E402

rag = KnowledgeRag()


def test_grounded_answer_is_cited_and_verbatim():
    result = rag.ask("How long is the VPN session timeout?")
    assert result.status == "answered"
    assert "DOC-VPN" in result.citations
    assert result.sentences
    for text, doc_id in result.sentences:
        assert sentence_supported(text, doc_id)


def test_out_of_corpus_question_abstains():
    result = rag.ask("What is the wifi password in the Tokyo office?")
    assert result.status == "abstained"
    assert result.answer == ""


def test_nearmiss_question_abstains():
    result = rag.ask("How many vacation days do new employees get?")
    assert result.status == "abstained"


def test_every_run_has_a_complete_trace():
    for query in (
        "When are expense reports due?",
        "What is the stock price today?",
    ):
        result = rag.ask(query)
        assert result.trace is not None
        assert result.trace.is_complete(("retrieve", "rerank", "compose"))
        assert result.trace.total_cost_usd > 0
        assert result.trace.total_latency_ms > 0


def test_traces_are_deterministic():
    first = rag.ask("When does the code freeze begin?")
    second = rag.ask("When does the code freeze begin?")
    assert first.trace.to_dict() == second.trace.to_dict()
    assert first.answer == second.answer


def test_plain_baseline_answers_when_it_should_abstain():
    baseline = rag.ask_plain("How do I book the company private jet?")
    assert baseline.status == "answered"  # the failure mode governance removes
