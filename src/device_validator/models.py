"""Shared data types used by every stage of the pipeline.

This module imports nothing from the rest of the project, so it can never
take part in a circular import.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Callable, Optional, Tuple, Union

# A field path is a tuple of mapping keys (str) and list indexes (int),
# e.g. ("spec", "devices", 0, "memory", "limit").
PathKey = Union[str, int]
Path = Tuple[Any, ...]

# A check receives one value and returns a problem message, or None if the
# value is fine.
Check = Callable[[Any], Optional[str]]


class Severity(Enum):
    ERROR = "error"
    WARNING = "warning"
    INFO = "info"


@dataclass(frozen=True)
class Rule:
    rule_id: str
    pattern: str          # human-readable target, e.g. "spec.devices[*].name"
    target: Path          # parsed form of ``pattern``; may contain wildcards
    kind: str             # "required" | "type" | "range" | "one_of" | "known_keys"
    severity: Severity
    description: str      # what the rule protects against
    hint: str             # how to fix a violation
    check: Optional[Check] = None
    allowed: frozenset = frozenset()   # only used by "known_keys" rules


@dataclass(frozen=True)
class Finding:
    file_path: str
    field_path: str       # display form, e.g. "spec.devices[0].name"; "" for file-level
    rule_id: str
    severity: Severity
    message: str
    observed: str         # already redacted and shortened; "" when nothing to show
    hint: str


@dataclass
class Report:
    """Everything known about one validated file."""

    file_path: str
    findings: list[Finding] = field(default_factory=list)
    rules_evaluated: int = 0
    fatal: bool = False

    def count(self, severity: Severity) -> int:
        return sum(1 for f in self.findings if f.severity is severity)

    @property
    def errors(self) -> int:
        return self.count(Severity.ERROR)

    @property
    def warnings(self) -> int:
        return self.count(Severity.WARNING)

    @property
    def infos(self) -> int:
        return self.count(Severity.INFO)

    def passed(self, strict: bool = False) -> bool:
        if self.fatal or self.errors:
            return False
        return not (strict and self.warnings)
