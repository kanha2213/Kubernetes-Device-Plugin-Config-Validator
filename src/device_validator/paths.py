"""Field paths: tuples internally, readable strings for display.

Paths are tuples rather than dotted strings because Kubernetes keys often
contain dots (``intel.com/gpu``). As a string, ``labels.intel.com/gpu`` would
be ambiguous; as a tuple ``("labels", "intel.com/gpu")`` it is exact.
"""

from __future__ import annotations

import json
import re

from .models import Path


class _Wildcard:
    """Pattern segment that matches any single key or list index."""

    def __repr__(self) -> str:
        return "*"


WILDCARD = _Wildcard()

_SIMPLE_KEY = re.compile(r"^[A-Za-z_][A-Za-z0-9_-]*$")

_TOKEN = re.compile(
    r"""
    (?P<dot>\.)?
    (?:
        (?P<name>[A-Za-z_][A-Za-z0-9_-]*)
      | (?P<star>\*)
      | \[(?P<index>\d+)\]
      | \[(?P<anyindex>\*)\]
      | \["(?P<quoted>(?:[^"\\]|\\.)*)"\]
    )
    """,
    re.VERBOSE,
)


def format_path(path: Path) -> str:
    """Turn ``("spec", "devices", 0)`` into ``spec.devices[0]``.

    Keys that are not simple names are quoted: ``labels["intel.com/gpu"]``.
    The root path is shown as ``(root)``.
    """
    if not path:
        return "(root)"
    out = ""
    for segment in path:
        if segment is WILDCARD:
            out += "[*]"
        elif isinstance(segment, int):
            out += f"[{segment}]"
        elif _SIMPLE_KEY.match(segment):
            out += ("." if out else "") + segment
        else:
            # json.dumps escapes quotes and control characters, so odd keys
            # cannot break the terminal output.
            out += f"[{json.dumps(segment, ensure_ascii=False)}]"
    return out


def parse_pattern(text: str) -> Path:
    """Parse a rule target such as ``spec.devices[*].memory.limit``.

    ``*`` (as a dotted segment or ``[*]``) matches any key or list index.
    """
    if text in ("", "(root)"):
        return ()
    parts: list = []
    pos = 0
    while pos < len(text):
        m = _TOKEN.match(text, pos)
        if not m or m.end() == pos:
            raise ValueError(f"invalid path pattern: {text!r}")
        is_name = m.group("name") is not None or m.group("star") is not None
        if is_name and bool(parts) != bool(m.group("dot")):
            raise ValueError(f"invalid path pattern: {text!r}")
        if not is_name and m.group("dot"):
            raise ValueError(f"invalid path pattern: {text!r}")

        if m.group("name") is not None:
            parts.append(m.group("name"))
        elif m.group("star") is not None or m.group("anyindex") is not None:
            parts.append(WILDCARD)
        elif m.group("index") is not None:
            parts.append(int(m.group("index")))
        else:
            parts.append(json.loads(f'"{m.group("quoted")}"'))
        pos = m.end()
    return tuple(parts)


def matches(pattern: Path, path: Path) -> bool:
    """True if ``path`` fits ``pattern`` segment by segment."""
    if len(pattern) != len(path):
        return False
    for want, have in zip(pattern, path):
        if want is WILDCARD:
            continue
        # Compare types too, so index 0 never matches the key "0".
        if type(want) is not type(have) or want != have:
            return False
    return True
