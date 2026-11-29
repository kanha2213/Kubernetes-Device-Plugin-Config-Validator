"""Run a rule profile over a node map and collect findings."""

from __future__ import annotations

from .models import Finding, Rule
from .paths import format_path, matches
from .redact import summarize
from .traverser import NodeMap


def evaluate(nodes: NodeMap, rules: list[Rule], file_path: str) -> tuple[list[Finding], int]:
    """Return the findings (in document order) and how many checks were run."""
    position = {path: i for i, path in enumerate(nodes)}
    collected: list[tuple[int, str, Finding]] = []
    evaluated = 0

    def add(rule: Rule, path, pos: int, message: str, observed: str) -> None:
        collected.append((pos, rule.rule_id, Finding(
            file_path=file_path, field_path=format_path(path), rule_id=rule.rule_id,
            severity=rule.severity, message=message, observed=observed, hint=rule.hint,
        )))

    for rule in rules:
        if rule.kind == "required":
            # A missing key cannot be visited, so check each matching *parent*.
            # If the parent itself is missing, nothing matches: no cascade.
            parent, child = rule.target[:-1], rule.target[-1]
            for path, value in nodes.items():
                if isinstance(value, dict) and matches(parent, path):
                    evaluated += 1
                    if child not in {str(k) for k in value}:
                        add(rule, path + (child,), position[path], "required key is missing", "")

        elif rule.kind == "known_keys":
            # Vendor extensions are common, so unknown keys are reported as INFO.
            for path, value in nodes.items():
                if isinstance(value, dict) and matches(rule.target, path):
                    evaluated += 1
                    for key in value:
                        child = path + (key if isinstance(key, str) else str(key),)
                        if str(key) not in rule.allowed:
                            add(rule, child, position.get(child, position[path]),
                                "unknown key for this plugin", summarize(child, value[key]))

        else:
            for path, value in nodes.items():
                if matches(rule.target, path):
                    evaluated += 1
                    problem = rule.check(value)
                    if problem:
                        add(rule, path, position[path], problem, summarize(path, value))

    # Sorting makes the output deterministic: same input, same output.
    collected.sort(key=lambda item: (item[0], item[1]))
    return [finding for _, _, finding in collected], evaluated
