import json
from pathlib import Path

import pytest

from pinlint.cli import main


def test_cli_check_buggy_example_returns_nonzero(capsys: pytest.CaptureFixture[str]) -> None:
    example = Path(__file__).parent.parent / "examples" / "buggy_esp32.ino"
    exit_code = main(["check", str(example), "--board", "esp32", "--no-color"])
    out = capsys.readouterr().out
    assert exit_code == 1
    assert "PL002" in out
    assert "PL003" in out
    assert "PL004" in out
    assert "PL005" in out
    assert "PL006" in out


def test_cli_check_json_format(capsys: pytest.CaptureFixture[str]) -> None:
    example = Path(__file__).parent.parent / "examples" / "buggy_esp32.ino"
    exit_code = main(["check", str(example), "--board", "esp32", "--format", "json"])
    payload = json.loads(capsys.readouterr().out)
    assert exit_code == 1
    assert payload["ok"] is False
    assert payload["error_count"] >= 3
    assert len(payload["diagnostics"]) >= 5


def test_cli_check_github_format(capsys: pytest.CaptureFixture[str]) -> None:
    example = Path(__file__).parent.parent / "examples" / "buggy_esp32.ino"
    exit_code = main(["check", str(example), "--board", "esp32", "--format", "github"])
    out = capsys.readouterr().out
    assert exit_code == 1
    assert "::error file=" in out
    assert "title=PL003::" in out


def test_cli_strict_mode_fails_on_warnings(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    sketch = tmp_path / "strap.ino"
    sketch.write_text("void setup() { pinMode(12, OUTPUT); }\n", encoding="utf-8")

    assert main(["check", str(sketch), "--board", "esp32", "--no-color"]) == 0
    capsys.readouterr()
    assert main(["check", str(sketch), "--board", "esp32", "--strict", "--no-color"]) == 1


def test_cli_boards_and_rules(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["boards"]) == 0
    assert "esp32" in capsys.readouterr().out

    assert main(["boards", "esp32"]) == 0
    details = capsys.readouterr().out
    assert "Input-only pins:" in details
    assert "ADC2 (no WiFi):" in details

    assert main(["rules"]) == 0
    rules_out = capsys.readouterr().out
    assert "PL001" in rules_out
    assert "PL009" in rules_out


def test_cli_auto_detects_platformio_board(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    (tmp_path / "platformio.ini").write_text("[env:uno]\nboard = uno\n", encoding="utf-8")
    src = tmp_path / "src"
    src.mkdir()
    (src / "main.cpp").write_text("void setup() { analogWrite(2, 128); }\n", encoding="utf-8")

    exit_code = main(["check", str(tmp_path), "--no-color"])
    out = capsys.readouterr().out
    assert exit_code == 1
    assert "PL007" in out
