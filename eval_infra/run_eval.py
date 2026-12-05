"""Run the frozen IaC eval: the Terraform starter module must validate.

When a terraform binary is available (locally and in CI, where the
terraform job installs one), the case runs the real thing:
``terraform fmt -check``, ``terraform init -backend=false`` and
``terraform validate`` against a scratch copy of the module. When no
binary exists, a structural fallback checks that the module declares
the three resources and keeps its starter framing — and the report
says plainly that the fallback ran, so the weaker evidence is never
passed off as the stronger kind. Exits non-zero on failure.
"""

from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent

REQUIRED_RESOURCES = (
    'resource "aws_s3_bucket" "knowledge_corpus"',
    'resource "aws_sqs_queue" "automation_jobs"',
    'resource "aws_cloudwatch_event_rule" "nightly_reindex"',
)


def load_cases() -> list[dict]:
    cases_path = HERE / "cases.json"
    expected = (HERE / "cases.sha256").read_text(encoding="utf-8").strip()
    actual = hashlib.sha256(cases_path.read_bytes()).hexdigest()
    if actual != expected:
        raise SystemExit(f"IaC case set hash mismatch: {actual} != {expected}")
    return json.loads(cases_path.read_text(encoding="utf-8"))


def structural_check(module: Path) -> tuple[bool, str]:
    main_tf = (module / "main.tf").read_text(encoding="utf-8")
    framing_text = (main_tf + (module / "README.md").read_text(encoding="utf-8")).lower()
    missing = [r for r in REQUIRED_RESOURCES if r not in main_tf]
    framing_ok = "starter" in framing_text and "never been applied" in framing_text
    if missing:
        return False, f"missing resources: {missing}"
    if not framing_ok:
        return False, "starter framing missing from module README"
    return True, "structure and starter framing present"


def terraform_check(module: Path) -> tuple[bool, str]:
    # Scratch space lives under the repo, not the OS temp dir: the AWS
    # provider is ~800 MB and small tmpfs mounts (CI containers, this
    # sandbox) cannot hold it.
    with tempfile.TemporaryDirectory(dir=ROOT, prefix=".infra-eval-") as tmp:
        scratch = Path(tmp) / "module"
        shutil.copytree(module, scratch, ignore=shutil.ignore_patterns(".terraform"))
        for cmd in (
            ["terraform", "fmt", "-check", "-diff"],
            ["terraform", "init", "-backend=false", "-no-color"],
            ["terraform", "validate", "-no-color"],
        ):
            proc = subprocess.run(cmd, cwd=scratch, capture_output=True, text=True, timeout=600)
            if proc.returncode != 0:
                tail = (proc.stdout + proc.stderr).strip().splitlines()[-3:]
                return False, f"{' '.join(cmd)} failed: {' | '.join(tail)}"
    return True, "terraform fmt -check clean; terraform validate succeeded"


def main() -> int:
    cases = load_cases()
    module = ROOT / cases[0]["module"]
    if shutil.which("terraform"):
        ok, detail = terraform_check(module)
        mode = "terraform"
    else:
        ok, detail = structural_check(module)
        mode = "structural-fallback (no terraform binary)"
    report = {
        "total": len(cases),
        "cases_passed": 1 if ok else 0,
        "mode": mode,
        "detail": detail,
        "failures": [] if ok else [cases[0]["id"]],
    }
    (HERE / "report.json").write_text(
        json.dumps(report, indent=1, sort_keys=True) + "\n", encoding="utf-8"
    )
    print(json.dumps(report, indent=1, sort_keys=True))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
