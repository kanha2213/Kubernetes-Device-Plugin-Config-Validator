"""External rule files (``--rules-file``): loading, strict checking, CLI use."""

import json
import textwrap

import pytest

from device_validator.cli import main
from device_validator.models import Severity
from device_validator.rules.external import RuleFileError, load_rules_file

from conftest import TESTS_DIR

SRIOV_RULES = TESTS_DIR.parent / "examples" / "profiles" / "sriov-network.yaml"
SRIOV_DIR = TESTS_DIR / "fixtures" / "sriov"


def write(tmp_path, text, name="rules.yaml"):
    f = tmp_path / name
    f.write_text(textwrap.dedent(text))
    return f


def rule_yaml(**fields):
    """One-rule file with sensible defaults; pass field=None to drop a field."""
    base = {"id": "X001", "check": "required", "target": "spec.image",
            "description": "d", "hint": "h"}
    base.update(fields)
    return {"rules": [{k: v for k, v in base.items() if v is not None}]}


def write_json(tmp_path, document):
    f = tmp_path / "rules.json"
    f.write_text(json.dumps(document))
    return f


# --- loading -------------------------------------------------------------

def test_example_profile_loads():
    catalog = load_rules_file(SRIOV_RULES)
    assert catalog.name == "sriov-network"
    assert [r.rule_id for r in catalog.rules][:2] == ["K001", "K002"]
    kinds = {r.kind for r in catalog.rules}
    assert kinds == {"required", "type", "one_of", "known_keys"}
    assert catalog.rules[-1].severity is Severity.INFO  # known_keys default


def test_every_check_kind_and_defaults(tmp_path):
    f = write(tmp_path, """
        rules:
          - {id: A1, check: required, target: spec.image, description: d, hint: h}
          - {id: A2, check: type, target: spec.n, expected: [integer, number], description: d, hint: h}
          - {id: A3, check: range, target: spec.n, min: 1, max: 9.5, severity: warning, description: d, hint: h}
          - {id: A4, check: one_of, target: spec.mode, values: [a, b], description: d, hint: h}
          - {id: A5, check: known_keys, target: spec, allowed: [image, n, mode], description: d, hint: h}
    """)
    catalog = load_rules_file(f)
    assert catalog.name == "rules"                       # defaults to the file name
    assert "rules.yaml" in catalog.description
    a1, a2, a3, a4, a5 = catalog.rules
    assert a1.severity is Severity.ERROR
    assert a2.check(4) is None and a2.check(4.5) is None and a2.check(True) is not None
    assert a3.severity is Severity.WARNING and a3.check(10) is not None
    assert a4.check("a") is None and a4.check("c") is not None
    assert a5.allowed == frozenset({"image", "n", "mode"})


def test_json_rules_file(tmp_path):
    f = write_json(tmp_path, {"name": "j", "rules": [
        {"id": "T1", "check": "type", "target": "a", "expected": "string", "description": "d", "hint": "h"}]})
    assert load_rules_file(f).rules[0].check(1) == "expected string, got integer"


# --- strict checking: every mistake gives a clear error ------------------

@pytest.mark.parametrize("document, message", [
    ({"rules": []}, "'rules' must be a non-empty list"),
    ({"rules": "K001"}, "'rules' must be a non-empty list"),
    ({"rules": [1], "extra": 1}, "unknown top-level field(s): extra"),
    ({"name": 5, "rules": [1]}, "'name' and 'description' must be text"),
    ({"rules": ["K001"]}, "each rule must be a mapping"),
    (rule_yaml(check="regex"), "'check' must be one of"),
    (rule_yaml(min=1), "unknown field(s) for a required rule: min"),
    (rule_yaml(id=None), "'id' must be non-empty text"),
    (rule_yaml(id="F100"), "reserved for file errors"),
    (rule_yaml(target="spec..image"), "invalid target"),
    (rule_yaml(target="items[0]"), "must end in a key name"),
    (rule_yaml(hint=""), "'hint' must be non-empty text"),
    (rule_yaml(severity="fatal"), "'severity' must be one of"),
    (rule_yaml(check="type"), "'expected' must be a type name"),
    (rule_yaml(check="type", expected="int"), "unknown type 'int'"),
    (rule_yaml(check="range"), "needs 'min', 'max' or both"),
    (rule_yaml(check="range", min="1"), "'min' must be a number"),
    (rule_yaml(check="range", max=True), "'max' must be a number"),
    (rule_yaml(check="range", min=5, max=1), "'min' is larger than 'max'"),
    (rule_yaml(check="one_of", values=[]), "'values' must be a non-empty list"),
    (rule_yaml(check="one_of", values=[{"a": 1}]), "'values' must be a non-empty list"),
    (rule_yaml(check="known_keys", allowed="image"), "'allowed' must be a list of key names"),
])
def test_invalid_rule_files(tmp_path, document, message):
    with pytest.raises(RuleFileError) as info:
        load_rules_file(write_json(tmp_path, document))
    assert message in str(info.value)


def test_duplicate_ids(tmp_path):
    rule = rule_yaml()["rules"][0]
    with pytest.raises(RuleFileError, match="duplicate rule ID"):
        load_rules_file(write_json(tmp_path, {"rules": [rule, rule]}))


@pytest.mark.parametrize("content, message", [
    (None, "file not found"),
    ("rules: [\n", "YAML syntax error"),
    ("- a\n- b\n", "top level must be a mapping"),
])
def test_unreadable_rule_files(tmp_path, content, message):
    f = tmp_path / "rules.yaml"
    if content is not None:
        f.write_text(content)
    with pytest.raises(RuleFileError, match=message):
        load_rules_file(f)


# --- through the CLI -----------------------------------------------------

def test_valid_sriov_config_passes(capsys):
    code = main(["check", "--rules-file", str(SRIOV_RULES), "-f", str(SRIOV_DIR / "valid_config.json")])
    assert code == 0
    assert "PASSED" in capsys.readouterr().out


def test_bad_sriov_config_findings(capsys):
    code = main(["check", "--rules-file", str(SRIOV_RULES), "-f", str(SRIOV_DIR / "bad_config.json"),
                 "--format", "json"])
    findings = json.loads(capsys.readouterr().out)["files"][0]["findings"]
    assert code == 1
    assert [(f["rule_id"], f["path"]) for f in findings] == [
        ("K002", "resourceList[0].resourceName"),
        ("T003", "resourceList[1].resourceName"),
        ("V001", "resourceList[1].deviceType"),
        ("T006", "resourceList[1].excludeTopology"),
    ]


def test_rules_command_with_rules_file(capsys):
    assert main(["rules", "--rules-file", str(SRIOV_RULES)]) == 0
    out = capsys.readouterr().out
    assert "Profile: sriov-network" in out and "V001" in out


def test_bad_rules_file_exits_2(tmp_path, capsys):
    f = write_json(tmp_path, rule_yaml(check="nope"))
    code = main(["check", "--rules-file", str(f), "-f", str(SRIOV_DIR / "valid_config.json")])
    err = capsys.readouterr().err
    assert code == 2
    assert "rules file" in err and "'check' must be one of" in err


def test_profile_and_rules_file_are_exclusive(capsys):
    code = main(["check", "--profile", "intel-gpu", "--rules-file", str(SRIOV_RULES), "-f", "x.yaml"])
    assert code == 2
    assert "not allowed with" in capsys.readouterr().err
