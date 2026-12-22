"""Allow running pinlint via `python -m pinlint`."""

from pinlint.cli import main

if __name__ == "__main__":
    raise SystemExit(main())
