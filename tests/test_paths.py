import pytest

from device_validator.paths import WILDCARD, format_path, matches, parse_pattern


@pytest.mark.parametrize("path, text", [
    ((), "(root)"),
    (("spec",), "spec"),
    (("spec", "devices", 0, "memory", "limit"), "spec.devices[0].memory.limit"),
    (("labels", "intel.com/gpu"), 'labels["intel.com/gpu"]'),
    (("a", "has space"), 'a["has space"]'),
    (("a", 'quo"te'), 'a["quo\\"te"]'),
    (("spec", WILDCARD, "x"), "spec[*].x"),
    ((0, "name"), "[0].name"),
])
def test_format_path(path, text):
    assert format_path(path) == text


@pytest.mark.parametrize("text, path", [
    ("", ()),
    ("(root)", ()),
    ("spec", ("spec",)),
    ("spec.devices[*].memory.limit", ("spec", "devices", WILDCARD, "memory", "limit")),
    ("spec.nodeSelector.*", ("spec", "nodeSelector", WILDCARD)),
    ("items[3].name", ("items", 3, "name")),
    ('labels["intel.com/gpu"]', ("labels", "intel.com/gpu")),
])
def test_parse_pattern(text, path):
    assert parse_pattern(text) == path


@pytest.mark.parametrize("bad", [".spec", "spec..x", "spec.[0]", "spec[x]", "spec name", "a]",
                                 'a["b', "a[0", 'a["\\q"]', "a*"])
def test_parse_pattern_rejects_bad_input(bad):
    with pytest.raises(ValueError):
        parse_pattern(bad)


def test_format_and_parse_round_trip():
    path = ("metadata", "labels", "intel.com/gpu")
    assert parse_pattern(format_path(path)) == path


@pytest.mark.parametrize("pattern, path, expected", [
    ("spec.devices[*].limit", ("spec", "devices", 0, "limit"), True),
    ("spec.devices[*].limit", ("spec", "devices", 7, "limit"), True),
    ("spec.devices[*].limit", ("spec", "devices", 0), False),
    ("spec.*", ("spec", "image"), True),
    ("items[0]", ("items", 0), True),
    ("items[0]", ("items", 1), False),
    ("spec", ("other",), False),
])
def test_matches(pattern, path, expected):
    assert matches(parse_pattern(pattern), path) is expected


def test_index_never_matches_string_key():
    assert not matches((0,), ("0",))


def test_wildcard_shows_as_star():
    assert repr(WILDCARD) == "*"
