"""Reusable component library: versioned blocks, a registry, and
workflows assembled from configuration only.

The library is the enablement pattern in miniature. Each capability
the internal-systems agent needs — retrieval, grounded composition, a
citation gate, an approval gate, an action draft, an audit entry — is
one :class:`Block` class, defined exactly once, registered with a
name, a version and an owner. A workflow is then *configuration*: an
ordered list of block names plus per-block parameters. Assembling a
new workflow never copies code; :func:`assemble` instantiates the
registered classes, so two workflows that name the same block hold
instances of the very same class.

Two workflows ship as configuration in this module:

- ``knowledge-qa`` — retrieval -> compose -> citation gate -> audit.
  The governed RAG question-answerer.
- ``runbook-assist`` — the same retrieval, compose and citation-gate
  blocks, plus the shared approval gate and action-draft blocks:
  it drafts a runbook action for a human approver and produces
  nothing while approval is withheld.

The frozen component eval (``eval_components/``) proves the reuse
claim mechanically: for every block both workflows share, the class
object is identical, and each block class is defined exactly once in
this file.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from internal_systems.rag import KnowledgeRag, sentence_supported
from internal_systems.tracing import new_trace

_RAG = KnowledgeRag()


@dataclass
class Context:
    """The state a workflow carries from block to block."""

    query: str
    approved: bool = False
    ranked: list = field(default_factory=list)
    answer: str = ""
    citations: list[str] = field(default_factory=list)
    sentences: list = field(default_factory=list)
    status: str = "pending"
    reason: str = ""
    draft: str = ""
    audit: list[dict] = field(default_factory=list)
    halted: bool = False


class Block:
    """One reusable capability. Subclasses are defined exactly once."""

    name = "block"
    version = "0.0.0"
    owner = "unassigned"

    def __init__(self, **params):
        self.params = params

    def run(self, ctx: Context, workflow: str) -> Context:
        raise NotImplementedError


class RetrievalBlock(Block):
    name = "retrieval"
    version = "1.0.0"
    owner = "AI and Data Ops"

    def run(self, ctx: Context, workflow: str) -> Context:
        hits = _RAG.retrieve(ctx.query, k=self.params.get("top_k", 4))
        ctx.ranked = _RAG.rerank(ctx.query, hits)
        return ctx


class ComposeBlock(Block):
    name = "compose"
    version = "1.0.0"
    owner = "AI and Data Ops"

    def run(self, ctx: Context, workflow: str) -> Context:
        picked = _RAG._supported_sentences(ctx.query, ctx.ranked)
        top_score = ctx.ranked[0][1] if ctx.ranked else 0.0
        from internal_systems.rag import RETRIEVAL_FLOOR

        if top_score < RETRIEVAL_FLOOR or not picked:
            ctx.status = "abstained"
            ctx.reason = "insufficient supported evidence in the corpus"
            ctx.halted = True
            return ctx
        ctx.sentences = [(s, d) for _ov, s, d in picked]
        ctx.answer = " ".join(f"{text} [{doc_id}]" for text, doc_id in ctx.sentences)
        ctx.citations = sorted({doc_id for _t, doc_id in ctx.sentences})
        ctx.status = "answered"
        return ctx


class CitationGateBlock(Block):
    """Drops any answer whose sentences are not verbatim-supported."""

    name = "citation_gate"
    version = "1.0.0"
    owner = "AI and Data Ops"

    def run(self, ctx: Context, workflow: str) -> Context:
        if ctx.status != "answered":
            return ctx
        unsupported = [
            text for text, doc_id in ctx.sentences if not sentence_supported(text, doc_id)
        ]
        if unsupported:
            ctx.status = "abstained"
            ctx.reason = "citation gate: answer contained unsupported sentences"
            ctx.answer = ""
            ctx.citations = []
            ctx.sentences = []
            ctx.halted = True
        return ctx


class ApprovalGateBlock(Block):
    """Halts the workflow until a human approver approves."""

    name = "approval_gate"
    version = "1.0.0"
    owner = "AI and Data Ops"

    def run(self, ctx: Context, workflow: str) -> Context:
        if not ctx.approved:
            ctx.status = "awaiting_approval"
            ctx.reason = "approval gate: no human approval recorded"
            ctx.halted = True
        return ctx


class ActionDraftBlock(Block):
    """Drafts (never applies) an action from the grounded answer."""

    name = "action_draft"
    version = "1.0.0"
    owner = "AI and Data Ops"

    def run(self, ctx: Context, workflow: str) -> Context:
        sources = ", ".join(ctx.citations)
        ctx.draft = (
            f"DRAFT ACTION for approver review. Request: {ctx.query} "
            f"Grounded guidance: {ctx.answer} "
            f"Sources: {sources}. This draft applies nothing; a human approver decides."
        )
        ctx.status = "drafted"
        return ctx


class AuditBlock(Block):
    name = "audit"
    version = "1.0.0"
    owner = "AI and Data Ops"

    def run(self, ctx: Context, workflow: str) -> Context:
        ctx.audit.append(
            {
                "workflow": workflow,
                "query": ctx.query,
                "status": ctx.status,
                "citations": list(ctx.citations),
                "block": self.name,
            }
        )
        return ctx


REGISTRY: dict[str, type[Block]] = {
    cls.name: cls
    for cls in (
        RetrievalBlock,
        ComposeBlock,
        CitationGateBlock,
        ApprovalGateBlock,
        ActionDraftBlock,
        AuditBlock,
    )
}


def registry_manifest() -> list[dict]:
    """The component library catalogue: name, version, owner, class."""
    return [
        {
            "name": name,
            "version": cls.version,
            "owner": cls.owner,
            "class": f"{cls.__module__}.{cls.__qualname__}",
        }
        for name, cls in sorted(REGISTRY.items())
    ]


@dataclass
class Workflow:
    name: str
    blocks: list[Block]

    def provenance(self) -> list[dict]:
        """Which registered class each block instance actually is."""
        return [
            {
                "block": block.name,
                "class": f"{type(block).__module__}.{type(block).__qualname__}",
                "registered_class": (
                    f"{REGISTRY[block.name].__module__}.{REGISTRY[block.name].__qualname__}"
                ),
                "is_registered_class": type(block) is REGISTRY[block.name],
            }
            for block in self.blocks
        ]

    def run(self, query: str, approved: bool = False) -> Context:
        ctx = Context(query=query, approved=approved)
        trace = new_trace(self.name, query)
        for block in self.blocks:
            before = ctx.status
            ctx = block.run(ctx, self.name)
            trace.add_span(
                "gate" if block.name.endswith("gate") else "compose",
                query,
                f"{block.name}:{ctx.status}",
                {"block": block.name, "status_before": before, "status_after": ctx.status},
            )
            if ctx.halted:
                break
        ctx.audit.append({"trace": trace.to_dict()})
        return ctx


def assemble(config: dict) -> Workflow:
    """Build a workflow from configuration only — no new code paths."""
    blocks = []
    for entry in config["blocks"]:
        cls = REGISTRY[entry["block"]]
        blocks.append(cls(**entry.get("params", {})))
    return Workflow(name=config["name"], blocks=blocks)


KNOWLEDGE_QA_CONFIG: dict = {
    "name": "knowledge-qa",
    "blocks": [
        {"block": "retrieval", "params": {"top_k": 4}},
        {"block": "compose"},
        {"block": "citation_gate"},
        {"block": "audit"},
    ],
}

RUNBOOK_ASSIST_CONFIG: dict = {
    "name": "runbook-assist",
    "blocks": [
        {"block": "retrieval", "params": {"top_k": 4}},
        {"block": "compose"},
        {"block": "citation_gate"},
        {"block": "approval_gate"},
        {"block": "action_draft"},
        {"block": "audit"},
    ],
}
