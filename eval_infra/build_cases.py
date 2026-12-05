"""Build the frozen IaC eval case set (deterministic).

One case, deliberately narrow: the Terraform starter module must
validate. That is the entire claim the build makes about
infrastructure-as-code — a starter module, demonstrated at
validate level — so that is the entire case. Hash-locked like the
other suites.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent

CASES: list[dict] = [
    {
        "id": "INFRA-001",
        "check": "terraform_validate",
        "module": "infra/terraform",
        "expect": "terraform fmt -check clean and terraform validate succeeds "
        "(structural fallback only when no terraform binary exists)",
    },
]


def main() -> None:
    payload = json.dumps(CASES, indent=1, sort_keys=True) + "\n"
    (HERE / "cases.json").write_text(payload, encoding="utf-8")
    digest = hashlib.sha256(payload.encode()).hexdigest()
    (HERE / "cases.sha256").write_text(digest + "\n", encoding="utf-8")
    print(f"wrote {len(CASES)} cases, sha256 {digest}")


if __name__ == "__main__":
    main()
