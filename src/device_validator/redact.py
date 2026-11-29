"""Decide what a finding is allowed to show for a value.

The engine calls ``summarize`` when it creates a finding, so a secret is
never stored in a finding and no reporter can ever print it.
"""

from __future__ import annotations

import re
from typing import Any

from .models import Path

REDACTED = "***REDACTED***"
MAX_SHOWN = 60

SENSITIVE_WORDS = frozenset({
    "password", "passwd", "pwd", "secret", "token", "key", "apikey",
    "credential", "credentials", "cert", "certificate", "privatekey",
})

# Splits "apiKey" -> ["api", "Key"], "API_KEY" -> ["API", "KEY"].
_WORD = re.compile(r"[A-Z]?[a-z]+|[A-Z]+(?![a-z])|\d+")

_SECRET_VALUE = [
    re.compile(r"-----BEGIN [A-Z ]+-----"),            # PEM keys and certificates
    re.compile(r"^\s*Bearer\s+\S+", re.IGNORECASE),     # HTTP bearer tokens
    re.compile(r"^[A-Za-z0-9+/_=-]{32,}$"),             # long base64 / hex blobs
]


def key_words(key: str) -> list[str]:
    return [w.lower() for w in _WORD.findall(key)]


def is_sensitive_path(path: Path) -> bool:
    """True if any key on the path names something secret.

    Keys are compared word by word, so ``apiKey`` is sensitive but
    ``keyboard`` and ``monkey`` are not.
    """
    for segment in path:
        if isinstance(segment, str) and SENSITIVE_WORDS.intersection(key_words(segment)):
            return True
    return False


def looks_secret(value: Any) -> bool:
    return isinstance(value, str) and any(p.search(value) for p in _SECRET_VALUE)


def summarize(path: Path, value: Any) -> str:
    if is_sensitive_path(path) or looks_secret(value):
        return REDACTED
    # Never print container contents: they could hold secrets.
    if isinstance(value, dict):
        n = len(value)
        return f"mapping with {n} key{'' if n == 1 else 's'}"
    if isinstance(value, list):
        n = len(value)
        return f"list of {n} item{'' if n == 1 else 's'}"
    if isinstance(value, str) and len(value) > MAX_SHOWN:
        return repr(value[:MAX_SHOWN]) + "…"
    # repr() escapes control characters, so values cannot mess up the terminal.
    return repr(value)
