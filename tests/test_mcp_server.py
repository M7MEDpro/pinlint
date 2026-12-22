import io
import json
from pathlib import Path

from pinlint.mcp_server import PROTOCOL_VERSION, handle_request, serve_stdio


def test_mcp_initialize_and_tools_list() -> None:
    init = handle_request({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}})
    assert init is not None
    assert init["result"]["protocolVersion"] == PROTOCOL_VERSION
    assert init["result"]["serverInfo"]["name"] == "pinlint"

    # Notifications produce no response.
    assert handle_request({"jsonrpc": "2.0", "method": "notifications/initialized"}) is None

    listing = handle_request({"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
    assert listing is not None
    tool_names = {tool["name"] for tool in listing["result"]["tools"]}
    assert tool_names == {"lint_code", "lint_path", "list_boards", "get_board_pinout"}


def test_mcp_lint_code_and_board_pinout() -> None:
    resp = handle_request(
        {
            "jsonrpc": "2.0",
            "id": 3,
            "method": "tools/call",
            "params": {
                "name": "lint_code",
                "arguments": {"code": "void setup() { pinMode(34, OUTPUT); }", "board": "esp32"},
            },
        }
    )
    assert resp is not None
    result = json.loads(resp["result"]["content"][0]["text"])
    assert result["ok"] is False
    assert result["diagnostics"][0]["rule"] == "PL003"

    pinout = handle_request(
        {
            "jsonrpc": "2.0",
            "id": 4,
            "method": "tools/call",
            "params": {"name": "get_board_pinout", "arguments": {"board": "esp32"}},
        }
    )
    assert pinout is not None
    board_data = json.loads(pinout["result"]["content"][0]["text"])
    assert 34 in board_data["input_only_pins"]


def test_mcp_lint_path_and_unknown_tool() -> None:
    example = Path(__file__).parent.parent / "examples" / "buggy_esp32.ino"
    resp = handle_request(
        {
            "jsonrpc": "2.0",
            "id": 5,
            "method": "tools/call",
            "params": {"name": "lint_path", "arguments": {"path": str(example), "board": "esp32"}},
        }
    )
    assert resp is not None
    result = json.loads(resp["result"]["content"][0]["text"])
    assert result["error_count"] >= 3

    unknown = handle_request(
        {
            "jsonrpc": "2.0",
            "id": 6,
            "method": "tools/call",
            "params": {"name": "no_such_tool", "arguments": {}},
        }
    )
    assert unknown is not None
    assert unknown["result"]["isError"] is True


def test_mcp_serve_stdio_roundtrip() -> None:
    lines = "\n".join(
        [
            json.dumps({"jsonrpc": "2.0", "id": 1, "method": "ping"}),
            json.dumps(
                {
                    "jsonrpc": "2.0",
                    "id": 2,
                    "method": "tools/call",
                    "params": {"name": "list_boards", "arguments": {}},
                }
            ),
        ]
    )
    out = io.StringIO()
    assert serve_stdio(stdin=io.StringIO(lines + "\n"), stdout=out) == 0
    responses = [json.loads(line) for line in out.getvalue().strip().splitlines()]
    assert len(responses) == 2
    assert responses[0]["id"] == 1
    boards = json.loads(responses[1]["result"]["content"][0]["text"])
    assert any(b["id"] == "esp32" for b in boards)
