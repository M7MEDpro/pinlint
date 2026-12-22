"""Zero-dependency MCP (Model Context Protocol) stdio server for pinlint."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any, TextIO

from pinlint.boards import BOARDS, resolve_board
from pinlint.engine import lint_path, lint_source

PROTOCOL_VERSION = "2024-11-05"
SERVER_NAME = "pinlint"
SERVER_VERSION = "0.1.0"

TOOLS: list[dict[str, Any]] = [
    {
        "name": "lint_code",
        "description": (
            "Statically lint Arduino/ESP32/RP2040/ESP8266 C/C++ or ESPHome YAML source code "
            "for hardware pinout and electrical safety bugs (input-only outputs, SPI flash pins, "
            "ADC2 + WiFi conflicts, strapping pins, duplicate GPIO roles, PWM/ADC limits, UART0)."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "code": {"type": "string", "description": "Source code to lint."},
                "board": {
                    "type": "string",
                    "description": (
                        "Target board ID or alias (e.g., esp32, esp32-s3, esp32-c3, "
                        "esp8266, arduino-uno, arduino-nano, rp2040)."
                    ),
                    "default": "esp32",
                },
                "filename": {
                    "type": "string",
                    "description": (
                        "Virtual filename (extension selects C++ vs ESPHome YAML parser)."
                    ),
                    "default": "sketch.ino",
                },
                "ignore": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "Rule codes to ignore (e.g., ['PL005', 'PL009']).",
                    "default": [],
                },
            },
            "required": ["code"],
        },
    },
    {
        "name": "lint_path",
        "description": (
            "Lint a local file or directory for hardware pinout bugs. "
            "Auto-detects the target board from platformio.ini or ESPHome YAML if omitted."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "File or directory path to lint."},
                "board": {
                    "type": "string",
                    "description": "Optional target board ID or alias.",
                },
                "ignore": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "Rule codes to ignore (e.g., ['PL005']).",
                    "default": [],
                },
            },
            "required": ["path"],
        },
    },
    {
        "name": "list_boards",
        "description": "List all supported microcontroller boards and their common aliases.",
        "inputSchema": {"type": "object", "properties": {}},
    },
    {
        "name": "get_board_pinout",
        "description": (
            "Return detailed GPIO capability constraints for a board: valid pins, input-only, "
            "flash-reserved, strapping, ADC, ADC2 (WiFi-shared), PWM, UART0, and pin aliases."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "board": {"type": "string", "description": "Board ID or alias (e.g., esp32)."},
            },
            "required": ["board"],
        },
    },
]


def _text_result(payload: object, is_error: bool = False) -> dict[str, Any]:
    text = payload if isinstance(payload, str) else json.dumps(payload, indent=2)
    return {
        "content": [{"type": "text", "text": text}],
        "isError": is_error,
    }


def _call_tool(name: str, args: dict[str, Any]) -> dict[str, Any]:
    if name == "lint_code":
        code = args.get("code")
        if not isinstance(code, str):
            return _text_result("Parameter 'code' must be a string.", is_error=True)
        board = str(args.get("board", "esp32"))
        filename = str(args.get("filename", "sketch.ino"))
        ignore = {str(r).upper() for r in args.get("ignore", [])}
        try:
            diagnostics = lint_source(code, board=board, filename=filename, ignore=ignore)
        except ValueError as exc:
            return _text_result(str(exc), is_error=True)
        return _text_result(
            {
                "ok": not any(d.severity == "error" for d in diagnostics),
                "board": board,
                "error_count": sum(1 for d in diagnostics if d.severity == "error"),
                "warning_count": sum(1 for d in diagnostics if d.severity == "warning"),
                "diagnostics": [d.to_dict() for d in diagnostics],
            }
        )

    if name == "lint_path":
        raw_path = args.get("path")
        if not isinstance(raw_path, str):
            return _text_result("Parameter 'path' must be a string.", is_error=True)
        board = str(args["board"]) if args.get("board") else None
        ignore = {str(r).upper() for r in args.get("ignore", [])}
        try:
            diagnostics = lint_path(Path(raw_path), board=board, ignore=ignore)
        except (FileNotFoundError, ValueError) as exc:
            return _text_result(str(exc), is_error=True)
        return _text_result(
            {
                "ok": not any(d.severity == "error" for d in diagnostics),
                "error_count": sum(1 for d in diagnostics if d.severity == "error"),
                "warning_count": sum(1 for d in diagnostics if d.severity == "warning"),
                "diagnostics": [d.to_dict() for d in diagnostics],
            }
        )

    if name == "list_boards":
        return _text_result(
            [
                {"id": spec.id, "name": spec.name, "aliases": list(spec.aliases)}
                for spec in BOARDS.values()
            ]
        )

    if name == "get_board_pinout":
        board = str(args.get("board", ""))
        spec = resolve_board(board)
        if spec is None:
            return _text_result(f"Unknown board '{board}'.", is_error=True)
        return _text_result(spec.to_dict())

    return _text_result(f"Unknown tool '{name}'.", is_error=True)


def handle_request(request: dict[str, Any]) -> dict[str, Any] | None:
    """Handle a single JSON-RPC 2.0 MCP message. Returns None for notifications."""
    method = request.get("method")
    req_id = request.get("id")
    params = request.get("params") or {}

    if method == "initialize":
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {
                "protocolVersion": PROTOCOL_VERSION,
                "capabilities": {"tools": {}},
                "serverInfo": {"name": SERVER_NAME, "version": SERVER_VERSION},
            },
        }

    if method in {"notifications/initialized", "initialized", "notifications/cancelled"}:
        return None

    if method == "ping":
        return {"jsonrpc": "2.0", "id": req_id, "result": {}}

    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": req_id, "result": {"tools": TOOLS}}

    if method == "tools/call":
        tool_name = str(params.get("name", ""))
        arguments = params.get("arguments") or {}
        if not isinstance(arguments, dict):
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "error": {"code": -32602, "message": "Tool arguments must be an object."},
            }
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": _call_tool(tool_name, arguments),
        }

    if req_id is None:
        return None

    return {
        "jsonrpc": "2.0",
        "id": req_id,
        "error": {"code": -32601, "message": f"Method not found: {method}"},
    }


def serve_stdio(stdin: TextIO | None = None, stdout: TextIO | None = None) -> int:
    """Run the line-delimited JSON-RPC 2.0 MCP server loop over stdio."""
    in_stream = stdin if stdin is not None else sys.stdin
    out_stream = stdout if stdout is not None else sys.stdout

    for line in in_stream:
        raw = line.strip()
        if not raw:
            continue
        try:
            message = json.loads(raw)
        except json.JSONDecodeError as exc:
            err = {
                "jsonrpc": "2.0",
                "id": None,
                "error": {"code": -32700, "message": f"Parse error: {exc}"},
            }
            out_stream.write(json.dumps(err) + "\n")
            out_stream.flush()
            continue

        if not isinstance(message, dict):
            continue
        response = handle_request(message)
        if response is not None:
            out_stream.write(json.dumps(response) + "\n")
            out_stream.flush()
    return 0
