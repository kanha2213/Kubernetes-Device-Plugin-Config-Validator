"""Load rules from a YAML or JSON file (the --rules-file option).

A rules file lets someone describe a different device plugin without writing
Python. Example:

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

Each entry becomes the same kind of Rule object as the built-in rules, so the
engine cannot tell the difference. Any mistake in the file stops the program
with exit code 2, because a half-loaded rule list would silently skip checks.
"""

from dataclasses import dataclass
from pathlib import Path as FilePath

from ..loader import DEFAULT_MAX_BYTES, load
from ..models import Severity
from ..paths import parse_pattern
from .builders import bounded, choice, known_keys, required, typed


class RuleFileError(Exception):
    """Something is wrong with the rules file."""


@dataclass
class RuleCatalog:
    name: str
    description: str
    rules: list


# Type names a rules file may use, and the Python types they mean.
# "number" also accepts whole numbers, because 4 is a valid number.
TYPE_NAMES = {
    "string": (str,),
    "integer": (int,),
    "number": (int, float),
    "boolean": (bool,),
    "mapping": (dict,),
    "list": (list,),
}

SEVERITIES = {"error": Severity.ERROR, "warning": Severity.WARNING, "info": Severity.INFO}

# Fields every rule may have, plus the extra fields each kind of check needs.
COMMON_FIELDS = {"id", "check", "target", "severity", "description", "hint"}
EXTRA_FIELDS = {
    "required": set(),
    "type": {"expected"},
    "range": {"min", "max"},
    "one_of": {"values"},
    "known_keys": {"allowed"},
}


def load_rules_file(path, max_bytes: int = DEFAULT_MAX_BYTES) -> RuleCatalog:
    """Read and check a whole rules file. Raises RuleFileError on any problem."""
    # Use the same safe loader as for config files.
    loaded = load(path, max_bytes)
    if loaded.fatal:
        raise RuleFileError(loaded.fatal.message)
    data = loaded.data

    unknown = {str(key) for key in data} - {"name", "description", "rules"}
    if unknown:
        raise RuleFileError(f"unknown top-level field(s): {', '.join(sorted(unknown))}")

    name = data.get("name", FilePath(path).stem)   # default: the file name without .yaml
    description = data.get("description", f"custom rules from {FilePath(path).name}")
    if not isinstance(name, str) or not isinstance(description, str):
        raise RuleFileError("'name' and 'description' must be text")

    entries = data.get("rules")
    if not isinstance(entries, list) or not entries:
        raise RuleFileError("'rules' must be a non-empty list")

    rules = []
    seen_ids = set()
    for number, entry in enumerate(entries):
        rule = read_rule(entry, f"rules[{number}]")
        if rule.rule_id in seen_ids:
            raise RuleFileError(f"rules[{number}] ({rule.rule_id}): duplicate rule ID")
        seen_ids.add(rule.rule_id)
        rules.append(rule)

    return RuleCatalog(name, description, rules)


def read_rule(entry, where: str):
    """Check one entry of the 'rules' list and turn it into a Rule.

    'where' (for example "rules[2] (K003)") starts every error message, so the
    user knows which entry to fix.
    """
    if not isinstance(entry, dict):
        raise RuleFileError(f"{where}: each rule must be a mapping")

    kind = entry.get("check")
    if kind not in EXTRA_FIELDS:
        raise RuleFileError(f"{where}: 'check' must be one of: {', '.join(EXTRA_FIELDS)}")

    unknown = {str(key) for key in entry} - COMMON_FIELDS - EXTRA_FIELDS[kind]
    if unknown:
        raise RuleFileError(f"{where}: unknown field(s) for a {kind} rule: {', '.join(sorted(unknown))}")

    rule_id = read_text(entry, "id", where)
    where = f"{where} ({rule_id})"
    if rule_id.upper().startswith("F"):
        raise RuleFileError(f"{where}: IDs starting with F are reserved for file errors")

    target = read_text(entry, "target", where)
    try:
        parts = parse_pattern(target)
    except ValueError:
        raise RuleFileError(f"{where}: invalid target {target!r}")
    if kind == "required" and (not parts or not isinstance(parts[-1], str)):
        raise RuleFileError(f"{where}: a required rule's target must end in a key name")

    description = read_text(entry, "description", where)
    hint = read_text(entry, "hint", where)

    default_severity = "info" if kind == "known_keys" else "error"
    severity_name = entry.get("severity", default_severity)
    if severity_name not in SEVERITIES:
        raise RuleFileError(f"{where}: 'severity' must be one of: {', '.join(SEVERITIES)}")
    severity = SEVERITIES[severity_name]

    # Build the rule with the same helpers the built-in profile uses.
    if kind == "required":
        return required(rule_id, target, description, hint, severity)
    if kind == "type":
        types = read_types(entry, where)
        return typed(rule_id, target, types, description, hint, severity)
    if kind == "range":
        low, high = read_range(entry, where)
        return bounded(rule_id, target, low, high, description, hint, severity)
    if kind == "one_of":
        values = read_values(entry, where)
        return choice(rule_id, target, values, description, hint, severity)
    allowed = read_allowed(entry, where)
    return known_keys(rule_id, target, allowed, description, hint, severity)


def read_text(entry: dict, field: str, where: str) -> str:
    value = entry.get(field)
    if not isinstance(value, str) or value.strip() == "":
        raise RuleFileError(f"{where}: '{field}' must be non-empty text")
    return value


def read_types(entry: dict, where: str) -> tuple:
    """'expected: string' or 'expected: [integer, number]' -> a tuple of Python types."""
    names = entry.get("expected")
    if isinstance(names, str):
        names = [names]
    if not isinstance(names, list) or not names or not all(isinstance(n, str) for n in names):
        raise RuleFileError(f"{where}: 'expected' must be a type name or a list of type names")
    types = []
    for name in names:
        if name not in TYPE_NAMES:
            raise RuleFileError(f"{where}: unknown type {name!r}; use one of: {', '.join(TYPE_NAMES)}")
        for python_type in TYPE_NAMES[name]:
            if python_type not in types:
                types.append(python_type)
    return tuple(types)


def is_number(value) -> bool:
    # True and False count as numbers in Python (bool is a kind of int), so exclude them.
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def read_range(entry: dict, where: str) -> tuple:
    low = entry.get("min")
    high = entry.get("max")
    if low is None and high is None:
        raise RuleFileError(f"{where}: a range rule needs 'min', 'max' or both")
    if low is not None and not is_number(low):
        raise RuleFileError(f"{where}: 'min' must be a number")
    if high is not None and not is_number(high):
        raise RuleFileError(f"{where}: 'max' must be a number")
    if low is not None and high is not None and low > high:
        raise RuleFileError(f"{where}: 'min' is larger than 'max'")
    return low, high


def read_values(entry: dict, where: str) -> list:
    values = entry.get("values")
    if not isinstance(values, list) or not values:
        raise RuleFileError(f"{where}: 'values' must be a non-empty list of plain values")
    for value in values:
        if not isinstance(value, (str, int, float)):
            raise RuleFileError(f"{where}: 'values' must be a non-empty list of plain values")
    return values


def read_allowed(entry: dict, where: str) -> list:
    allowed = entry.get("allowed")
    if not isinstance(allowed, list) or not all(isinstance(key, str) for key in allowed):
        raise RuleFileError(f"{where}: 'allowed' must be a list of key names")
    return allowed
