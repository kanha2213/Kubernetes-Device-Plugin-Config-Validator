import pytest

from device_validator.redact import REDACTED, is_sensitive_path, key_words, summarize


@pytest.mark.parametrize("key, words", [
    ("apiKey", ["api", "key"]),
    ("API_KEY", ["api", "key"]),
    ("private_key", ["private", "key"]),
    ("registryPassword", ["registry", "password"]),
    ("keyboard", ["keyboard"]),
    ("SSLCert", ["ssl", "cert"]),
    ("tls-key2", ["tls", "key"]),
])
def test_key_words(key, words):
    assert key_words(key) == words


@pytest.mark.parametrize("path, sensitive", [
    (("spec", "password"), True),
    (("spec", "apiKey"), True),
    (("credentials", "username"), True),      # anything under a sensitive key
    (("spec", "tls", "cert"), True),
    (("spec", "keyboard"), False),
    (("spec", "monkey"), False),
    (("spec", "image"), False),
    (("items", 0), False),
])
def test_is_sensitive_path(path, sensitive):
    assert is_sensitive_path(path) is sensitive


@pytest.mark.parametrize("value", [
    "-----BEGIN PRIVATE KEY-----\nabc\n-----END PRIVATE KEY-----",
    "Bearer eyJhbGciOiJIUzI1NiJ9.payload.sig",
    "c2VjcmV0LXRva2VuLXZhbHVlLXRoYXQtaXMtbG9uZw==",
])
def test_secret_looking_values_are_redacted(value):
    assert summarize(("spec", "x"), value) == REDACTED


def test_sensitive_key_is_redacted():
    assert summarize(("spec", "token"), "short") == REDACTED


@pytest.mark.parametrize("value, shown", [
    (-5, "-5"),
    ("yes", "'yes'"),
    (True, "True"),
    ({"a": 1, "b": 2}, "mapping with 2 keys"),
    ({"a": 1}, "mapping with 1 key"),
    ([1], "list of 1 item"),
    ([1, 2, 3], "list of 3 items"),
    ("intel/intel-gpu-plugin:0.30.0", "'intel/intel-gpu-plugin:0.30.0'"),
])
def test_normal_values(value, shown):
    assert summarize(("spec", "x"), value) == shown


def test_long_strings_are_shortened():
    shown = summarize(("spec", "x"), "word " * 30)
    assert shown.endswith("…")
    assert len(shown) < 70


def test_control_characters_are_escaped():
    assert "\x1b" not in summarize(("spec", "x"), "evil\x1b[31mred")
