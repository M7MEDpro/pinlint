"""Hardware pinout & electrical safety rules (PL001-PL009)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from pinlint.boards import BoardSpec
from pinlint.parser import ParsedFile, PinUsage

Severity = Literal["error", "warning"]


@dataclass(frozen=True)
class Diagnostic:
    """A single hardware lint finding."""

    rule: str
    severity: Severity
    message: str
    hint: str
    filename: str
    line: int
    column: int
    line_text: str
    pin: int | None = None

    def to_dict(self) -> dict[str, object]:
        """Serialize diagnostic for JSON / MCP responses."""
        return {
            "rule": self.rule,
            "severity": self.severity,
            "message": self.message,
            "hint": self.hint,
            "filename": self.filename,
            "line": self.line,
            "column": self.column,
            "line_text": self.line_text,
            "pin": self.pin,
        }


RULE_CATALOG: dict[str, tuple[Severity, str]] = {
    "PL001": ("error", "Pin does not exist on the target board."),
    "PL002": ("error", "Pin is reserved for internal SPI Flash (causes crash/bootloop)."),
    "PL003": ("error", "Input-only pin used as an output, PWM, or Servo."),
    "PL004": ("error", "ADC2 pin read with analogRead() while WiFi is enabled (ESP32)."),
    "PL005": ("warning", "Strapping / boot-mode pin used (risk of boot or upload failure)."),
    "PL006": ("warning", "Same GPIO assigned to conflicting peripherals or roles."),
    "PL007": ("error", "PWM / analogWrite() used on a pin without PWM support."),
    "PL008": ("error", "analogRead() / ADC used on a pin without ADC support."),
    "PL009": ("warning", "UART0 TX/RX pin used (may interfere with USB Serial or flashing)."),
}

# Roles that are compatible with each other on the same pin (no PL006 warning).
_COMPATIBLE_ROLE_PAIRS: frozenset[frozenset[str]] = frozenset(
    {
        frozenset({"output", "pwm"}),
        frozenset({"output", "servo"}),
        frozenset({"input", "adc"}),
        frozenset({"input", "interrupt"}),
        frozenset({"output", "generic"}),
        frozenset({"input", "generic"}),
    }
)

_OUTPUT_ROLES = frozenset({"output", "pwm", "servo"})


def _is_suppressed(rule: str, line: int, parsed: ParsedFile, ignore: set[str]) -> bool:
    if rule in ignore:
        return True
    line_suppressions = parsed.suppressions.get(line)
    if not line_suppressions:
        return False
    return "*" in line_suppressions or rule in line_suppressions


def _roles_conflict(role_a: str, role_b: str) -> bool:
    if role_a == role_b:
        return False
    if "generic" in (role_a, role_b):
        return False
    return frozenset({role_a, role_b}) not in _COMPATIBLE_ROLE_PAIRS


def _suggest_adc1(board: BoardSpec) -> str:
    adc1 = sorted(board.adc_pins - board.adc2_pins)
    if not adc1:
        return "Move the analog read off WiFi-shared ADC2."
    sample = ", ".join(str(p) for p in adc1[:6])
    return f"Use an ADC1 pin instead (e.g., GPIO {sample})."


def _suggest_pwm(board: BoardSpec) -> str:
    pwm = sorted(board.pwm_pins)
    sample = ", ".join(str(p) for p in pwm[:6])
    return f"Use a PWM-capable pin instead (e.g., {sample})."


def _suggest_adc(board: BoardSpec) -> str:
    adc = sorted(board.adc_pins)
    sample = ", ".join(str(p) for p in adc[:6])
    return f"Use an ADC-capable pin instead (e.g., {sample})."


def check_file(
    parsed: ParsedFile,
    board: BoardSpec,
    ignore: set[str] | None = None,
) -> list[Diagnostic]:
    """Run all hardware pinout rules against a parsed file."""
    ignored = {code.upper() for code in (ignore or set())}
    diagnostics: list[Diagnostic] = []

    def emit(rule: str, usage: PinUsage, message: str, hint: str) -> None:
        if _is_suppressed(rule, usage.line, parsed, ignored):
            return
        severity, _ = RULE_CATALOG[rule]
        diagnostics.append(
            Diagnostic(
                rule=rule,
                severity=severity,
                message=message,
                hint=hint,
                filename=parsed.filename,
                line=usage.line,
                column=usage.column,
                line_text=usage.line_text,
                pin=usage.pin,
            )
        )

    seen_roles: dict[int, list[PinUsage]] = {}

    for usage in parsed.usages:
        pin = usage.pin

        if pin not in board.valid_pins:
            emit(
                "PL001",
                usage,
                f"Pin {pin} ({usage.raw_pin}) does not exist on {board.name}.",
                (
                    f"Choose a valid GPIO for {board.id}. "
                    f"Run `pinlint boards {board.id}` to see available pins."
                ),
            )
            continue

        if pin in board.flash_pins:
            emit(
                "PL002",
                usage,
                f"GPIO {pin} is reserved for internal SPI Flash on {board.name}.",
                "Using flash pins causes an immediate crash or bootloop. Choose a free GPIO.",
            )
            continue

        if pin in board.input_only_pins and usage.role in _OUTPUT_ROLES:
            emit(
                "PL003",
                usage,
                f"GPIO {pin} is input-only on {board.name} and cannot be used in `{usage.call}`.",
                (
                    "Move this output to a bidirectional GPIO "
                    "(GPIO 34-39 on ESP32 / A6-A7 on Nano are input-only)."
                ),
            )

        if usage.role == "adc" and parsed.uses_wifi and pin in board.adc2_pins:
            emit(
                "PL004",
                usage,
                (
                    f"GPIO {pin} uses ADC2, which cannot be read with "
                    f"`{usage.call}` while WiFi is enabled."
                ),
                _suggest_adc1(board),
            )

        if pin in board.strapping_pins:
            emit(
                "PL005",
                usage,
                f"GPIO {pin} is a strapping/boot-mode pin on {board.name}.",
                (
                    "External pull-ups/pull-downs may prevent flashing or booting. "
                    "Add `// pinlint: ignore PL005` if verified safe."
                ),
            )

        if usage.role == "pwm" and board.pwm_pins and pin not in board.pwm_pins:
            emit(
                "PL007",
                usage,
                f"Pin {pin} does not support hardware PWM on {board.name}.",
                _suggest_pwm(board),
            )

        if usage.role == "adc" and board.adc_pins and pin not in board.adc_pins:
            emit(
                "PL008",
                usage,
                f"Pin {pin} does not support analogRead()/ADC on {board.name}.",
                _suggest_adc(board),
            )

        if pin in board.uart0_pins and usage.role != "uart":
            emit(
                "PL009",
                usage,
                f"Pin {pin} is used by UART0 (USB Serial) on {board.name}.",
                "Using TX/RX pins may break Serial debugging or firmware uploads.",
            )

        prior_usages = seen_roles.get(pin, [])
        for prev in prior_usages:
            if _roles_conflict(prev.role, usage.role):
                emit(
                    "PL006",
                    usage,
                    (
                        f"Pin {pin} conflicts: used as `{usage.call}` ({usage.role}) "
                        f"and previously as `{prev.call}` ({prev.role}, line {prev.line})."
                    ),
                    "Assign each peripheral or distinct role to its own dedicated GPIO.",
                )
                break
        seen_roles.setdefault(pin, []).append(usage)

    diagnostics.sort(key=lambda d: (d.filename, d.line, d.column, d.rule))
    return diagnostics
