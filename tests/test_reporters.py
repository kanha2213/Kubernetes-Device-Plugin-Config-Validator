"""Reporter tests. Text output is compared with approved "golden" files.

To refresh the golden files after an intentional format change:
    UPDATE_GOLDEN=1 pytest tests/test_reporters.py
then review the diff before committing.
"""

import json
import os

import pytest

from device_validator.cli import validate_file
from device_validator.models import Finding, Report, Severity
from device_validator.reporters import json as json_reporter
from device_validator.reporters import text
from device_validator.rules import get_profile

RULES = get_profile("intel-gpu")
GOLDEN_CASES = [
    "fixtures/valid/intel_gpu_full.yaml",
    "fixtures/invalid/wrong_types.yaml",
    "fixtures/invalid/missing_keys.yaml",
    "fixtures/invalid/warnings_only.yaml",
    "fixtures/invalid/secrets.yaml",
    "fixtures/malformed/broken_indent.yaml",
]


def golden_name(case: str) -> str:
    return case.split("/", 1)[1].replace("/", "__").rsplit(".", 1)[0] + ".txt"


@pytest.mark.parametrize("case", GOLDEN_CASES)
def test_text_report_matches_golden(in_tests_dir, case):
    output = text.render([validate_file(case, RULES, 1024 * 1024, verbose=False)]) + "\n"
    golden = in_tests_dir / "golden" / golden_name(case)
    if os.environ.get("UPDATE_GOLDEN"):
        golden.write_text(output, encoding="utf-8")
    assert output == golden.read_text(encoding="utf-8")


def sample_report() -> Report:
    finding = Finding("f.yaml", "spec.logLevel", "R004", Severity.WARNING,
                      "must be at most 5", "9", "Use 0 to 5")
    return Report("f.yaml", [finding], rules_evaluated=3)


def test_color_only_when_asked():
    plain = text.render([sample_report()], color=False)
    colored = text.render([sample_report()], color=True)
    assert "\033[" not in plain
    assert "\033[33m" in colored  # yellow WARNING


def test_strict_changes_status():
    assert "PASSED" in text.render([sample_report()], strict=False)
    assert "FAILED" in text.render([sample_report()], strict=True)


def test_info_count_is_shown():
    report = Report("f.yaml", [Finding("f.yaml", "spec.x", "U002", Severity.INFO,
                                       "unknown key for this plugin", "1", "h")], 2)
    assert "1 info" in text.render([report])


def test_multi_file_summary():
    ok = Report("a.yaml", [], 5)
    out = text.render([ok, sample_report()], strict=True)
    assert out.endswith("2 files checked · 1 passed · 1 failed")


def test_render_rules_lists_every_rule():
    out = text.render_rules(RULES, "intel-gpu", "Intel GPU")
    for rule in RULES:
        assert rule.rule_id in out


def test_json_report_structure():
    doc = json.loads(json_reporter.render([sample_report()], exit_code=1, strict=True))
    assert doc["exit_code"] == 1 and doc["strict"] is True
    file = doc["files"][0]
    assert file["passed"] is False
    assert file["summary"] == {"errors": 0, "warnings": 1, "infos": 0}
    assert file["findings"][0] == {
        "rule_id": "R004", "severity": "warning", "path": "spec.logLevel",
        "message": "must be at most 5", "observed": "9", "hint": "Use 0 to 5",
    }
