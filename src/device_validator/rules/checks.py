"""Check factories: functions that build ready-to-use checks.

``in_range(1, 64)`` returns a check that already knows 1 and 64. Every
check takes one value and returns a problem message, or None if it is fine.
"""

from __future__ import annotations

from typing import Any, Optional

from ..loader import type_name
from ..models import Check

_TYPE_WORDS = {str: "string", int: "integer", float: "number", bool: "boolean",
               dict: "mapping", list: "list"}


def is_type(*expected: type) -> Check:
    names = " or ".join(_TYPE_WORDS.get(t, t.__name__) for t in expected)

    def check(value: Any) -> Optional[str]:
        # bool is a subclass of int in Python (isinstance(True, int) is True),
        # so booleans must be rejected explicitly where numbers are expected.
        if isinstance(value, bool) and bool not in expected:
            message = f"expected {names}, got boolean"
            if str in expected:
                message += " (YAML reads true/yes/on unquoted as booleans)"
            return message
        if isinstance(value, expected):
            return None
        return f"expected {names}, got {type_name(value)}"

    return check


def _is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def in_range(low: Optional[float] = None, high: Optional[float] = None) -> Check:
    if low is not None and high is not None:
        message = f"must be between {low} and {high}"
    elif low is not None:
        message = f"must be at least {low}"
    else:
        message = f"must be at most {high}"

    def check(value: Any) -> Optional[str]:
        # Non-numbers are the type rule's job; skipping them here means a
        # wrong type is never reported twice.
        if not _is_number(value):
            return None
        if (low is not None and value < low) or (high is not None and value > high):
            return message
        return None

    return check


def one_of(*allowed: Any) -> Check:
    message = "must be one of: " + ", ".join(str(a) for a in allowed)

    def check(value: Any) -> Optional[str]:
        # Compare types too: True == 1 in Python, but they are not the same value here.
        if any(type(value) is type(a) and value == a for a in allowed):
            return None
        return message

    return check
