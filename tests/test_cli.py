"""End-to-end tests: every row of the scenario matrix, through main()."""

import json
import subprocess
import sys
from pathlib import Path

import pytest

from device_validator import __version__
from device_validator.cli import main


def run(capsys, *args):
    code = main(list(args))
    captured = capsys.readouterr()
    return code, captured.out, captured.err


@pytest.mark.parametrize("path, extra, exit_code", [
    ("fixtures/valid/intel_gpu_full.yaml", [], 0),
    ("fixtures/invalid/warnings_only.yaml", [], 0),
    ("fixtures/invalid/warnings_only.yaml", ["--strict"], 1),
    ("fixtures/invalid/missing_keys.yaml", [], 1),
    ("fixtures/invalid/wrong_types.yaml", [], 1),
    ("fixtures/invalid/secrets.yaml", [], 1),
    ("fixtures/malformed/broken_indent.yaml", [], 2),
    ("fixtures/malformed/empty.yaml", [], 2),
    ("fixtures/malformed/scalar.yaml", [], 2),
    ("fixtures/malformed/alias_bomb.yaml", [], 2),
    ("fixtures/does_not_exist.yaml", [], 2),
])
def test_scenario_matrix(in_tests_dir, capsys, path, extra, exit_code):
    code, out, _ = run(capsys, "check", "--file", path, *extra)
    assert code == exit_code
    assert path in out


def test_worst_result_wins(in_tests_dir, capsys):
    code, out, _ = run(capsys, "check", "-f", "fixtures/valid/intel_gpu_full.yaml",
                       "-f", "fixtures/malformed/scalar.yaml")
    assert code == 2
    assert "2 files checked · 1 passed · 1 failed" in out


def test_directory_input(in_tests_dir, capsys):
    code, out, _ = run(capsys, "check", "--file", "fixtures/valid")
    assert code == 0
    assert "intel_gpu_full.yaml" in out and "intel_gpu_minimal.json" in out


def test_empty_directory(tmp_path, capsys):
    code, _, err = run(capsys, "check", "--file", str(tmp_path))
    assert code == 2
    assert "no .json" in err


def test_verbose_shows_unknown_keys(in_tests_dir, capsys):
    _, quiet, _ = run(capsys, "check", "-f", "fixtures/invalid/unknown_keys.yaml")
    _, verbose, _ = run(capsys, "check", "-f", "fixtures/invalid/unknown_keys.yaml", "--verbose")
    assert "U002" not in quiet
    assert "U002" in verbose and "spec.vendorExtension" in verbose


def test_json_format(in_tests_dir, capsys):
    code, out, _ = run(capsys, "check", "-f", "fixtures/invalid/out_of_range.yaml", "--format", "json")
    doc = json.loads(out)
    assert code == 1 and doc["exit_code"] == 1
    assert [f["rule_id"] for f in doc["files"][0]["findings"]] == ["R001", "R003"]


def test_max_size(in_tests_dir, capsys):
    code, out, _ = run(capsys, "check", "-f", "fixtures/valid/intel_gpu_full.yaml", "--max-size", "10")
    assert code == 2 and "F002" in out


@pytest.mark.parametrize("args", [
    [],                                   # no command
    ["check"],                            # --file is required
    ["check", "-f", "x.yaml", "--profile", "nope"],
    ["check", "-f", "x.yaml", "--max-size", "0"],
])
def test_usage_errors_exit_2(capsys, args):
    assert main(args) == 2


def test_help_exits_0(capsys):
    assert main(["--help"]) == 0
    assert "device-validator" in capsys.readouterr().out


def test_version(capsys):
    assert main(["--version"]) == 0
    assert __version__ in capsys.readouterr().out


def test_rules_command(capsys):
    code, out, _ = run(capsys, "rules")
    assert code == 0
    assert "Profile: intel-gpu" in out and "K001" in out and "U002" in out


def test_color_respects_no_color(in_tests_dir, capsys, monkeypatch):
    monkeypatch.setattr(sys.stdout, "isatty", lambda: True, raising=False)
    _, out, _ = run(capsys, "check", "-f", "fixtures/invalid/warnings_only.yaml")
    assert "\033[" not in out  # NO_COLOR is set by the in_tests_dir fixture


@pytest.mark.parametrize("command", [
    [str(Path(sys.executable).with_name("device-validator"))],
    [sys.executable, "-m", "device_validator"],
])
def test_installed_command_and_module(in_tests_dir, command):
    result = subprocess.run(command + ["check", "-f", "fixtures/invalid/missing_keys.yaml"],
                            capture_output=True, text=True)
    assert result.returncode == 1
    assert "K002" in result.stdout
