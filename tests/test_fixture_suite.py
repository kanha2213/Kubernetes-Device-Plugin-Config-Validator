"""End-to-end sweep: run the CLI over every fixture file (proposal: 25+ files).

Every file must give the exit code its folder promises, never crash, and
always produce a valid JSON report.
"""

import json

import pytest

from device_validator.cli import main

from conftest import FIXTURES, TESTS_DIR

SRIOV_RULES = TESTS_DIR.parent / "examples" / "profiles" / "sriov-network.yaml"
CONFIG_FILES = sorted(p for p in FIXTURES.rglob("*") if p.suffix in {".yaml", ".yml", ".json"})

EXPECTED_CODES = {
    "valid": {0},
    "perf": {0},
    "invalid": {0, 1},   # warning-only and unknown-key files still exit 0
    "malformed": {2},
    "sriov": {0, 1},
}


def test_suite_has_at_least_25_files():
    assert len(CONFIG_FILES) >= 25


@pytest.mark.parametrize("path", CONFIG_FILES, ids=lambda p: f"{p.parent.name}/{p.name}")
def test_every_fixture_runs_cleanly(path, capsys):
    args = ["check", "-f", str(path), "--format", "json"]
    if path.parent.name == "sriov":
        args += ["--rules-file", str(SRIOV_RULES)]
    code = main(args)
    report = json.loads(capsys.readouterr().out)
    assert code in EXPECTED_CODES[path.parent.name]
    assert report["exit_code"] == code
