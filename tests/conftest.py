from pathlib import Path

import pytest

TESTS_DIR = Path(__file__).parent
FIXTURES = TESTS_DIR / "fixtures"


@pytest.fixture
def fixtures_dir() -> Path:
    return FIXTURES


@pytest.fixture
def in_tests_dir(monkeypatch):
    """Run with tests/ as the working directory, so report paths are short and stable."""
    monkeypatch.chdir(TESTS_DIR)
    monkeypatch.setenv("NO_COLOR", "1")
    return TESTS_DIR
