"""Turn a file path into Python data, or into exactly one fatal finding.

The loader never raises. Every problem becomes a ``Finding`` with an
``F0xx`` rule ID, so the caller can report it and move on.
"""

import json
from dataclasses import dataclass
from pathlib import Path as FilePath
from typing import Any, Optional

import yaml

from .models import Finding, Severity

DEFAULT_MAX_BYTES = 1024 * 1024  # 1 MiB

# PyYAML's safe loader, the same one yaml.safe_load uses. CSafeLoader is that
# safe loader written in C, which is about 10 times faster; if PyYAML was
# installed without its C part, fall back to the pure-Python SafeLoader.
SAFE_LOADER = getattr(yaml, "CSafeLoader", yaml.SafeLoader)


@dataclass
class LoadResult:
    data: Optional[dict] = None
    fatal: Optional[Finding] = None


def _fatal(file_path: str, rule_id: str, message: str, hint: str) -> LoadResult:
    return LoadResult(fatal=Finding(
        file_path=file_path, field_path="", rule_id=rule_id,
        severity=Severity.ERROR, message=message, observed="", hint=hint,
    ))


def human_size(n: int) -> str:
    if n >= 1024 * 1024:
        return f"{n / (1024 * 1024):.1f} MiB"
    if n >= 1024:
        return f"{n / 1024:.1f} KiB"
    return f"{n} bytes"


def type_name(value: Any) -> str:
    """Friendly name for a parsed value's type."""
    if isinstance(value, bool):
        return "boolean"
    if value is None:
        return "null"
    names = {int: "integer", float: "number", str: "string", dict: "mapping", list: "list"}
    for py_type, name in names.items():
        if isinstance(value, py_type):
            return name
    return type(value).__name__


def load(path: str | FilePath, max_bytes: int = DEFAULT_MAX_BYTES) -> LoadResult:
    name = str(path)
    p = FilePath(path)

    # F001: the file must exist and be a regular file.
    if not p.exists():
        return _fatal(name, "F001", "file not found", "Check the path and try again")
    if not p.is_file():
        return _fatal(name, "F001", "not a regular file", "Pass a .json, .yaml or .yml file, or a directory")

    # F002: check the size *before* reading, so huge files never reach memory.
    size = p.stat().st_size
    if size > max_bytes:
        return _fatal(name, "F002", f"file is {human_size(size)}; limit is {human_size(max_bytes)}",
                      "Use --max-size to raise the limit if this file is legitimate")

    # F003: the file must be readable UTF-8 text.
    try:
        text = p.read_bytes().decode("utf-8-sig")
    except PermissionError:
        return _fatal(name, "F003", "file could not be read (permission denied)",
                      "Check the file's permissions")
    except UnicodeDecodeError:
        return _fatal(name, "F003", "file is not valid UTF-8 text", "Save the file as UTF-8 text")

    # F004: nothing to validate.
    if not text.strip():
        return _fatal(name, "F004", "document is empty", "Add the plugin configuration to the file")

    # F005: parse safely. Messages use line/column only: parser error text
    # quotes the broken line, which could contain a password.
    if p.suffix.lower() == ".json":
        try:
            data = json.loads(text)
        except json.JSONDecodeError as exc:
            return _fatal(name, "F005", f"JSON syntax error at line {exc.lineno}, column {exc.colno}",
                          "Fix the JSON syntax near that position")
        except RecursionError:
            return _fatal(name, "F007", "document is nested too deeply to parse",
                          "Reduce the nesting depth of the document")
    else:
        try:
            # The safe loader builds only plain data (dict, list, str, int, ...).
            # It never creates Python objects or runs code from the file.
            data = yaml.load(text, Loader=SAFE_LOADER)
        except yaml.MarkedYAMLError as exc:
            mark = exc.problem_mark or exc.context_mark
            where = f" at line {mark.line + 1}, column {mark.column + 1}" if mark else ""
            if "expected a single document" in str(exc.context or ""):
                return _fatal(name, "F005", "file contains more than one YAML document",
                              "Keep exactly one YAML document per file")
            if isinstance(exc, yaml.constructor.ConstructorError):
                return _fatal(name, "F005", f"unsupported YAML tag{where}",
                              "Remove custom tags such as !!python/...; only plain data is allowed")
            return _fatal(name, "F005", f"YAML syntax error{where}",
                          "Fix the YAML syntax (often indentation) near that position")
        except yaml.YAMLError:
            return _fatal(name, "F005", "YAML syntax error", "Fix the YAML syntax")
        except RecursionError:
            return _fatal(name, "F007", "document is nested too deeply to parse",
                          "Reduce the nesting depth of the document")

    # A YAML file with only comments parses to None.
    if data is None:
        return _fatal(name, "F004", "document is empty", "Add the plugin configuration to the file")

    # F006: rules address keys, so the top level must be a mapping.
    if not isinstance(data, dict):
        return _fatal(name, "F006", f"top level must be a mapping, got {type_name(data)}",
                      "Start the file with key: value pairs")

    return LoadResult(data=data)
