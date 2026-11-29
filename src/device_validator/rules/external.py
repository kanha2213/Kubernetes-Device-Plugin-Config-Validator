"""Load a rule catalog from a YAML or JSON file (``--rules-file``).

A rules file lets a team describe another device plugin's format without
writing Python. It is read with the same safe loader as config files and is
checked strictly: any mistake stops the run with a clear message (exit 2),
because a half-loaded catalog would silently skip checks.

Example::

    name: sriov-network
    description: SR-IOV network device plugin
    rules:
      - id: K001
        check: required
        target: resourceList
        description: The plugin needs a list of resource pools
        hint: Add resourceList with at least one resource
      - id: R001
        check: range
        target: spec.logLevel
        min: 0
        max: 5
        severity: warning
        description: Log level stays readable
        hint: Use 0 to 5
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path as FilePath
from typing import Any

from ..loader import DEFAULT_MAX_BYTES, load
from ..models import Rule, Severity
from ..paths import parse_pattern
from .builders import bounded, choice, known_keys, required, typed


class RuleFileError(Exception):
    """The rules file is missing, unreadable or describes an invalid rule."""


@dataclass(frozen=True)
class RuleCatalog:
    name: str
    description: str
    rules: tuple[Rule, ...]


# Type names a rules file may use, and the Python types they stand for.
# "number" accepts whole numbers too: 4 is a valid number.
TYPE_NAMES: dict[str, tuple[type, ...]] = {
    "string": (str,),
    "integer": (int,),
    "number": (int, float),
    "boolean": (bool,),
    "mapping": (dict,),
    "list": (list,),
}

SEVERITIES = {s.value: s for s in Severity}

TOP_LEVEL_FIELDS = {"name", "description", "rules"}
COMMON_FIELDS = {"id", "check", "target", "severity", "description", "hint"}
EXTRA_FIELDS = {
    "required": set(),
    "type": {"expected"},
    "range": {"min", "max"},
    "one_of": {"values"},
    "known_keys": {"allowed"},
}


def _text(entry: dict, key: str, where: str) -> str:
    value = entry.get(key)
    if not isinstance(value, str) or not value.strip():
        raise RuleFileError(f"{where}: '{key}' must be non-empty text")
    return value


def _is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _expected_types(value: Any, where: str) -> tuple[type, ...]:
    names = [value] if isinstance(value, str) else value
    if not isinstance(names, list) or not names or not all(isinstance(n, str) for n in names):
        raise RuleFileError(f"{where}: 'expected' must be a type name or a list of type names")
    types: list[type] = []
    for name in names:
        if name not in TYPE_NAMES:
            raise RuleFileError(f"{where}: unknown type {name!r}; use one of: {', '.join(TYPE_NAMES)}")
        types.extend(t for t in TYPE_NAMES[name] if t not in types)
    return tuple(types)


def _parse_rule(entry: Any, index: int, seen: set[str]) -> Rule:
    where = f"rules[{index}]"
    if not isinstance(entry, dict):
        raise RuleFileError(f"{where}: each rule must be a mapping")

    kind = entry.get("check")
    if kind not in EXTRA_FIELDS:
        raise RuleFileError(f"{where}: 'check' must be one of: {', '.join(EXTRA_FIELDS)}")
    unknown = {str(k) for k in entry} - COMMON_FIELDS - EXTRA_FIELDS[kind]
    if unknown:
        raise RuleFileError(f"{where}: unknown field(s) for a {kind} rule: {', '.join(sorted(unknown))}")

    rule_id = _text(entry, "id", where)
    where = f"{where} ({rule_id})"
    if rule_id.upper().startswith("F"):
        raise RuleFileError(f"{where}: IDs starting with F are reserved for file errors")
    if rule_id in seen:
        raise RuleFileError(f"{where}: duplicate rule ID")
    seen.add(rule_id)

    target = _text(entry, "target", where)
    try:
        parsed = parse_pattern(target)
    except ValueError:
        raise RuleFileError(f"{where}: invalid target {target!r}") from None
    if kind == "required" and (not parsed or not isinstance(parsed[-1], str)):
        raise RuleFileError(f"{where}: a required rule's target must end in a key name")

    description = _text(entry, "description", where)
    hint = _text(entry, "hint", where)

    default = "info" if kind == "known_keys" else "error"
    severity_name = entry.get("severity", default)
    if severity_name not in SEVERITIES:
        raise RuleFileError(f"{where}: 'severity' must be one of: {', '.join(SEVERITIES)}")
    severity = SEVERITIES[severity_name]

    if kind == "required":
        return required(rule_id, target, description, hint, severity)

    if kind == "type":
        types = _expected_types(entry.get("expected"), where)
        return typed(rule_id, target, types, description, hint, severity)

    if kind == "range":
        low, high = entry.get("min"), entry.get("max")
        if low is None and high is None:
            raise RuleFileError(f"{where}: a range rule needs 'min', 'max' or both")
        for key, value in (("min", low), ("max", high)):
            if value is not None and not _is_number(value):
                raise RuleFileError(f"{where}: '{key}' must be a number")
        if low is not None and high is not None and low > high:
            raise RuleFileError(f"{where}: 'min' is larger than 'max'")
        return bounded(rule_id, target, low, high, description, hint, severity)

    if kind == "one_of":
        values = entry.get("values")
        if (not isinstance(values, list) or not values
                or not all(isinstance(v, (str, int, float)) for v in values)):
            raise RuleFileError(f"{where}: 'values' must be a non-empty list of plain values")
        return choice(rule_id, target, values, description, hint, severity)

    # known_keys
    allowed = entry.get("allowed")
    if not isinstance(allowed, list) or not all(isinstance(k, str) for k in allowed):
        raise RuleFileError(f"{where}: 'allowed' must be a list of key names")
    return known_keys(rule_id, target, allowed, description, hint, severity)


def load_rules_file(path: str | FilePath, max_bytes: int = DEFAULT_MAX_BYTES) -> RuleCatalog:
    """Read and check a rules file. Raises ``RuleFileError`` on any problem."""
    loaded = load(path, max_bytes)
    if loaded.fatal:
        raise RuleFileError(loaded.fatal.message)
    data = loaded.data

    unknown = {str(k) for k in data} - TOP_LEVEL_FIELDS
    if unknown:
        raise RuleFileError(f"unknown top-level field(s): {', '.join(sorted(unknown))}")

    name = data.get("name", FilePath(path).stem)
    description = data.get("description", f"custom rules from {FilePath(path).name}")
    if not isinstance(name, str) or not isinstance(description, str):
        raise RuleFileError("'name' and 'description' must be text")

    entries = data.get("rules")
    if not isinstance(entries, list) or not entries:
        raise RuleFileError("'rules' must be a non-empty list")

    seen: set[str] = set()
    rules = tuple(_parse_rule(entry, i, seen) for i, entry in enumerate(entries))
    return RuleCatalog(name, description, rules)
