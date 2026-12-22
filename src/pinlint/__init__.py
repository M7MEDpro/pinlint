"""pinlint — Static hardware pinout and GPIO safety linter."""

from pinlint.boards import BOARDS, BoardSpec, resolve_board
from pinlint.engine import lint_file, lint_path, lint_source
from pinlint.rules import RULE_CATALOG, Diagnostic

__version__ = "0.1.0"

__all__ = [
    "BOARDS",
    "BoardSpec",
    "Diagnostic",
    "RULE_CATALOG",
    "__version__",
    "lint_file",
    "lint_path",
    "lint_source",
    "resolve_board",
]
