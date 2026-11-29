import datetime

import pytest

from device_validator.models import Severity
from device_validator.rules import get_profile, profile_description, profile_names
from device_validator.rules.builders import required
from device_validator.rules.checks import in_range, is_type, one_of


@pytest.mark.parametrize("value, ok", [
    (5, True), (0, True), (-3, True),
    (True, False), (False, False),          # bool is a subclass of int
    ("5", False), (5.0, False), (None, False), ([], False),
])
def test_is_type_int_rejects_bool(value, ok):
    assert (is_type(int)(value) is None) is ok


def test_is_type_bool_accepts_bool():
    assert is_type(bool)(True) is None
    assert is_type(bool)("yes") == "expected boolean, got string"


def test_is_type_string_explains_yaml_booleans():
    message = is_type(str)(True)
    assert message.startswith("expected string, got boolean")
    assert "YAML" in message


def test_is_type_reports_dates():
    assert is_type(str)(datetime.date(2024, 1, 1)) == "expected string, got date"


def test_is_type_number_union():
    check = is_type(int, float)
    assert check(1) is None and check(1.5) is None
    assert check("1") == "expected integer or number, got string"


@pytest.mark.parametrize("low, high, value, ok", [
    (1, 64, 1, True), (1, 64, 64, True), (1, 64, 0, False), (1, 64, 65, False),
    (1, None, 10_000, True), (1, None, 0, False),
    (None, 5, -100, True), (None, 5, 6, False),
    (1, 64, 2.5, True),
])
def test_in_range(low, high, value, ok):
    assert (in_range(low, high)(value) is None) is ok


@pytest.mark.parametrize("value", ["ten", True, None, [1]])
def test_in_range_skips_non_numbers(value):
    # The type rule reports these; the range rule stays silent.
    assert in_range(1, 64)(value) is None


@pytest.mark.parametrize("low, high, message", [
    (1, 64, "must be between 1 and 64"),
    (1, None, "must be at least 1"),
    (None, 5, "must be at most 5"),
])
def test_in_range_messages(low, high, message):
    assert in_range(low, high)(-999 if low is not None else 999) == message


def test_one_of():
    check = one_of("balanced", "packed", "none")
    assert check("packed") is None
    assert check("fast") == "must be one of: balanced, packed, none"


def test_one_of_compares_types():
    assert one_of(1)(True) is not None


def test_required_rule_must_end_in_key():
    with pytest.raises(ValueError):
        required("K999", "spec.items[*]", "bad", "bad")


def test_profiles():
    assert profile_names() == ["intel-gpu"]
    rules = get_profile("intel-gpu")
    ids = [r.rule_id for r in rules]
    assert len(ids) == len(set(ids)), "rule IDs must be unique"
    assert {r.severity for r in rules} == {Severity.ERROR, Severity.WARNING, Severity.INFO}
    assert "Intel" in profile_description("intel-gpu")


def test_unknown_profile():
    with pytest.raises(KeyError):
        get_profile("nvidia")
