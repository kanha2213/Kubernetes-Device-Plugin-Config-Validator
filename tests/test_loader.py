import os

import pytest

from device_validator.loader import human_size, load, type_name


def rule_of(result):
    assert result.data is None
    return result.fatal.rule_id


def test_valid_yaml_loads(fixtures_dir):
    result = load(fixtures_dir / "valid" / "intel_gpu_full.yaml")
    assert result.fatal is None
    assert result.data["kind"] == "GpuDevicePlugin"


def test_valid_json_loads(fixtures_dir):
    result = load(fixtures_dir / "valid" / "intel_gpu_minimal.json")
    assert result.data["spec"]["image"].startswith("intel/")


@pytest.mark.parametrize("name, rule_id", [
    ("empty.yaml", "F004"),
    ("comments_only.yaml", "F004"),
    ("broken_indent.yaml", "F005"),
    ("broken.json", "F005"),
    ("multi_doc.yaml", "F005"),
    ("unsafe_tag.yaml", "F005"),
    ("scalar.yaml", "F006"),
    ("list_top.yaml", "F006"),
    ("tabs.yaml", "F005"),
    ("not_utf8.yaml", "F003"),
])
def test_malformed_files(fixtures_dir, name, rule_id):
    assert rule_of(load(fixtures_dir / "malformed" / name)) == rule_id


def test_missing_file(tmp_path):
    assert rule_of(load(tmp_path / "nope.yaml")) == "F001"


def test_directory_is_not_a_file(tmp_path):
    result = load(tmp_path)
    assert result.fatal.rule_id == "F001"
    assert "regular file" in result.fatal.message


def test_file_too_large(tmp_path):
    big = tmp_path / "big.yaml"
    big.write_text("a: 1\n" * 100)
    result = load(big, max_bytes=50)
    assert result.fatal.rule_id == "F002"
    assert "limit is 50 bytes" in result.fatal.message


def test_not_utf8(tmp_path):
    bad = tmp_path / "latin1.yaml"
    bad.write_bytes("name: caf\xe9\n".encode("latin-1"))
    assert rule_of(load(bad)) == "F003"


@pytest.mark.skipif(os.name == "nt" or os.geteuid() == 0, reason="needs POSIX permissions, non-root")
def test_permission_denied(tmp_path):
    locked = tmp_path / "locked.yaml"
    locked.write_text("a: 1\n")
    locked.chmod(0)
    try:
        result = load(locked)
        assert result.fatal.rule_id == "F003"
        assert "permission" in result.fatal.message
    finally:
        locked.chmod(0o644)


def test_utf8_bom_is_accepted(tmp_path):
    f = tmp_path / "bom.yaml"
    f.write_bytes(b"\xef\xbb\xbfkind: GpuDevicePlugin\n")
    assert load(f).data == {"kind": "GpuDevicePlugin"}


def test_syntax_error_reports_position_not_content(tmp_path):
    f = tmp_path / "leak.yaml"
    f.write_text("password: hunter2-secret\n  bad: [indent\n")
    result = load(f)
    assert result.fatal.rule_id == "F005"
    assert "line" in result.fatal.message
    assert "hunter2" not in result.fatal.message


def test_unsafe_tag_never_executes(fixtures_dir, capfd):
    load(fixtures_dir / "malformed" / "unsafe_tag.yaml")
    assert "must never run" not in capfd.readouterr().out


def test_deeply_nested_json(tmp_path):
    f = tmp_path / "deep.json"
    f.write_text('{"a": ' * 100_000 + "1" + "}" * 100_000)
    assert rule_of(load(f, max_bytes=10_000_000)) == "F007"


@pytest.mark.parametrize("n, text", [(10, "10 bytes"), (2048, "2.0 KiB"), (3 * 1024 * 1024, "3.0 MiB")])
def test_human_size(n, text):
    assert human_size(n) == text


@pytest.mark.parametrize("value, name", [
    (True, "boolean"), (3, "integer"), (1.5, "number"), ("x", "string"),
    ({}, "mapping"), ([], "list"), (None, "null"), (b"x", "bytes"),
])
def test_type_name(value, name):
    assert type_name(value) == name
