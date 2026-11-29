"""Small helpers so each catalog entry fits on one line."""

from __future__ import annotations

from typing import Any, Iterable, Optional

from ..models import Rule, Severity
from ..paths import parse_pattern
from .checks import in_range, is_type, one_of


def required(rule_id: str, pattern: str, description: str, hint: str,
             severity: Severity = Severity.ERROR) -> Rule:
    target = parse_pattern(pattern)
    if not target or not isinstance(target[-1], str):
        raise ValueError(f"{rule_id}: a required rule must end in a key name")
    return Rule(rule_id, pattern, target, "required", severity, description, hint)


def typed(rule_id: str, pattern: str, types: type | tuple, description: str, hint: str,
          severity: Severity = Severity.ERROR) -> Rule:
    types = types if isinstance(types, tuple) else (types,)
    return Rule(rule_id, pattern, parse_pattern(pattern), "type", severity, description, hint,
                check=is_type(*types))


def bounded(rule_id: str, pattern: str, low: Optional[float], high: Optional[float],
            description: str, hint: str, severity: Severity = Severity.ERROR) -> Rule:
    return Rule(rule_id, pattern, parse_pattern(pattern), "range", severity, description, hint,
                check=in_range(low, high))


def choice(rule_id: str, pattern: str, values: Iterable[Any], description: str, hint: str,
           severity: Severity = Severity.ERROR) -> Rule:
    return Rule(rule_id, pattern, parse_pattern(pattern), "one_of", severity, description, hint,
                check=one_of(*values))


def known_keys(rule_id: str, pattern: str, allowed: Iterable[str], description: str, hint: str,
               severity: Severity = Severity.INFO) -> Rule:
    return Rule(rule_id, pattern, parse_pattern(pattern), "known_keys", severity, description, hint,
                allowed=frozenset(allowed))
