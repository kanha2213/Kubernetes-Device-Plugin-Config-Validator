import pytest

from device_validator.loader import load
from device_validator.traverser import LimitExceeded, walk


def test_records_every_node_in_depth_first_order():
    data = {"spec": {"logLevel": 9, "devices": [{"name": "gpu-0"}, {"memory": 4}]}}
    assert list(walk(data)) == [
        (),
        ("spec",),
        ("spec", "logLevel"),
        ("spec", "devices"),
        ("spec", "devices", 0),
        ("spec", "devices", 0, "name"),
        ("spec", "devices", 1),
        ("spec", "devices", 1, "memory"),
    ]


def test_values_are_kept():
    nodes = walk({"a": [1, 2]})
    assert nodes[("a", 1)] == 2


def test_non_string_keys_become_text():
    nodes = walk({1: "one", None: "null key"})
    assert ("1",) in nodes and ("None",) in nodes


def test_depth_limit():
    data: dict = {}
    current = data
    for _ in range(70):
        current["x"] = {}
        current = current["x"]
    with pytest.raises(LimitExceeded) as info:
        walk(data, max_depth=64)
    assert info.value.kind == "depth"


def test_depth_exactly_at_limit_is_fine():
    data: dict = {}
    current = data
    for _ in range(63):
        current["x"] = {}
        current = current["x"]
    walk(data, max_depth=64)


def test_node_limit():
    with pytest.raises(LimitExceeded) as info:
        walk({"items": list(range(50))}, max_nodes=20)
    assert info.value.kind == "nodes"


def test_alias_bomb_stops_quickly(fixtures_dir):
    data = load(fixtures_dir / "malformed" / "alias_bomb.yaml").data
    with pytest.raises(LimitExceeded):
        walk(data)


def test_recursive_alias_is_stopped(tmp_path):
    f = tmp_path / "loop.yaml"
    f.write_text("a: &a [*a]\n")
    data = load(f).data
    with pytest.raises(LimitExceeded):
        walk(data)
