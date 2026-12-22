"""High-level linting engine for source strings, files, and directories."""

from __future__ import annotations

from pathlib import Path

from pinlint.boards import detect_board_from_platformio, resolve_board
from pinlint.parser import detect_esphome_board, is_esphome_yaml, parse_cpp, parse_esphome_yaml
from pinlint.rules import Diagnostic, check_file

CPP_EXTENSIONS = frozenset({".ino", ".cpp", ".cc", ".cxx", ".c", ".h", ".hpp"})
YAML_EXTENSIONS = frozenset({".yaml", ".yml"})
IGNORED_DIRS = frozenset(
    {
        ".git",
        ".pio",
        ".venv",
        "venv",
        "node_modules",
        "__pycache__",
        "build",
        "dist",
    }
)


def lint_source(
    source: str,
    board: str,
    filename: str = "sketch.ino",
    ignore: set[str] | None = None,
) -> list[Diagnostic]:
    """Lint raw source code (Arduino C/C++ or ESPHome YAML) for a target board."""
    spec = resolve_board(board)
    if spec is None:
        raise ValueError(f"Unknown board '{board}'. Run `pinlint boards` to list supported boards.")

    suffix = Path(filename).suffix.lower()
    if suffix in YAML_EXTENSIONS or (not suffix and is_esphome_yaml(source)):
        parsed = parse_esphome_yaml(source, spec, filename=filename)
    else:
        parsed = parse_cpp(source, spec, filename=filename)
    return check_file(parsed, spec, ignore=ignore)


def lint_file(
    path: Path,
    board: str | None = None,
    ignore: set[str] | None = None,
) -> list[Diagnostic]:
    """Lint a single file, auto-detecting board from ESPHome YAML or platformio.ini if omitted."""
    source = path.read_text(encoding="utf-8", errors="ignore")
    suffix = path.suffix.lower()

    if suffix in YAML_EXTENSIONS and not is_esphome_yaml(source):
        return []

    target_board = board
    if target_board is None and suffix in YAML_EXTENSIONS:
        target_board = detect_esphome_board(source)
    if target_board is None:
        target_board = detect_board_from_platformio(path)
    if target_board is None:
        raise ValueError(
            f"Could not auto-detect board for '{path}'. Pass --board <id> (e.g., --board esp32)."
        )

    return lint_source(source, board=target_board, filename=str(path), ignore=ignore)


def _iter_source_files(root: Path) -> list[Path]:
    if root.is_file():
        return [root]

    files: list[Path] = []
    for path in sorted(root.rglob("*")):
        if not path.is_file():
            continue
        if any(part in IGNORED_DIRS for part in path.parts):
            continue
        if path.suffix.lower() in (CPP_EXTENSIONS | YAML_EXTENSIONS):
            files.append(path)
    return files


def lint_path(
    path: Path,
    board: str | None = None,
    ignore: set[str] | None = None,
) -> list[Diagnostic]:
    """Lint a file or recursively lint a project directory."""
    if not path.exists():
        raise FileNotFoundError(f"Path not found: {path}")

    files = _iter_source_files(path)
    if not files:
        return []

    default_board = board or detect_board_from_platformio(path)
    diagnostics: list[Diagnostic] = []
    for file_path in files:
        suffix = file_path.suffix.lower()
        if suffix in YAML_EXTENSIONS:
            source = file_path.read_text(encoding="utf-8", errors="ignore")
            if not is_esphome_yaml(source):
                continue
            file_board = default_board or detect_esphome_board(source)
            if file_board is None:
                raise ValueError(
                    f"Could not auto-detect board for '{file_path}'. Pass --board <id>."
                )
            diagnostics.extend(
                lint_source(source, board=file_board, filename=str(file_path), ignore=ignore)
            )
            continue

        diagnostics.extend(lint_file(file_path, board=default_board, ignore=ignore))

    diagnostics.sort(key=lambda d: (d.filename, d.line, d.column, d.rule))
    return diagnostics
