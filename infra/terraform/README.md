# Terraform starter module — honest scope

A small starter module that declares the infrastructure shape the
internal-systems automation demo assumes:

- `aws_s3_bucket` — object storage for the knowledge corpus the RAG
  workflow retrieves over (versioning on).
- `aws_sqs_queue` — the automation-jobs queue draft actions wait in.
- `aws_cloudwatch_event_rule` + target — a nightly schedule that
  would trigger a corpus re-index into that queue.

**What this is:** a validated starting point. `terraform fmt -check`,
`terraform init -backend=false` and `terraform validate` run in CI on
every change (see the `terraform` job in `.github/workflows/ci.yml`),
so the module is always syntactically valid and provider-consistent.

**What this is not:** production infrastructure-as-code. The module
has never been planned against or applied to a real AWS account, has
no backend/state configuration, no IAM policies, no environments, and
no drift management. It closes the "has never touched IaC" gap to
"starter module, demonstrated and validated" — nothing more, and the
résumé language must stay at exactly that.
