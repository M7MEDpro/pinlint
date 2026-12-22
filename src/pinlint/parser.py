"""Lightweight zero-dependency parsers for Arduino C/C++ and ESPHome YAML."""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from pinlint.boards import BoardSpec

_IGNORE_RE = re.compile(r"pinlint:\s*ignore(?:\s+([A-Za-z0-9_,\s]+))?", re.IGNORECASE)
_CODE_RULE_RE = re.compile(r"PL\d{3}", re.IGNORECASE)

_DEFINE_RE = re.compile(
    r"^\s*#\s*define\s+([A-Za-z_][A-Za-z0-9_]*)\s+(?:GPIO_NUM_)?([A-Za-z0-9_]+)\s*$"
)
_CONST_RE = re.compile(
    r"\b(?:static\s+)?(?:const(?:expr)?)\s+"
    r"(?:unsigned\s+)?(?:int|uint8_t|int8_t|uint16_t|int16_t|uint32_t|int32_t|byte|auto|gpio_num_t)"
    r"\s+([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(?:GPIO_NUM_)?([A-Za-z0-9_]+)\s*;"
)

_WIFI_RE = re.compile(
    r"(?:#include\s*[<\"](?:WiFi|ESP8266WiFi|esp_wifi)\.h[>\"]"
    r"|\bWiFi\.(?:begin|softAP|mode|config|connect)\s*\("
    r"|\besp_wifi_(?:init|start)\s*\()"
)

_PINMODE_RE = re.compile(r"\bpinMode\s*\(\s*([^,()]+?)\s*,\s*([^,()]+?)\s*\)")
_DIGITAL_WRITE_RE = re.compile(r"\bdigitalWrite\s*\(\s*([^,()]+?)\s*,")
_DIGITAL_READ_RE = re.compile(r"\bdigitalRead\s*\(\s*([^,()]+?)\s*\)")
_ANALOG_READ_RE = re.compile(r"\banalogRead\s*\(\s*([^,()]+?)\s*\)")
_ANALOG_WRITE_RE = re.compile(r"\banalogWrite\s*\(\s*([^,()]+?)\s*,")
_LEDC_ATTACH_RE = re.compile(r"\bledcAttach(?:Pin)?\s*\(\s*([^,()]+?)\s*,")
_SERVO_ATTACH_RE = re.compile(r"\b[A-Za-z_][A-Za-z0-9_]*\.attach\s*\(\s*([^,()]+?)\s*[,)]")
_WIRE_BEGIN_RE = re.compile(r"\bWire\d?\.begin\s*\(\s*([^,()]+?)\s*,\s*([^,()]+?)\s*[,)]")
_SPI_BEGIN_RE = re.compile(
    r"\bSPI\d?\.begin\s*\(\s*([^,()]+?)\s*,\s*([^,()]+?)\s*,\s*([^,()]+?)(?:\s*,\s*([^,()]+?))?\s*\)"
)
_SERIAL_BEGIN_RE = re.compile(
    r"\bSerial[12]\.begin\s*\(\s*[^,()]+?\s*,\s*[^,()]+?\s*,\s*([^,()]+?)\s*,\s*([^,()]+?)\s*[,)]"
)
_INTERRUPT_RE = re.compile(
    r"\battachInterrupt\s*\(\s*(?:digitalPinToInterrupt\s*\(\s*([^,()]+?)\s*\)|([^,()]+?))\s*,"
)

_GPIO_NUM_RE = re.compile(r"^(?:GPIO_NUM_|GPIO|GP)(\d+)$", re.IGNORECASE)


@dataclass(frozen=True)
class PinUsage:
    """A single pin reference extracted from source code."""

    pin: int
    raw_pin: str
    role: str
    call: str
    line: int
    column: int
    line_text: str


@dataclass
class ParsedFile:
    """Parsed pin usages and metadata for a single source file."""

    filename: str
    usages: list[PinUsage] = field(default_factory=list)
    uses_wifi: bool = False
    suppressions: dict[int, set[str]] = field(default_factory=dict)
    detected_board: str | None = None


def _extract_suppressions(raw_lines: list[str]) -> dict[int, set[str]]:
    suppressions: dict[int, set[str]] = {}
    for idx, line in enumerate(raw_lines, start=1):
        match = _IGNORE_RE.search(line)
        if not match:
            continue
        arg = match.group(1)
        if arg and arg.strip():
            rules = {code.upper() for code in _CODE_RULE_RE.findall(arg)}
            if rules:
                suppressions[idx] = rules
                continue
        suppressions[idx] = {"*"}
    return suppressions


def _strip_cpp_comments_and_strings(source: str) -> str:
    """Blank out C/C++ comments and string literals while preserving line numbers and columns."""
    out: list[str] = []
    i = 0
    n = len(source)
    in_string: str | None = None
    in_line_comment = False
    in_block_comment = False

    while i < n:
        ch = source[i]
        nxt = source[i + 1] if i + 1 < n else ""

        if in_line_comment:
            if ch == "\n":
                in_line_comment = False
                out.append("\n")
            else:
                out.append(" ")
            i += 1
            continue

        if in_block_comment:
            if ch == "*" and nxt == "/":
                in_block_comment = False
                out.append("  ")
                i += 2
            elif ch == "\n":
                out.append("\n")
                i += 1
            else:
                out.append(" ")
                i += 1
            continue

        if in_string is not None:
            if ch == "\\" and nxt:
                out.append("  ")
                i += 2
                continue
            if ch == in_string:
                in_string = None
            out.append("\n" if ch == "\n" else " ")
            i += 1
            continue

        if ch in ('"', "'"):
            in_string = ch
            out.append(" ")
            i += 1
            continue

        if ch == "/" and nxt == "/":
            in_line_comment = True
            out.append("  ")
            i += 2
            continue

        if ch == "/" and nxt == "*":
            in_block_comment = True
            out.append("  ")
            i += 2
            continue

        out.append(ch)
        i += 1

    return "".join(out)


def _resolve_pin_expr(expr: str, symbols: dict[str, int], board: BoardSpec) -> int | None:
    token = expr.strip()
    if not token or token == "-1":
        return None
    if token.isdigit():
        return int(token)
    gpio_match = _GPIO_NUM_RE.match(token)
    if gpio_match:
        return int(gpio_match.group(1))
    if token in symbols:
        return symbols[token]
    if token in board.pin_aliases:
        return board.pin_aliases[token]
    return None


def _collect_symbols(lines: list[str], board: BoardSpec) -> dict[str, int]:
    raw_defs: list[tuple[str, str]] = []
    for line in lines:
        m = _DEFINE_RE.match(line)
        if m:
            raw_defs.append((m.group(1), m.group(2)))
            continue
        for cm in _CONST_RE.finditer(line):
            raw_defs.append((cm.group(1), cm.group(2)))

    symbols: dict[str, int] = {}
    # Two passes resolve chained aliases like `#define BTN A0`.
    for _ in range(2):
        for name, val in raw_defs:
            resolved = _resolve_pin_expr(val, symbols, board)
            if resolved is not None:
                symbols[name] = resolved
    return symbols


def parse_cpp(source: str, board: BoardSpec, filename: str = "sketch.ino") -> ParsedFile:
    """Parse an Arduino / C / C++ source file for GPIO usages."""
    raw_lines = source.splitlines()
    suppressions = _extract_suppressions(raw_lines)
    cleaned = _strip_cpp_comments_and_strings(source)
    clean_lines = cleaned.splitlines()

    symbols = _collect_symbols(clean_lines, board)
    uses_wifi = bool(_WIFI_RE.search(cleaned))
    usages: list[PinUsage] = []

    def add_usage(raw_pin: str, role: str, call: str, line_no: int, col: int) -> None:
        pin = _resolve_pin_expr(raw_pin, symbols, board)
        if pin is None:
            return
        line_text = raw_lines[line_no - 1] if 1 <= line_no <= len(raw_lines) else ""
        usages.append(
            PinUsage(
                pin=pin,
                raw_pin=raw_pin.strip(),
                role=role,
                call=call,
                line=line_no,
                column=col,
                line_text=line_text,
            )
        )

    for line_no, line in enumerate(clean_lines, start=1):
        for m in _PINMODE_RE.finditer(line):
            mode = m.group(2).strip().upper()
            role = "output" if mode == "OUTPUT" else "input"
            add_usage(m.group(1), role, f"pinMode(..., {mode})", line_no, m.start(1) + 1)

        for m in _DIGITAL_WRITE_RE.finditer(line):
            add_usage(m.group(1), "output", "digitalWrite", line_no, m.start(1) + 1)

        for m in _DIGITAL_READ_RE.finditer(line):
            add_usage(m.group(1), "input", "digitalRead", line_no, m.start(1) + 1)

        for m in _ANALOG_READ_RE.finditer(line):
            add_usage(m.group(1), "adc", "analogRead", line_no, m.start(1) + 1)

        for m in _ANALOG_WRITE_RE.finditer(line):
            add_usage(m.group(1), "pwm", "analogWrite", line_no, m.start(1) + 1)

        for m in _LEDC_ATTACH_RE.finditer(line):
            add_usage(m.group(1), "pwm", "ledcAttach", line_no, m.start(1) + 1)

        for m in _SERVO_ATTACH_RE.finditer(line):
            add_usage(m.group(1), "servo", "Servo.attach", line_no, m.start(1) + 1)

        for m in _WIRE_BEGIN_RE.finditer(line):
            add_usage(m.group(1), "i2c", "Wire.begin (SDA)", line_no, m.start(1) + 1)
            add_usage(m.group(2), "i2c", "Wire.begin (SCL)", line_no, m.start(2) + 1)

        for m in _SPI_BEGIN_RE.finditer(line):
            add_usage(m.group(1), "spi", "SPI.begin (SCK)", line_no, m.start(1) + 1)
            add_usage(m.group(2), "spi", "SPI.begin (MISO)", line_no, m.start(2) + 1)
            add_usage(m.group(3), "spi", "SPI.begin (MOSI)", line_no, m.start(3) + 1)
            if m.group(4):
                add_usage(m.group(4), "spi", "SPI.begin (SS)", line_no, m.start(4) + 1)

        for m in _SERIAL_BEGIN_RE.finditer(line):
            add_usage(m.group(1), "uart", "Serial.begin (RX)", line_no, m.start(1) + 1)
            add_usage(m.group(2), "uart", "Serial.begin (TX)", line_no, m.start(2) + 1)

        for m in _INTERRUPT_RE.finditer(line):
            raw_pin = m.group(1) or m.group(2)
            col = (m.start(1) if m.group(1) else m.start(2)) + 1
            add_usage(raw_pin, "interrupt", "attachInterrupt", line_no, col)

    return ParsedFile(
        filename=filename,
        usages=usages,
        uses_wifi=uses_wifi,
        suppressions=suppressions,
    )


_ESPHOME_TOP_RE = re.compile(r"^(?:esphome|esp32|esp8266|rp2040):", re.MULTILINE)
_YAML_PIN_RE = re.compile(
    r"^(\s*)(?:pin|number|sda|scl|rx_pin|tx_pin)\s*:\s*['\"]?([A-Za-z0-9_]+)['\"]?"
)
_YAML_PLATFORM_RE = re.compile(r"^\s*(?:-\s*)?platform\s*:\s*([A-Za-z0-9_]+)")
_YAML_MODE_RE = re.compile(r"^\s*mode\s*:\s*['\"]?([A-Za-z0-9_]+)['\"]?")
_YAML_VARIANT_RE = re.compile(
    r"^\s*variant\s*:\s*['\"]?([A-Za-z0-9_\-]+)['\"]?", re.IGNORECASE | re.MULTILINE
)


def is_esphome_yaml(source: str) -> bool:
    """Return True when a YAML file looks like an ESPHome configuration."""
    return bool(_ESPHOME_TOP_RE.search(source))


def detect_esphome_board(source: str) -> str | None:
    """Detect the board family from an ESPHome YAML file."""
    variant = _YAML_VARIANT_RE.search(source)
    if variant:
        v = variant.group(1).lower()
        if "s3" in v:
            return "esp32-s3"
        if "s2" in v:
            return "esp32-s2"
        if "c6" in v:
            return "esp32-c6"
        if "c3" in v:
            return "esp32-c3"
    if re.search(r"^esp32:", source, re.MULTILINE):
        return "esp32"
    if re.search(r"^esp8266:", source, re.MULTILINE):
        return "esp8266"
    if re.search(r"^rp2350:", source, re.MULTILINE):
        return "rp2350"
    if re.search(r"^rp2040:", source, re.MULTILINE):
        return "rp2040"
    return None


def parse_esphome_yaml(source: str, board: BoardSpec, filename: str = "device.yaml") -> ParsedFile:
    """Lightweight indentation-aware parser for ESPHome YAML pin configurations."""
    raw_lines = source.splitlines()
    suppressions = _extract_suppressions(raw_lines)
    uses_wifi = bool(re.search(r"^wifi:", source, re.MULTILINE))
    usages: list[PinUsage] = []

    current_section = ""
    current_platform = ""

    for line_no, raw_line in enumerate(raw_lines, start=1):
        # Strip inline YAML comments before parsing.
        line = raw_line.split("#", 1)[0].rstrip()
        if not line.strip():
            continue

        stripped = line.lstrip()
        indent = len(line) - len(stripped)

        if indent == 0 and stripped.endswith(":"):
            current_section = stripped[:-1].strip().lower()
            current_platform = ""
            continue

        plat_match = _YAML_PLATFORM_RE.match(line)
        if plat_match:
            current_platform = plat_match.group(1).lower()
            continue

        mode_match = _YAML_MODE_RE.match(line)
        if mode_match and usages and line_no - usages[-1].line <= 3:
            mode = mode_match.group(1).upper()
            if "OUTPUT" in mode and usages[-1].role in {"generic", "input"}:
                prev = usages[-1]
                usages[-1] = PinUsage(
                    pin=prev.pin,
                    raw_pin=prev.raw_pin,
                    role="output",
                    call=f"{prev.call} (mode: {mode})",
                    line=prev.line,
                    column=prev.column,
                    line_text=prev.line_text,
                )
            continue

        pin_match = _YAML_PIN_RE.match(line)
        if not pin_match:
            continue

        key = stripped.split(":", 1)[0].strip().lower()
        raw_pin = pin_match.group(2)
        pin = _resolve_pin_expr(raw_pin, {}, board)
        if pin is None:
            continue

        if key in {"sda", "scl"} or current_section == "i2c":
            role = "i2c"
            call = f"i2c.{key}"
        elif key in {"rx_pin", "tx_pin"} or current_section == "uart":
            role = "uart"
            call = f"uart.{key}"
        elif current_platform == "adc":
            role = "adc"
            call = "sensor.adc"
        elif current_platform in {"ledc", "esp8266_pwm", "rp2040_pwm"}:
            role = "pwm"
            call = f"output.{current_platform}"
        elif current_section == "switch" or (
            current_platform == "gpio" and current_section == "output"
        ):
            role = "output"
            call = f"{current_section}.{current_platform or 'gpio'}"
        elif current_section == "binary_sensor":
            role = "input"
            call = "binary_sensor.gpio"
        else:
            role = "generic"
            call = f"{current_section or 'yaml'}.{key}"

        col = line.index(raw_pin) + 1
        usages.append(
            PinUsage(
                pin=pin,
                raw_pin=raw_pin,
                role=role,
                call=call,
                line=line_no,
                column=col,
                line_text=raw_line,
            )
        )

    return ParsedFile(
        filename=filename,
        usages=usages,
        uses_wifi=uses_wifi,
        suppressions=suppressions,
        detected_board=detect_esphome_board(source),
    )
