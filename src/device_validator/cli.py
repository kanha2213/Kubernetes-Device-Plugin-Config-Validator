"""Command-line interface: the only module that prints or sets the exit code.

Exit codes:
    0  every file is valid (warnings allowed unless --strict)
    1  validation errors (or warnings with --strict)
    2  a file could not be read or parsed, or the command was used wrongly
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path as FilePath

from . import __version__
from .engine import evaluate
from .loader import DEFAULT_MAX_BYTES, load
from .models import Finding, Report, Rule, Severity
from .reporters import json as json_reporter
from .reporters import text as text_reporter
from .rules import DEFAULT_PROFILE, get_profile, profile_description, profile_names
from .rules.external import RuleFileError, load_rules_file
from .traverser import LimitExceeded, walk

CONFIG_SUFFIXES = {".json", ".yaml", ".yml"}


def _positive_int(text: str) -> int:
    value = int(text)
    if value <= 0:
        raise argparse.ArgumentTypeError("must be a positive number")
    return value


def _add_catalog_options(parser: argparse.ArgumentParser) -> None:
    """--profile and --rules-file choose the rule catalog; only one may be given."""
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--profile", choices=profile_names(),
                       help=f"built-in rule catalog (default: {DEFAULT_PROFILE})")
    group.add_argument("--rules-file", metavar="PATH",
                       help="load the rule catalog from a YAML/JSON file instead of a built-in profile")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="device-validator",
        description="Validate Kubernetes device plugin configuration files offline.",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    check = sub.add_parser("check", help="validate configuration files",
                           description="Validate JSON/YAML device plugin configuration files.")
    check.add_argument("--file", "-f", action="append", required=True, metavar="PATH",
                       help="file or directory to validate (repeatable)")
    _add_catalog_options(check)
    check.add_argument("--format", choices=["text", "json"], default="text",
                       help="report format (default: text)")
    check.add_argument("--strict", action="store_true", help="treat warnings as failures")
    check.add_argument("--verbose", "-v", action="store_true",
                       help="also show INFO findings such as unknown vendor keys")
    check.add_argument("--max-size", type=_positive_int, default=DEFAULT_MAX_BYTES, metavar="BYTES",
                       help=f"largest file accepted (default: {DEFAULT_MAX_BYTES})")

    rules = sub.add_parser("rules", help="list the rules in a profile or rules file")
    _add_catalog_options(rules)
    return parser


def resolve_catalog(args: argparse.Namespace) -> tuple[str, str, list[Rule]]:
    """Return (name, description, rules) for the chosen profile or rules file."""
    if args.rules_file:
        catalog = load_rules_file(args.rules_file)
        return catalog.name, catalog.description, list(catalog.rules)
    name = args.profile or DEFAULT_PROFILE
    return name, profile_description(name), get_profile(name)


def expand_paths(paths: list[str]) -> list[str]:
    """Replace each directory with the config files inside it (recursively)."""
    files: list[str] = []
    for raw in paths:
        p = FilePath(raw)
        if p.is_dir():
            files.extend(str(f) for f in sorted(p.rglob("*"))
                         if f.is_file() and f.suffix.lower() in CONFIG_SUFFIXES)
        else:
            files.append(raw)  # missing paths are reported by the loader (F001)
    return files


def validate_file(path: str, rules, max_bytes: int, verbose: bool) -> Report:
    loaded = load(path, max_bytes)
    if loaded.fatal:
        return Report(path, [loaded.fatal], fatal=True)
    try:
        nodes = walk(loaded.data)
    except LimitExceeded as exc:
        what = (f"nesting deeper than {exc.limit} levels" if exc.kind == "depth"
                else f"more than {exc.limit:,} nodes")
        return Report(path, [Finding(path, "", "F007", Severity.ERROR,
                                     f"document has {what}", "",
                                     "Reduce nesting, or remove repeated YAML aliases")], fatal=True)
    findings, evaluated = evaluate(nodes, rules, path)
    if not verbose:
        findings = [f for f in findings if f.severity is not Severity.INFO]
    return Report(path, findings, evaluated)


def decide_exit_code(reports: list[Report], strict: bool) -> int:
    if any(r.fatal for r in reports):
        return 2
    if any(r.errors or (strict and r.warnings) for r in reports):
        return 1
    return 0


def _use_color() -> bool:
    return sys.stdout.isatty() and "NO_COLOR" not in os.environ


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    try:
        args = parser.parse_args(argv)
    except SystemExit as exc:  # --help, --version or a usage error
        return int(exc.code or 0)

    try:
        name, description, rules = resolve_catalog(args)
    except RuleFileError as exc:
        print(f"device-validator: error: rules file {args.rules_file}: {exc}", file=sys.stderr)
        return 2

    if args.command == "rules":
        print(text_reporter.render_rules(rules, name, description))
        return 0

    files = expand_paths(args.file)
    if not files:
        print("device-validator: error: no .json, .yaml or .yml files found", file=sys.stderr)
        return 2

    reports = [validate_file(f, rules, args.max_size, args.verbose) for f in files]
    code = decide_exit_code(reports, args.strict)

    if args.format == "json":
        print(json_reporter.render(reports, code, args.strict))
    else:
        print(text_reporter.render(reports, color=_use_color(), strict=args.strict))
    return code
