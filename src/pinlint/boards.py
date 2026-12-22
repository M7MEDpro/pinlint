"""Microcontroller board pinout specifications and PlatformIO board detection."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path


@dataclass(frozen=True)
class BoardSpec:
    """Hardware GPIO constraints for a target microcontroller board."""

    id: str
    name: str
    aliases: tuple[str, ...]
    valid_pins: frozenset[int]
    input_only_pins: frozenset[int] = frozenset()
    flash_pins: frozenset[int] = frozenset()
    strapping_pins: frozenset[int] = frozenset()
    adc_pins: frozenset[int] = frozenset()
    adc2_pins: frozenset[int] = frozenset()
    pwm_pins: frozenset[int] = frozenset()
    uart0_pins: frozenset[int] = frozenset()
    pin_aliases: dict[str, int] = field(default_factory=dict)
    notes: str = ""

    def to_dict(self) -> dict[str, object]:
        """Serialize board constraints for JSON / MCP responses."""
        return {
            "id": self.id,
            "name": self.name,
            "aliases": list(self.aliases),
            "valid_pins": sorted(self.valid_pins),
            "input_only_pins": sorted(self.input_only_pins),
            "flash_pins": sorted(self.flash_pins),
            "strapping_pins": sorted(self.strapping_pins),
            "adc_pins": sorted(self.adc_pins),
            "adc2_pins": sorted(self.adc2_pins),
            "pwm_pins": sorted(self.pwm_pins),
            "uart0_pins": sorted(self.uart0_pins),
            "pin_aliases": dict(sorted(self.pin_aliases.items())),
            "notes": self.notes,
        }


def _esp32_valid_pins() -> frozenset[int]:
    # Classic ESP32 WROOM-32 exposes GPIO 0-39 minus 20, 24, 28, 29, 30, 31.
    return frozenset(p for p in range(40) if p not in {20, 24, 28, 29, 30, 31})


_ESP32_FLASH = frozenset(range(6, 12))
_ESP32_INPUT_ONLY = frozenset({34, 35, 36, 39})
_ESP32_VALID = _esp32_valid_pins()
_ESP32_PWM = _ESP32_VALID - _ESP32_FLASH - _ESP32_INPUT_ONLY

_ESP32_S3_VALID = frozenset(range(0, 22)) | frozenset(range(26, 33)) | frozenset(range(35, 49))
_ESP32_S3_FLASH = frozenset(range(26, 33))
_ESP32_S3_PWM = _ESP32_S3_VALID - _ESP32_S3_FLASH

_ESP32_C3_VALID = frozenset(range(0, 22))
_ESP32_C3_FLASH = frozenset(range(12, 18))
_ESP32_C3_PWM = _ESP32_C3_VALID - _ESP32_C3_FLASH

_ESP8266_VALID = frozenset(range(0, 18))  # 17 is A0 (ADC)
_ESP8266_FLASH = frozenset(range(6, 12))
_ESP8266_INPUT_ONLY = frozenset({17})
_ESP8266_PWM = _ESP8266_VALID - _ESP8266_FLASH - _ESP8266_INPUT_ONLY

_UNO_VALID = frozenset(range(0, 20))  # D0-D13 (0-13), A0-A5 (14-19)
_NANO_VALID = frozenset(range(0, 22))  # D0-D13 (0-13), A0-A7 (14-21)
_RP2040_VALID = frozenset(range(0, 29))


BOARDS: dict[str, BoardSpec] = {
    "esp32": BoardSpec(
        id="esp32",
        name="ESP32 DevKit (WROOM-32)",
        aliases=(
            "esp32dev",
            "esp32-wroom",
            "esp32-wroom-32",
            "nodemcu-32s",
            "lolin32",
            "esp32doit-devkit-v1",
            "featheresp32",
        ),
        valid_pins=_ESP32_VALID,
        input_only_pins=_ESP32_INPUT_ONLY,
        flash_pins=_ESP32_FLASH,
        strapping_pins=frozenset({0, 2, 5, 12, 15}),
        adc_pins=frozenset({0, 2, 4, 12, 13, 14, 15, 25, 26, 27, 32, 33, 34, 35, 36, 39}),
        adc2_pins=frozenset({0, 2, 4, 12, 13, 14, 15, 25, 26, 27}),
        pwm_pins=_ESP32_PWM,
        uart0_pins=frozenset({1, 3}),
        pin_aliases={
            "LED_BUILTIN": 2,
            "SDA": 21,
            "SCL": 22,
            "TX": 1,
            "RX": 3,
            "A0": 36,
            "A3": 39,
            "A4": 32,
            "A5": 33,
            "A6": 34,
            "A7": 35,
            "SS": 5,
            "MOSI": 23,
            "MISO": 19,
            "SCK": 18,
            "T0": 4,
            "T2": 2,
            "T3": 15,
            "T4": 13,
            "T5": 12,
            "T6": 14,
            "T7": 27,
            "T8": 33,
            "T9": 32,
        },
        notes=(
            "GPIO 34-39 are input-only with no internal pull-up/pull-down. "
            "ADC2 cannot be used with WiFi."
        ),
    ),
    "esp32-s3": BoardSpec(
        id="esp32-s3",
        name="ESP32-S3 DevKitC",
        aliases=("esp32s3", "esp32-s3-devkitc-1", "esp32-s3-devkitm-1", "esp32s3box"),
        valid_pins=_ESP32_S3_VALID,
        input_only_pins=frozenset(),
        flash_pins=_ESP32_S3_FLASH,
        strapping_pins=frozenset({0, 3, 45, 46}),
        adc_pins=frozenset(range(1, 21)),
        adc2_pins=frozenset(range(11, 21)),
        pwm_pins=_ESP32_S3_PWM,
        uart0_pins=frozenset({43, 44}),
        pin_aliases={
            "SDA": 8,
            "SCL": 9,
            "TX": 43,
            "RX": 44,
            "SS": 10,
            "MOSI": 11,
            "MISO": 13,
            "SCK": 12,
        },
        notes=(
            "On Octal PSRAM variants (N8R8/N16R8), GPIO 35-37 are also reserved internally. "
            "ADC2 (11-20) conflicts with WiFi."
        ),
    ),
    "esp32-c3": BoardSpec(
        id="esp32-c3",
        name="ESP32-C3 DevKit / SuperMini",
        aliases=("esp32c3", "esp32-c3-devkitm-1", "esp32-c3-supermini", "lolin_c3_mini"),
        valid_pins=_ESP32_C3_VALID,
        input_only_pins=frozenset(),
        flash_pins=_ESP32_C3_FLASH,
        strapping_pins=frozenset({2, 8, 9}),
        adc_pins=frozenset({0, 1, 2, 3, 4, 5}),
        adc2_pins=frozenset({5}),
        pwm_pins=_ESP32_C3_PWM,
        uart0_pins=frozenset({20, 21}),
        pin_aliases={
            "SDA": 8,
            "SCL": 9,
            "TX": 21,
            "RX": 20,
            "A0": 0,
            "A1": 1,
            "A2": 2,
            "A3": 3,
            "A4": 4,
            "A5": 5,
        },
        notes=(
            "GPIO 12-17 are connected to internal SPI Flash. GPIO 5 (ADC2_CH0) conflicts with WiFi."
        ),
    ),
    "esp8266": BoardSpec(
        id="esp8266",
        name="ESP8266 (NodeMCU / Wemos D1 Mini)",
        aliases=("nodemcuv2", "nodemcu", "d1_mini", "wemos_d1_mini", "esp12e", "esp01"),
        valid_pins=_ESP8266_VALID,
        input_only_pins=_ESP8266_INPUT_ONLY,
        flash_pins=_ESP8266_FLASH,
        strapping_pins=frozenset({0, 2, 15}),
        adc_pins=frozenset({17}),
        adc2_pins=frozenset(),
        pwm_pins=_ESP8266_PWM,
        uart0_pins=frozenset({1, 3}),
        pin_aliases={
            "D0": 16,
            "D1": 5,
            "D2": 4,
            "D3": 0,
            "D4": 2,
            "D5": 14,
            "D6": 12,
            "D7": 13,
            "D8": 15,
            "A0": 17,
            "LED_BUILTIN": 2,
            "SDA": 4,
            "SCL": 5,
            "TX": 1,
            "RX": 3,
        },
        notes=(
            "Only A0 (GPIO 17) supports analogRead() and it is input-only. "
            "GPIO 16 has no hardware PWM or interrupts."
        ),
    ),
    "arduino-uno": BoardSpec(
        id="arduino-uno",
        name="Arduino Uno (ATmega328P)",
        aliases=("uno", "arduino_uno", "atmega328p", "uno_r3"),
        valid_pins=_UNO_VALID,
        input_only_pins=frozenset(),
        flash_pins=frozenset(),
        strapping_pins=frozenset(),
        adc_pins=frozenset(range(14, 20)),
        adc2_pins=frozenset(),
        pwm_pins=frozenset({3, 5, 6, 9, 10, 11}),
        uart0_pins=frozenset({0, 1}),
        pin_aliases={
            "A0": 14,
            "A1": 15,
            "A2": 16,
            "A3": 17,
            "A4": 18,
            "A5": 19,
            "SDA": 18,
            "SCL": 19,
            "LED_BUILTIN": 13,
            "SS": 10,
            "MOSI": 11,
            "MISO": 12,
            "SCK": 13,
        },
        notes=(
            "Only pins 3, 5, 6, 9, 10, and 11 support hardware PWM (analogWrite). "
            "Pins 0 and 1 are USB Serial."
        ),
    ),
    "arduino-nano": BoardSpec(
        id="arduino-nano",
        name="Arduino Nano (ATmega328P)",
        aliases=("nano", "nanoatmega328", "nanoatmega328new", "arduino_nano"),
        valid_pins=_NANO_VALID,
        input_only_pins=frozenset({20, 21}),  # A6 and A7 are analog input-only
        flash_pins=frozenset(),
        strapping_pins=frozenset(),
        adc_pins=frozenset(range(14, 22)),
        adc2_pins=frozenset(),
        pwm_pins=frozenset({3, 5, 6, 9, 10, 11}),
        uart0_pins=frozenset({0, 1}),
        pin_aliases={
            "A0": 14,
            "A1": 15,
            "A2": 16,
            "A3": 17,
            "A4": 18,
            "A5": 19,
            "A6": 20,
            "A7": 21,
            "SDA": 18,
            "SCL": 19,
            "LED_BUILTIN": 13,
            "SS": 10,
            "MOSI": 11,
            "MISO": 12,
            "SCK": 13,
        },
        notes=(
            "A6 and A7 (pins 20, 21) are analog input-only on ATmega328P TQFP. "
            "Hardware PWM: 3, 5, 6, 9, 10, 11."
        ),
    ),
    "rp2040": BoardSpec(
        id="rp2040",
        name="Raspberry Pi Pico (RP2040)",
        aliases=("pico", "rpipico", "raspberry-pi-pico", "pico_w", "rp2040-zero"),
        valid_pins=_RP2040_VALID,
        input_only_pins=frozenset(),
        flash_pins=frozenset(),
        strapping_pins=frozenset(),
        adc_pins=frozenset({26, 27, 28}),
        adc2_pins=frozenset(),
        pwm_pins=_RP2040_VALID,
        uart0_pins=frozenset({0, 1}),
        pin_aliases={
            "A0": 26,
            "A1": 27,
            "A2": 28,
            "LED_BUILTIN": 25,
            "SDA": 4,
            "SCL": 5,
            "TX": 0,
            "RX": 1,
        },
        notes="All GPIO 0-28 support PWM. Only GP26, GP27, and GP28 are exposed ADC inputs.",
    ),
}


def resolve_board(name: str) -> BoardSpec | None:
    """Resolve a canonical board ID or common alias (case-insensitive)."""
    key = name.strip().lower().replace("_", "-")
    if key in BOARDS:
        return BOARDS[key]
    raw_key = name.strip().lower()
    for spec in BOARDS.values():
        if raw_key in spec.aliases or key in spec.aliases:
            return spec
    return None


_PIO_BOARD_RE = re.compile(r"^\s*board\s*=\s*([A-Za-z0-9_.\-]+)", re.MULTILINE)


def detect_board_from_platformio(directory: Path) -> str | None:
    """Walk up from `directory` looking for `platformio.ini` and return a matching board ID."""
    current = directory.resolve()
    if current.is_file():
        current = current.parent
    for parent in (current, *current.parents):
        ini = parent / "platformio.ini"
        if ini.is_file():
            try:
                text = ini.read_text(encoding="utf-8", errors="ignore")
            except OSError:
                return None
            match = _PIO_BOARD_RE.search(text)
            if match:
                board_name = match.group(1)
                spec = resolve_board(board_name)
                if spec is not None:
                    return spec.id
            return None
    return None
