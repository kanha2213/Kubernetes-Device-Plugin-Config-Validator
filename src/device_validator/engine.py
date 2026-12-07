"""Run every rule over every node of a document and collect the findings."""

from .models import Finding, Rule
from .paths import format_path, matches
from .redact import summarize


def applies(rule: Rule, path: tuple, value) -> bool:
    """Should this rule look at this node?"""
    if rule.kind == "required":
        # A missing key has no node of its own, so we check its parent mapping
        # instead. For target "spec.image" we look at every node matching "spec".
        # If "spec" itself is missing, nothing matches, so there is no pile-up of errors.
        return isinstance(value, dict) and matches(rule.target[:-1], path)
    if rule.kind == "known_keys":
        return isinstance(value, dict) and matches(rule.target, path)
    return matches(rule.target, path)


def find_problems(rule: Rule, path: tuple, value) -> list:
    """Check one node with one rule.

    Returns a list of (path, message, observed) problems; empty if all is fine.
    """
    problems = []

    if rule.kind == "required":
        key = rule.target[-1]
        keys_present = [str(k) for k in value]
        if key not in keys_present:
            problems.append((path + (key,), "required key is missing", ""))

    elif rule.kind == "known_keys":
        # Vendors add their own fields, so unknown keys are only INFO findings.
        for key in value:
            if str(key) not in rule.allowed:
                child = path + (str(key),)
                problems.append((child, "unknown key for this plugin", summarize(child, value[key])))

    else:
        # type, range and one_of rules carry a ready-made check function.
        message = rule.check(value)
        if message:
            problems.append((path, message, summarize(path, value)))

    return problems


def evaluate(nodes: dict, rules: list, file_path: str) -> tuple:
    """Return (findings in document order, number of checks that were run)."""
    # Where each node appears in the file: 0 for the first, 1 for the next, ...
    order = {}
    for number, path in enumerate(nodes):
        order[path] = number

    results = []    # (position in file, rule ID, finding)
    evaluated = 0

    for rule in rules:
        for path, value in nodes.items():
            if not applies(rule, path, value):
                continue
            evaluated += 1
            for problem_path, message, observed in find_problems(rule, path, value):
                finding = Finding(
                    file_path=file_path, field_path=format_path(problem_path),
                    rule_id=rule.rule_id, severity=rule.severity,
                    message=message, observed=observed, hint=rule.hint,
                )
                # A missing key has no position of its own, so use its parent's.
                position = order.get(problem_path, order[path])
                results.append((position, rule.rule_id, finding))

    # Sort by position in the file, then by rule ID. Same input, same output order.
    results.sort(key=lambda result: (result[0], result[1]))
    return [finding for _, _, finding in results], evaluated
