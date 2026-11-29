"""Human-readable terminal report."""

from __future__ import annotations

from ..models import Report, Rule, Severity

RESET, BOLD, DIM = "\033[0m", "\033[1m", "\033[2m"
RED, YELLOW, GREEN, CYAN = "\033[31m", "\033[33m", "\033[32m", "\033[36m"
SEVERITY_COLOR = {Severity.ERROR: RED, Severity.WARNING: YELLOW, Severity.INFO: CYAN}

PATH_WIDTH_MAX = 40
RULE_LINE = "─" * 72


def _plural(n: int, word: str) -> str:
    return f"{n} {word}{'' if n == 1 else 's'}"


def render(reports: list[Report], color: bool = False, strict: bool = False) -> str:
    def paint(text: str, *codes: str) -> str:
        return f"{''.join(codes)}{text}{RESET}" if color else text

    blocks = []
    for report in reports:
        lines = [paint(report.file_path, BOLD)]
        if not report.findings:
            lines.append(f"  {paint('✓ PASSED', GREEN, BOLD)}  "
                         f"{_plural(report.rules_evaluated, 'rule')} evaluated · no problems found")
            blocks.append("\n".join(lines))
            continue

        shown = [f.field_path or "(file)" for f in report.findings]
        width = min(max(len(p) for p in shown), PATH_WIDTH_MAX)
        for finding, path in zip(report.findings, shown):
            label = paint(finding.severity.name.ljust(7), SEVERITY_COLOR[finding.severity], BOLD)
            line = f"  {label}  {path.ljust(width)}  {finding.rule_id}  {finding.message}"
            if finding.observed:
                line += paint(f" (got {finding.observed})", DIM)
            lines.append(line)
            if finding.hint:
                lines.append(" " * 11 + paint(f"↳ {finding.hint}", DIM))

        status = paint("PASSED", GREEN, BOLD) if report.passed(strict) else paint("FAILED", RED, BOLD)
        summary = ("file could not be validated" if report.fatal
                   else f"{_plural(report.rules_evaluated, 'rule')} evaluated")
        parts = [summary, _plural(report.errors, "error"), _plural(report.warnings, "warning")]
        if report.infos:
            parts.append(f"{report.infos} info")
        lines.append(paint(RULE_LINE, DIM))
        lines.append("  " + " · ".join(parts) + f" · {status}")
        blocks.append("\n".join(lines))

    if len(reports) > 1:
        failed = sum(1 for r in reports if not r.passed(strict))
        blocks.append(f"{_plural(len(reports), 'file')} checked · "
                      f"{len(reports) - failed} passed · {failed} failed")
    return "\n\n".join(blocks)


def render_rules(rules: list[Rule], profile: str, description: str) -> str:
    """The catalog shown by ``device-validator rules``."""
    width = max(len(r.pattern) for r in rules)
    lines = [f"Profile: {profile} ({description})", ""]
    lines.append(f"{'ID':<6}{'SEVERITY':<10}{'TARGET':<{width + 2}}DESCRIPTION")
    for r in rules:
        lines.append(f"{r.rule_id:<6}{r.severity.name:<10}{r.pattern:<{width + 2}}{r.description}")
    return "\n".join(lines)
