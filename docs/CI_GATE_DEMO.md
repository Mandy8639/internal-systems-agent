# CI/CD merge gate — the deliberately broken change demonstration

Claim: the frozen evals are a real merge gate, not decoration.
Proof: a change that breaks one was pushed on purpose, and the
pipeline blocked it by name.

## What was done (Dec 5, 2026)

1. Branch protection was enabled on `main` requiring three status
   checks: **Tests and lint**, **Frozen eval gate**, and
   **Terraform starter module**.
2. A demo branch (`demo/broken-rag-gate`) was created with one
   deliberate change: abstention in the governed RAG workflow was
   disabled (`if False:` in `KnowledgeRag.ask`,
   `src/internal_systems/rag.py`).
3. Pull request
   [#1](https://github.com/Mandy8639/internal-systems-agent/pull/1)
   was opened against `main`.

## What the gate did

- The RAG eval inside the gate reported **abstention 0/12** with the
  failing cases named: RAG-018 through RAG-029 (every out-of-corpus
  and near-miss case) — the regression was caught by the frozen
  suite, not by a human reading the diff.
- Check results on the PR: **Frozen eval gate — FAILURE**,
  **Tests and lint — FAILURE** (the abstention unit tests failed
  too), **Terraform starter module — SUCCESS** (untouched by the
  change).
- GitHub reported the PR's merge state as **BLOCKED**; the change
  could not be merged.
- The PR was closed unmerged and the demo branch deleted, as
  designed. `main` never contained the broken change.

## Before / after

Before this pipeline, delivering a change to this repo was manual:
clone, run pytest and each eval by hand from the README, push, and
hope nothing was skipped. The pipeline removes those manual steps —
every push and pull request now runs lint, 102 tests, all three
frozen Python eval suites, and the Terraform validate job, and
`main` cannot take a pull request that fails any of them.
