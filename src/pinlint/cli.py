"""Command-line interface for pinlint."""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence
from pathlib import Path

from pinlint import __version__
from pinlint.boards import BOARDS, resolve_board
from pinlint.engine import lint_path
from pinlint.formatters import format_github, format_json, format_text
from pinlint.mcp_server import serve_stdio
from pinlint.rules import RULE_CATALOG


def _parse_ignore(raw: str | None) -> set[str]:
    if not raw:
        return set()
    return {item.strip().upper() for item in raw.split(",") if item.strip()}


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="pinlint",
        description=(
            "Static hardware pinout & GPIO safety linter for Arduino, ESP32, "
            "RP2040, ESP8266 & ESPHome."
        ),
    )
    parser.add_argument("--version", action="version", version=f"pinlint {__version__}")

    sub = parser.add_subparsers(dest="command", required=True)

    check = sub.add_parser("check", help="Lint a sketch, source file, or project directory.")
    check.add_argument("path", nargs="?", default=".", help="File or directory to check.")
    check.add_argument(
        "-b",
        "--board",
        help=(
            "Target board ID or alias "
            "(auto-detected from platformio.ini / ESPHome YAML if omitted)."
        ),
    )
    check.add_argument(
        "--format",
        choices=("text", "json", "github"),
        default="text",
        help="Output format (default: text).",
    )
    check.add_argument(
        "--ignore",
        help="Comma-separated rule codes to ignore (e.g., PL005,PL009).",
    )
    check.add_argument(
        "--strict",
        action="store_true",
        help="Exit with code 1 on warnings as well as errors.",
    )
    check.add_argument(
        "--no-color",
        action="store_true",
        help="Disable ANSI color codes in text output.",
    )

    boards = sub.add_parser("boards", help="List supported boards or show pinout details.")
    boards.add_argument("board", nargs="?", help="Optional board ID or alias to inspect.")

    sub.add_parser("rules", help="List all pinlint rule codes and severities.")
    sub.add_parser("mcp", help="Run pinlint as a stdio MCP (Model Context Protocol) server.")

    return parser


def _cmd_check(args: argparse.Namespace) -> int:
    target = Path(args.path)
    try:
        diagnostics = lint_path(target, board=args.board, ignore=_parse_ignore(args.ignore))
    except (FileNotFoundError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    if args.format == "json":
        print(format_json(diagnostics))
    elif args.format == "github":
        output = format_github(diagnostics)
        if output:
            print(output)
    else:
        use_color = not args.no_color and sys.stdout.isatty()
        print(format_text(diagnostics, use_color=use_color))

    has_error = any(d.severity == "error" for d in diagnostics)
    if has_error or (args.strict and diagnostics):
        return 1
    return 0


def _cmd_boards(args: argparse.Namespace) -> int:
    if not args.board:
        for spec in BOARDS.values():
            aliases = ", ".join(spec.aliases[:3])
            print(f"{spec.id:<14} {spec.name:<36} (aliases: {aliases})")
        return 0

    spec = resolve_board(args.board)
    if spec is None:
        print(f"error: Unknown board '{args.board}'.", file=sys.stderr)
        return 2

    print(f"{spec.name} ({spec.id})")
    print(f"  Valid pins:      {sorted(spec.valid_pins)}")
    if spec.input_only_pins:
        print(f"  Input-only pins: {sorted(spec.input_only_pins)}")
    if spec.flash_pins:
        print(f"  Flash-reserved:  {sorted(spec.flash_pins)}")
    if spec.strapping_pins:
        print(f"  Strapping pins:  {sorted(spec.strapping_pins)}")
    if spec.adc_pins:
        print(f"  ADC pins:        {sorted(spec.adc_pins)}")
    if spec.adc2_pins:
        print(f"  ADC2 (no WiFi):  {sorted(spec.adc2_pins)}")
    if spec.pwm_pins:
        print(f"  PWM pins:        {sorted(spec.pwm_pins)}")
    if spec.uart0_pins:
        print(f"  UART0 TX/RX:     {sorted(spec.uart0_pins)}")
    if spec.notes:
        print(f"  Notes:           {spec.notes}")
    return 0


def _cmd_rules() -> int:
    for code, (severity, desc) in RULE_CATALOG.items():
        print(f"{code}  {severity:<8} {desc}")
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    """Entry point for the pinlint CLI."""
    parser = _build_parser()
    args = parser.parse_args(argv)

    if args.command == "check":
        return _cmd_check(args)
    if args.command == "boards":
        return _cmd_boards(args)
    if args.command == "rules":
        return _cmd_rules()
    if args.command == "mcp":
        return serve_stdio()
    return 2
