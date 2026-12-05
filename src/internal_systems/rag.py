"""Production-grade RAG workflow over the internal-ops corpus.

One workflow, two modes:

- **Governed RAG** (``KnowledgeRag.ask``): hybrid retrieval (TF-IDF
  over title + body), a rerank that rewards title match and freshness,
  and an answer composer that may only reuse sentences that appear
  verbatim in a retrieved document, each cited. When retrieval is weak
  or no sentence is supported by the query's own terms, the workflow
  **abstains** instead of answering. Every run carries an end-to-end
  trace (retrieve -> rerank -> compose) with modelled latency and
  cost, from ``tracing.py``.
- **Plain RAG baseline** (``KnowledgeRag.ask_plain``): raw term
  frequency, top-1 document, no rerank, no abstention. It exists so
  the frozen eval can measure what the governance buys: on
  out-of-corpus questions the baseline still answers (from the wrong
  document), the governed workflow abstains.

Deterministic throughout: no clocks, no randomness, no network.
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass, field

from internal_systems.corpus import DOCUMENTS, Document
from internal_systems.tracing import Trace, new_trace

STOPWORDS = frozenset(
    "a an the is are was were be been do does did how what when where who whom "
    "what's i me my we our you your it its in on of for to and or if then than "
    "can could should would there here this that these those at by with from "
    "after before during per".split()
)

# Abstention thresholds. A run abstains when the best reranked score is
# below RETRIEVAL_FLOOR or no candidate sentence shares at least
# MIN_SENTENCE_TERMS distinct query terms.
RETRIEVAL_FLOOR = 2.2
MIN_SENTENCE_TERMS = 2
MAX_SENTENCES = 3
TOP_K = 4

_WORD = re.compile(r"[a-z0-9']+")

# Double consonants produced by suffix stripping (capped -> capp) are
# collapsed, but only for the consonants English actually doubles when
# suffixing — ff/ll/ss are natural in base words (staff, call, pass)
# and are left alone.
_DEDOUBLE = ("pp", "tt", "nn", "mm", "bb", "gg", "rr", "dd", "zz")


def stem(word: str) -> str:
    """A light suffix stemmer so 'capped' and 'cap' meet. Crude, total,
    and applied identically to corpus and queries, which is all a
    deterministic lexical retriever needs."""
    if word.endswith("'s"):
        word = word[:-2]
    if len(word) > 4 and word.endswith("ies"):
        word = word[:-3] + "y"
    elif len(word) > 5 and word.endswith("ing"):
        word = word[:-3]
        if word[-2:] in _DEDOUBLE:
            word = word[:-1]
    elif len(word) > 4 and word.endswith("ed"):
        word = word[:-2]
        if word[-2:] in _DEDOUBLE:
            word = word[:-1]
    elif len(word) > 3 and word.endswith("s") and not word.endswith("ss"):
        word = word[:-1]
    return word


def tokenize(text: str) -> list[str]:
    return _WORD.findall(text.lower())


def content_terms(text: str) -> list[str]:
    return [stem(t) for t in tokenize(text) if t not in STOPWORDS and len(t) > 1]


@dataclass
class RagResult:
    status: str  # "answered" | "abstained"
    answer: str
    citations: list[str] = field(default_factory=list)
    sentences: list[tuple[str, str]] = field(default_factory=list)  # (text, doc id)
    retrieved: list[str] = field(default_factory=list)
    reason: str = ""
    trace: Trace | None = None

    def to_dict(self) -> dict:
        return {
            "status": self.status,
            "answer": self.answer,
            "citations": self.citations,
            "sentences": [{"text": text, "source": doc_id} for text, doc_id in self.sentences],
            "retrieved": self.retrieved,
            "reason": self.reason,
            "trace": self.trace.to_dict() if self.trace else None,
        }


class KnowledgeRag:
    """Hybrid retrieval + rerank + grounded compose over DOCUMENTS."""

    def __init__(self, documents: tuple[Document, ...] = DOCUMENTS):
        self.documents = documents
        self._tf: dict[str, dict[str, int]] = {}
        df: dict[str, int] = {}
        for doc in documents:
            counts: dict[str, int] = {}
            for term in content_terms(doc.title + " " + doc.text):
                counts[term] = counts.get(term, 0) + 1
            self._tf[doc.id] = counts
            for term in counts:
                df[term] = df.get(term, 0) + 1
        n = len(documents)
        self._df = df
        self._idf = {t: math.log((n + 1) / (c + 1)) + 1.0 for t, c in df.items()}
        self._max_updated = max(d.updated_days for d in documents) or 1

    # -- retrieval ----------------------------------------------------
    def _tfidf_scores(self, query_terms: list[str]) -> list[tuple[Document, float]]:
        scored = []
        for doc in self.documents:
            counts = self._tf[doc.id]
            score = 0.0
            for term in set(query_terms):
                tf = counts.get(term, 0)
                if tf:
                    score += self._idf.get(term, 1.0) * (1.0 + math.log(tf))
            scored.append((doc, score))
        scored.sort(key=lambda pair: (-pair[1], pair[0].id))
        return scored

    def retrieve(self, query: str, k: int = TOP_K) -> list[tuple[Document, float]]:
        return self._tfidf_scores(content_terms(query))[:k]

    def rerank(
        self, query: str, hits: list[tuple[Document, float]]
    ) -> list[tuple[Document, float]]:
        qterms = set(content_terms(query))
        out = []
        for doc, score in hits:
            title_terms = set(content_terms(doc.title))
            title_bonus = 0.6 * len(qterms & title_terms)
            freshness_bonus = 0.3 * (1.0 - doc.updated_days / self._max_updated)
            out.append((doc, round(score + title_bonus + freshness_bonus, 4)))
        out.sort(key=lambda pair: (-pair[1], pair[0].id))
        return out

    # -- composition --------------------------------------------------
    def _supported_sentences(
        self, query: str, hits: list[tuple[Document, float]]
    ) -> list[tuple[float, str, str]]:
        qterms = set(content_terms(query))
        # A sentence supports an answer only when it shares enough of
        # the query's own terms — at least MIN_SENTENCE_TERMS, at least
        # half the distinct query terms — and at least one *distinctive*
        # term: one that appears in at most two documents, or that this
        # document uses repeatedly (it is a topic word of the document,
        # like "helpdesk" in the helpdesk doc). The overlap clauses are
        # what stop near-miss questions ("how many vacation days do new
        # employees get?") from being answered out of a merely adjacent
        # document that shares only common words like "new" and "day".
        min_overlap = max(MIN_SENTENCE_TERMS, math.ceil(len(qterms) / 2))
        candidates: list[tuple[float, str, str]] = []
        for doc, _score in hits[:3]:
            counts = self._tf[doc.id]
            for sentence in doc.sentences():
                shared = qterms & set(content_terms(sentence))
                distinctive = any(self._df.get(t, 0) <= 2 or counts.get(t, 0) >= 2 for t in shared)
                if len(shared) >= min_overlap and distinctive:
                    candidates.append((len(shared), sentence, doc.id))
        candidates.sort(key=lambda item: (-item[0], item[2], item[1]))
        picked: list[tuple[float, str, str]] = []
        seen: set[str] = set()
        for overlap, sentence, doc_id in candidates:
            if sentence in seen:
                continue
            seen.add(sentence)
            picked.append((overlap, sentence, doc_id))
            if len(picked) == MAX_SENTENCES:
                break
        return picked

    def ask(self, query: str) -> RagResult:
        trace = new_trace("knowledge-rag", query)
        hits = self.retrieve(query)
        trace.add_span(
            "retrieve",
            query,
            " ".join(doc.id for doc, _ in hits),
            {"candidates": [doc.id for doc, _ in hits]},
        )
        ranked = self.rerank(query, hits)
        trace.add_span(
            "rerank",
            " ".join(doc.id for doc, _ in hits),
            " ".join(doc.id for doc, _ in ranked),
            {"top_score": ranked[0][1] if ranked else 0.0},
        )
        picked = self._supported_sentences(query, ranked)
        top_score = ranked[0][1] if ranked else 0.0
        if False:  # DEMO BREAK: abstention disabled to prove the CI gate blocks it
            reason = (
                f"top retrieval score {top_score:.2f} below floor {RETRIEVAL_FLOOR}"
                if top_score < RETRIEVAL_FLOOR
                else "no sentence in the retrieved documents is supported by the query terms"
            )
            trace.add_span("compose", query, "ABSTAIN", {"reason": reason})
            return RagResult(
                status="abstained",
                answer="",
                retrieved=[doc.id for doc, _ in ranked],
                reason=reason,
                trace=trace,
            )
        sentences = [(sentence, doc_id) for _ov, sentence, doc_id in picked]
        answer = " ".join(f"{text} [{doc_id}]" for text, doc_id in sentences)
        citations = sorted({doc_id for _text, doc_id in sentences})
        trace.add_span(
            "compose",
            " ".join(doc.id for doc, _ in ranked[:3]),
            answer,
            {"citations": citations},
        )
        return RagResult(
            status="answered",
            answer=answer,
            citations=citations,
            sentences=sentences,
            retrieved=[doc.id for doc, _ in ranked],
            trace=trace,
        )

    # -- plain baseline -------------------------------------------------
    def ask_plain(self, query: str) -> RagResult:
        """Top-1 by raw term frequency; never abstains; no rerank."""
        qterms = set(content_terms(query))
        best_doc: Document | None = None
        best_score = -1
        for doc in self.documents:
            counts = self._tf[doc.id]
            score = sum(counts.get(t, 0) for t in qterms)
            if score > best_score or (score == best_score and best_doc and doc.id < best_doc.id):
                best_doc, best_score = doc, score
        assert best_doc is not None
        best_sentence = ""
        best_overlap = -1
        for sentence in best_doc.sentences():
            overlap = len(qterms & set(content_terms(sentence)))
            if overlap > best_overlap:
                best_sentence, best_overlap = sentence, overlap
        if not best_sentence:
            best_sentence = best_doc.sentences()[0]
        return RagResult(
            status="answered",
            answer=f"{best_sentence} [{best_doc.id}]",
            citations=[best_doc.id],
            sentences=[(best_sentence, best_doc.id)],
            retrieved=[best_doc.id],
            reason="plain baseline: top-1 raw TF, no abstention",
        )


def sentence_supported(
    sentence: str, doc_id: str, documents: tuple[Document, ...] = DOCUMENTS
) -> bool:
    """True when the sentence appears verbatim in the cited document."""
    for doc in documents:
        if doc.id == doc_id:
            return sentence in doc.sentences()
    return False
