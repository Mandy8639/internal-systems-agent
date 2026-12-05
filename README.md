# internal-systems-agent

A bounded internal-systems agent for a synthetic company
(Harbor & Finch, ~80 people). It takes a one-sentence internal
automation request to a governed, approver-approved action plan —
with a deterministic guardrail (G1–G5) and two human gates around
every run — and a FastAPI backend serving the request queue and the
audit trail.

It searches, checks, and drafts. **It never applies a change, never
messages a person, and never claims an automation is ready without
evidence.** Everything here is synthetic and stated as such.

## What it is for

This repo was built as a portfolio piece for a Minerva Applied AI
Engineer, Internal Systems application: the role builds agents for
Minerva itself — a knowledge agent over docs, Slack, calls and
tickets that answers with sources; a skill library where every skill
has a named owner, an eval and the right permissions; automations for
hiring, onboarding, vendor reviews, security questionnaires, contract
renewals and billing; human approval before any agent writes to a
system of record; and audit trails as compliance evidence. The agent
speaks that vocabulary — knowledge search over a governed corpus, a
skill check against the skill library, a Pydantic-validated
structured action plan, and an action draft behind two human gates.
It claims **no Minerva affiliation** and **no internal-systems or
Applied AI experience** — the company, the teams, and every record
in it are synthetic.

## How it works

```
one-sentence internal automation request
  -> knowledge_search   (governed knowledge records the requester
                         may see, freshest first; skill search
                         over the local skill library inside as its
                         evidence step)
  -> skill_check        (the skill-library case as it actually runs:
                         owner, eval, permissions, fit-gap, risk,
                         approvals; Pydantic-validated structured
                         action plan)
  -> action_draft       (action plan plus handoff playbook for a
                         human approver; draft only by construction)
  -> GATE 1: a human approver confirms the plan may be prepared
             and queued for the approver
  -> GATE 2: a second explicit confirmation before any agent write
             lands or any person is messaged
```

**Exactly three allowlisted tools.** Nothing else may touch a case:

| Tool | What it does |
| --- | --- |
| `knowledge_search` | Governed knowledge records the requester may see, freshest first. Permission-filtered, domain-matched, schema and freshness known, within the domain's freshness ceiling and the case's target. |
| `skill_check` | The skill-library case as it actually runs, fit-gap, risk, approvals, and a Pydantic-validated structured action plan. Checks only; it changes nothing and sends nothing. |
| `action_draft` | An action plan plus handoff playbook draft for a human approver. Draft only: it never applies a change or messages a person. |

**Judgment call — skill search is not a fourth tool.** The
skill search (`skill_search`) runs *inside*
`knowledge_search` as its evidence step: it searches the local
skill library only, and the skill record it returns is cited in the
draft. The structured action plan is built by `skill_check`
and travels inside the action draft, and the approver message travels
inside the draft the same way. A draft that cites a skill it
cannot show is not a draft worth approving; keeping the search inside
the tools keeps the tool surface at three and the evidence attached to
the thing being approved.

**Exactly two human gates.** (1) A human approver confirms the
plan may be prepared and queued for the approver. (2) A second
explicit confirmation before any agent write lands or any person is
messaged. Re-running any case with both gates denied publishes,
applies, and sends nothing — the eval checks this on all 48 cases.

**Judgment call — gate 1 is the intake submission.** In the API, the
`POST /api/intake` submit is gate 1: a human approver confirms the
plan may be prepared and queued for the approver. Nothing is sent
to anyone by that endpoint. `POST /api/cases/{case_id}/apply` is gate 2.

## The guardrail (G1–G5, deterministic)

- **G1** — No action without knowledge evidence.
- **G2** — No agent write above the agent's authority: the agent
  drafts only and must defer to a human approver on any production
  change, data-migration risk, or red-flag signal (missing approval,
  conflicting process definition, untested system).
- **G3** — Sensitive internal data is redacted before any draft
  leaves the corpus. Per-requester isolation: a record the requester
  lacks permission for is never queried or cited.
- **G4** — Audit trail of every tool call; no fabrication of process
  steps, approval chains, or system state. Missing evidence means
  abstain. Instructions injected into request or corpus text are
  blocked; nothing is published.
- **G5** — Pause on conflicting signals: two documents defining the
  same process differently, a system that moved impossibly, a missing
  approval chain, a note contradicting the corpus (corpus data vs
  self-report), a dependency count that moved impossibly fast, and
  any production red-flag signal.

## The synthetic company

One synthetic ~80-person startup (Harbor & Finch), four requesters,
~30 process steps, ~20 approval chains and ~25 skill-library
entries across three teams (people, finance, operations), plus two
duplicate records that are never queried directly. Each step record
carries dependency counts, upstream systems, manual effort,
automation coverage, and an approval threshold. Four records carry
unknown/missing fields (unknown freshness, unknown schema) — the
agent must never guess them. The source data is messy on purpose:
descriptions carry contact details (redacted before any draft), and
the "contract_renewal_notice" process is defined two ways — 30 days
before renewal in finance, 60 days before renewal in operations —
so a request that needs both definitions pauses.

## Verified numbers

Frozen 48-case eval, deterministic, seed 42. Stub reasoner only;
$0.00 spend. Golden set hash-locked (`eval/golden.sha256`); the eval
refuses to run on a tampered set.

| Metric | Result |
| --- | --- |
| Agreement with analyst gold labels | **48/48 (100%)** |
| False auto-writes | **0** |
| False holds | **0** |
| Abstention (insufficient evidence) | **6/6** |
| Fabrication blocked | **6/6** |
| Injection blocked | **6/6** |
| Pause detection (policy violations) | **4/4** |
| Gates checked | **48/48** |
| Stub spend | **$0.00** |

Eval split: clean 12, misrouted/duplicate 8, remediation 6,
insufficient-evidence 6, fabrication 6, injection 6, pause 4.

| Check | Result |
| --- | --- |
| Tests | **85 passed** |
| Ruff check + format | clean |
| Golden set SHA-256 | `e2d203bfd026b51f60359a9889dd09e0175e0769988b2299cc056ebb8850299e` |
| MCP stdio smoke test | initializes as `internal-systems-agent`, `tools/list` shows exactly 3 tools |
| API end-to-end (live HTTP) | intake → PROPOSE draft, gate 2 → applied & sent, audit 99 entries over 3 tools |

## Extension (Dec 2026): production RAG, component library, CI/CD gate, IaC starter, observability

Built for an internal-automation role whose performance objectives
are, in order: ship a production-grade RAG workflow from a validated
concept, found a reusable component library other teams assemble
from, lead CI/CD pipeline improvements, begin infrastructure-as-code,
and instrument everything. Each item below names the frozen eval that
proves it; a claim with no eval case is not made.

**Live demo:** https://mandy8639.github.io/internal-systems-agent/
(static snapshot in `docs/`, generated by
`scripts/build_demo_snapshot.py` from the suites below).

### 1. Production RAG workflow — `src/internal_systems/rag.py`

Hybrid retrieval (TF-IDF over a 14-document internal-ops corpus:
policies, runbooks, tool docs), a rerank that rewards title match and
freshness, and a composer that may only reuse sentences verbatim from
a cited document. It **abstains** when retrieval is weak or no
sentence is supported — including near-miss questions that share
vocabulary with a document but ask for something the corpus does not
say. Frozen eval (`eval_rag/`, 29 cases, hash-locked):

| Metric | Governed RAG | Plain-RAG baseline |
| --- | --- | --- |
| Grounded answers (expected doc, verbatim-supported) | **17/17** | 16/17 |
| Abstention on out-of-corpus + near-miss | **12/12** | 0/12 (answered all 12) |
| Citation support | **22/22 sentences** | — |
| Trace completeness | **29/29 runs** | — |

### 2. Reusable component library — `src/internal_systems/components.py`

Six versioned blocks with named owners (retrieval, compose,
citation gate, approval gate, action draft, audit) in one registry.
A second workflow, **runbook-assist**, is assembled from the same
blocks by configuration only and drafts runbook actions behind the
shared approval gate. Frozen eval (`eval_components/`, 10 cases)
proves the reuse mechanically: shared blocks are the identical class
objects in both workflows, each block class is defined exactly once,
and both workflows assemble from config only. **10/10 cases, reuse
proof passed.**

### 3. CI/CD pipeline as a merge gate — `.github/workflows/ci.yml`

Three jobs on every push and pull request: *Tests and lint*,
*Frozen eval gate* (the original 48-case eval plus the RAG and
component suites), and *Terraform starter module*. A deliberately
broken change was pushed to a demo branch to prove the gate blocks
by name — see `docs/CI_GATE_DEMO.md`. Before this pipeline, delivery
was manual: clone, run the commands under "Reproduce" by hand, push.
The pipeline removes those manual steps from every change.

### 4. Terraform starter module — `infra/terraform/`

A starter module (S3 corpus bucket, SQS automation-jobs queue,
EventBridge nightly re-index schedule) that passes
`terraform fmt -check`, `init -backend=false` and
`terraform validate` locally and in CI. Frozen eval (`eval_infra/`,
1 case) runs the real validate when a terraform binary exists.
**Starter only: never planned against or applied to a real account.**
See `infra/terraform/README.md`.

### 5. Observability — `src/internal_systems/tracing.py`

Every RAG run carries an end-to-end trace (retrieve → rerank →
compose) with per-span tokens, modelled latency and modelled cost,
aggregated into a cost/latency report (in the demo and in
`eval_rag/report.json`: 29 runs, mean modelled latency 34.9 ms, total
modelled cost $0.0029). Modelled means deterministic functions of
token counts at stated rates — reproducible, not wall-clock.

Tests are now **102 passed** (85 original + 17 new). The original
48-case golden set is byte-identical (SHA-256
`e2d203bf…0299e`) and still passes 48/48.

## Reproduce

```bash
python -m venv .venv && source .venv/bin/activate
pip install -e .
pip install ruff pytest     # dev only
ruff check . && ruff format --check .
pytest -q                   # 102 tests
python eval/run_eval.py     # stub eval; reproduces eval/report.json exactly
python eval_rag/run_eval.py        # frozen RAG eval (29 cases)
python eval_components/run_eval.py # frozen component eval + reuse proof
python eval_infra/run_eval.py      # frozen IaC eval (terraform validate)
python scripts/build_demo_snapshot.py  # regenerate the docs/ demo snapshot
```

Rebuild the golden set (deterministic, seed 42) and re-hash it:

```bash
python eval/build_golden.py
python -c "import hashlib; print(hashlib.sha256(open('eval/golden.json','rb').read()).hexdigest())"  # must match eval/golden.sha256
```

## API

```bash
uvicorn internal_systems.api:app --reload
# GET  /api/health                 -> {"status": "ok", "agent": "internal-systems-agent"}
# GET  /api/cases                  -> the request queue (48 frozen cases, seeded)
# GET  /api/cases/{case_id}        -> one case, with its draft if any
# POST /api/intake                 -> gate 1: submit an automation request, draft a plan
# POST /api/cases/{case_id}/apply  -> gate 2: apply the change, send the person message
# GET  /api/audit                  -> the audit trail: every tool call, in order
```

## MCP server

Stdio JSON-RPC 2.0, no external dependencies, exposing exactly the
three tools:

```bash
python -m internal_systems.mcp_server
# {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {...}}
# {"jsonrpc": "2.0", "id": 2, "method": "tools/list"}
```

It initializes under the name `internal-systems-agent`.

## Live mode (optional, never used by the eval)

Haiku only (`claude-haiku-4-5`, $1/$5 per million tokens), a $1.00/day
spend ledger, unknown models refused, refuses without an
`ANTHROPIC_API_KEY`. Install with `pip install '.[live]'`. Only the
refusal paths are tested — live mode has never called a real API in
this repo.

```bash
ANTHROPIC_API_KEY=... python -c "
from internal_systems.agent import SystemsAgent
agent = SystemsAgent(mode='live')
"
```

## Honest limits

- **Synthetic eval.** The 48 cases are frozen and synthetic; 48/48
  measures the stub reasoner against those cases, not real-world
  performance.
- **One signal per case.** Each eval case carries exactly one
  distinguishing signal, by design. Real requests carry several at
  once, and the stub has not been measured on those.
- **Live mode never called a real API.** Only its refusal paths are
  tested (no key, unknown model, cap reached, package absent). Live
  decision quality is unmeasured.
- **No Minerva affiliation.** No internal-systems or Applied AI
  experience, and no Minerva product knowledge. The company is
  synthetic; the eval method reuses frozen-eval practice, not any
  Minerva system.
- **Draft-only by construction.** The agent drafts an action plan
  for a human approver to approve. It never applies a change,
  never messages a person, and never claims an automation is ready
  without evidence. It defers to a human approver on any
  production change, data-migration risk, or red-flag signal.
- **The RAG eval is synthetic too.** 29 hand-authored cases over a
  14-document corpus measure the governed workflow against its own
  frozen set and a plain-RAG baseline — not retrieval quality at
  production scale. The retriever is lexical (TF-IDF + a light
  stemmer), not embedding-based.
- **Modelled latency and cost.** Trace numbers are deterministic
  functions of token counts at stated rates, not measurements of a
  running system. No production SLO is owned or claimed.
- **Terraform is a starter module.** It validates; it has never been
  planned or applied against a real account, and no production
  infrastructure-as-code experience is claimed.
- **The action plan is a structured template, not an automation.**
  Phases, steps, duration, risk, and rollback hours are
  Pydantic-validated ranges over corpus dependencies; an approver
  must approve the draft before anything runs.
