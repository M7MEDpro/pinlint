"""Output formatters for terminal text, JSON, and GitHub Actions annotations."""

from __future__ import annotations

import json

from pinlint.rules import Diagnostic

_RED = "\033[31m"
_YELLOW = "\033[33m"
_GREEN = "\033[32m"
_CYAN = "\033[36m"
_BOLD = "\033[1m"
_DIM = "\033[2m"
_RESET = "\033[0m"


def format_text(diagnostics: list[Diagnostic], use_color: bool = True) -> str:
    """Format diagnostics in a compact, ruff-inspired terminal layout."""
    if not diagnostics:
        if use_color:
            return f"{_GREEN}{_BOLD}All checks passed!{_RESET} No pinout issues found."
        return "All checks passed! No pinout issues found."

    def c(code: str, text: str) -> str:
        return f"{code}{text}{_RESET}" if use_color else text

    blocks: list[str] = []
    for d in diagnostics:
        sev_color = _RED if d.severity == "error" else _YELLOW
        header = (
            f"{c(_BOLD, f'{d.filename}:{d.line}:{d.column}')}: "
            f"{c(sev_color + _BOLD, f'{d.rule} ({d.severity})')} {d.message}"
        )
        line_num = str(d.line)
        pad = " " * len(line_num)
        code_line = f"  {c(_DIM, f'{line_num} |')} {d.line_text}"
        caret_offset = max(d.column - 1, 0)
        pointer = f"  {c(_DIM, f'{pad} |')} {' ' * caret_offset}{c(sev_color + _BOLD, '^')}"
        hint = f"  {c(_CYAN, '= hint:')} {d.hint}"
        blocks.append("\n".join([header, code_line, pointer, hint]))

    errors = sum(1 for d in diagnostics if d.severity == "error")
    warnings = sum(1 for d in diagnostics if d.severity == "warning")
    parts: list[str] = []
    if errors:
        parts.append(f"{errors} error{'s' if errors != 1 else ''}")
    if warnings:
        parts.append(f"{warnings} warning{'s' if warnings != 1 else ''}")
    summary = c(_BOLD, f"Found {', '.join(parts)}.")
    return "\n\n".join(blocks) + "\n\n" + summary


def format_json(diagnostics: list[Diagnostic]) -> str:
    """Format diagnostics as structured JSON."""
    payload = {
        "ok": not any(d.severity == "error" for d in diagnostics),
        "error_count": sum(1 for d in diagnostics if d.severity == "error"),
        "warning_count": sum(1 for d in diagnostics if d.severity == "warning"),
        "diagnostics": [d.to_dict() for d in diagnostics],
    }
    return json.dumps(payload, indent=2)


def format_github(diagnostics: list[Diagnostic]) -> str:
    """Format diagnostics as GitHub Actions workflow annotations."""
    lines: list[str] = []
    for d in diagnostics:
        level = "error" if d.severity == "error" else "warning"
        msg = f"{d.message} Hint: {d.hint}".replace("%", "%25").replace("\n", "%0A")
        lines.append(
            f"::{level} file={d.filename},line={d.line},col={d.column},title={d.rule}::{msg}"
        )
    return "\n".join(lines)
