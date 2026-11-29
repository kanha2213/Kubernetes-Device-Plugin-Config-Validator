import pytest

from device_validator.engine import evaluate
from device_validator.loader import load
from device_validator.models import Severity
from device_validator.rules import get_profile
from device_validator.rules.builders import bounded, known_keys, required, typed
from device_validator.traverser import walk

RULES = get_profile("intel-gpu")


def findings_for(fixtures_dir, folder, name):
    data = load(fixtures_dir / folder / name).data
    findings, _ = evaluate(walk(data), RULES, name)
    return [(f.rule_id, f.field_path) for f in findings if f.severity is not Severity.INFO]


@pytest.mark.parametrize("name", ["intel_gpu_full.yaml", "intel_gpu_minimal.json",
                                  "intel_gpu_packed.yaml", "intel_gpu_balanced.json"])
def test_valid_files_have_no_findings(fixtures_dir, name):
    assert findings_for(fixtures_dir, "valid", name) == []


@pytest.mark.parametrize("name, expected", [
    ("missing_keys.yaml", [("K002", "kind"), ("K004", "metadata.name"), ("K006", "spec.image")]),
    ("missing_spec.yaml", [("K005", "spec")]),
    ("wrong_types.yaml", [("T007", "spec.sharedDevNum"), ("T008", "spec.logLevel"),
                          ("T009", "spec.enableMonitoring"), ("T010", "spec.resourceManager")]),
    ("out_of_range.yaml", [("R001", "spec.sharedDevNum"), ("R003", "spec.logLevel")]),
    ("bad_values.yaml", [("V001", "apiVersion"), ("V002", "kind"),
                         ("V003", "spec.preferredAllocationPolicy")]),
    ("unquoted_label.yaml", [("T013", 'spec.nodeSelector["intel.feature.node.kubernetes.io/gpu"]')]),
    ("warnings_only.yaml", [("R002", "spec.sharedDevNum"), ("R004", "spec.logLevel")]),
    ("unknown_keys.yaml", []),
    ("spec_is_list.yaml", [("T005", "spec")]),
    ("name_is_number.yaml", [("T004", "metadata.name")]),
])
def test_invalid_fixtures(fixtures_dir, name, expected):
    assert findings_for(fixtures_dir, "invalid", name) == expected


def test_unknown_keys_are_info(fixtures_dir):
    data = load(fixtures_dir / "invalid" / "unknown_keys.yaml").data
    findings, _ = evaluate(walk(data), RULES, "f")
    info = [(f.rule_id, f.field_path) for f in findings]
    assert info == [("U002", "spec.sharedDevNumber"), ("U002", "spec.vendorExtension")]
    assert all(f.severity is Severity.INFO for f in findings)


def test_missing_parent_does_not_cascade():
    rules = [required("K1", "spec", "d", "h"), required("K2", "spec.image", "d", "h")]
    findings, _ = evaluate(walk({}), rules, "f")
    assert [f.rule_id for f in findings] == ["K1"]


def test_required_checks_every_list_item():
    rules = [required("K1", "devices[*].name", "d", "h")]
    nodes = walk({"devices": [{"name": "a"}, {}, {"name": "c"}, {}]})
    findings, evaluated = evaluate(nodes, rules, "f")
    assert [f.field_path for f in findings] == ["devices[1].name", "devices[3].name"]
    assert evaluated == 4


def test_wrong_type_is_not_also_out_of_range():
    rules = [typed("T1", "n", int, "d", "h"), bounded("R1", "n", 1, 10, "d", "h")]
    findings, _ = evaluate(walk({"n": "ten"}), rules, "f")
    assert [f.rule_id for f in findings] == ["T1"]


def test_findings_are_sorted_by_document_position():
    rules = [bounded("R1", "b", 0, 1, "d", "h"), bounded("R2", "a", 0, 1, "d", "h")]
    findings, _ = evaluate(walk({"a": 5, "b": 5}), rules, "f")
    assert [f.field_path for f in findings] == ["a", "b"]


def test_output_is_deterministic(fixtures_dir):
    first = findings_for(fixtures_dir, "invalid", "wrong_types.yaml")
    second = findings_for(fixtures_dir, "invalid", "wrong_types.yaml")
    assert first == second


def test_known_keys_with_non_string_key():
    rules = [known_keys("U1", "(root)", {"a"}, "d", "h")]
    findings, _ = evaluate(walk({"a": 1, 2: "x"}), rules, "f")
    assert [f.field_path for f in findings] == ['["2"]']


def test_observed_values_are_redacted(fixtures_dir):
    data = load(fixtures_dir / "invalid" / "secrets.yaml").data
    findings, _ = evaluate(walk(data), RULES, "f")
    for f in findings:
        assert "Sup3r" not in f.observed and "c2VjcmV0" not in f.observed
