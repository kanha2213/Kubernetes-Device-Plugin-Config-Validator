"""Machine-readable report for CI tools (``--format=json``)."""

from __future__ import annotations

import json

from .. import __version__
from ..models import Report


def render(reports: list[Report], exit_code: int, strict: bool = False) -> str:
    document = {
        "tool": "device-validator",
        "version": __version__,
        "strict": strict,
        "exit_code": exit_code,
        "files": [
            {
                "file": r.file_path,
                "fatal": r.fatal,
                "passed": r.passed(strict),
                "rules_evaluated": r.rules_evaluated,
                "summary": {"errors": r.errors, "warnings": r.warnings, "infos": r.infos},
                "findings": [
                    {
                        "rule_id": f.rule_id,
                        "severity": f.severity.value,
                        "path": f.field_path,
                        "message": f.message,
                        "observed": f.observed,
                        "hint": f.hint,
                    }
                    for f in r.findings
                ],
            }
            for r in reports
        ],
    }
    return json.dumps(document, indent=2, ensure_ascii=False)
