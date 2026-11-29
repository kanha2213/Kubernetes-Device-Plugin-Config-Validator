"""Security tests: no secret may ever reach any output."""

import pytest

from device_validator.cli import main

PLANTED_SECRETS = [
    "c2VjcmV0LXRva2VuLXZhbHVlLXRoYXQtaXMtbG9uZw==",
    "eyJhbGciOiJIUzI1NiJ9",
    "Sup3rS3cretPassw0rd",
    "AKIAFAKEFAKEFAKE1234",
    "tok_live_not_a_real_token",
]


@pytest.mark.parametrize("extra", [[], ["--verbose"], ["--format", "json"], ["--format", "json", "--verbose"]])
def test_planted_secrets_never_appear(in_tests_dir, capsys, extra):
    main(["check", "-f", "fixtures/invalid/secrets.yaml", *extra])
    out = capsys.readouterr()
    for secret in PLANTED_SECRETS:
        assert secret not in out.out and secret not in out.err


def test_verbose_output_shows_redaction_marker(in_tests_dir, capsys):
    main(["check", "-f", "fixtures/invalid/secrets.yaml", "--verbose"])
    out = capsys.readouterr().out
    assert "***REDACTED***" in out
    assert "spec.registryPassword" in out  # the key is named, the value is not


def test_syntax_error_never_quotes_the_file(tmp_path, capsys):
    f = tmp_path / "leak.yaml"
    f.write_text("password: hunter2-secret\n  broken: [\n")
    assert main(["check", "-f", str(f)]) == 2
    assert "hunter2" not in capsys.readouterr().out
