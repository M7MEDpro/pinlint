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
    "rp2350": BoardSpec(
        id="rp2350",
        name="Raspberry Pi Pico 2 (RP2350)",
        aliases=("pico2", "rpipico2", "raspberry-pi-pico-2", "pico2_w"),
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
    "esp32-s2": BoardSpec(
        id="esp32-s2",
        name="ESP32-S2 DevKit / Mini",
        aliases=("esp32s2", "esp32-s2-saola-1", "lolin_s2_mini", "esp32s2mini"),
        valid_pins=frozenset(range(0, 22)) | frozenset(range(26, 47)),
        input_only_pins=frozenset({46}),
        flash_pins=frozenset(range(26, 33)),
        strapping_pins=frozenset({0, 45, 46}),
        adc_pins=frozenset(range(1, 21)),
        adc2_pins=frozenset(range(11, 21)),
        pwm_pins=(frozenset(range(0, 22)) | frozenset(range(33, 46))),
        uart0_pins=frozenset({43, 44}),
        pin_aliases={
            "SDA": 8,
            "SCL": 9,
            "TX": 43,
            "RX": 44,
            "LED_BUILTIN": 15,
        },
        notes=(
            "GPIO 46 is input-only with no internal pull-up/pull-down. "
            "GPIO 26-32 are SPI Flash. ADC2 (11-20) conflicts with WiFi."
        ),
    ),
    "esp32-c6": BoardSpec(
        id="esp32-c6",
        name="ESP32-C6 DevKit",
        aliases=("esp32c6", "esp32-c6-devkitc-1", "esp32-c6-devkitm-1"),
        valid_pins=frozenset(range(0, 24)),
        input_only_pins=frozenset(),
        flash_pins=frozenset(),
        strapping_pins=frozenset({4, 5, 8, 9, 15}),
        adc_pins=frozenset(range(0, 7)),
        adc2_pins=frozenset(),
        pwm_pins=frozenset(range(0, 24)),
        uart0_pins=frozenset({16, 17}),
        pin_aliases={
            "SDA": 6,
            "SCL": 7,
            "TX": 16,
            "RX": 17,
            "LED_BUILTIN": 8,
        },
        notes=(
            "ESP32-C6 has a single ADC1 (GPIO 0-6) and no ADC2 conflict with WiFi. "
            "GPIO 4, 5, 8, 9, and 15 are strapping pins."
        ),
    ),
    "arduino-mega": BoardSpec(
        id="arduino-mega",
        name="Arduino Mega 2560",
        aliases=("mega", "mega2560", "megaatmega2560", "arduino_mega"),
        valid_pins=frozenset(range(0, 70)),
        input_only_pins=frozenset(),
        flash_pins=frozenset(),
        strapping_pins=frozenset(),
        adc_pins=frozenset(range(54, 70)),
        adc2_pins=frozenset(),
        pwm_pins=frozenset(range(2, 14)) | frozenset({44, 45, 46}),
        uart0_pins=frozenset({0, 1}),
        pin_aliases={
            **{f"A{i}": 54 + i for i in range(16)},
            "SDA": 20,
            "SCL": 21,
            "LED_BUILTIN": 13,
            "SS": 53,
            "MOSI": 51,
            "MISO": 50,
            "SCK": 52,
        },
        notes=(
            "Hardware PWM is available on pins 2-13 and 44-46. "
            "Analog inputs A0-A15 map to pins 54-69. Pins 0 and 1 are USB Serial."
        ),
    ),
    "arduino-leonardo": BoardSpec(
        id="arduino-leonardo",
        name="Arduino Leonardo / Pro Micro (ATmega32U4)",
        aliases=("leonardo", "promicro", "sparkfun_promicro16", "atmega32u4"),
        valid_pins=frozenset(range(0, 14)) | frozenset(range(18, 24)),
        input_only_pins=frozenset(),
        flash_pins=frozenset(),
        strapping_pins=frozenset(),
        adc_pins=frozenset({4, 6, 8, 9, 10, 12, 18, 19, 20, 21, 22, 23}),
        adc2_pins=frozenset(),
        pwm_pins=frozenset({3, 5, 6, 9, 10, 11, 13}),
        uart0_pins=frozenset({0, 1}),
        pin_aliases={
            **{f"A{i}": 18 + i for i in range(6)},
            "SDA": 2,
            "SCL": 3,
            "LED_BUILTIN": 13,
        },
        notes=(
            "Hardware PWM: 3, 5, 6, 9, 10, 11, 13. "
            "Pins 0 and 1 are Serial1 TX/RX; USB CDC is separate."
        ),
    ),
    "stm32-bluepill": BoardSpec(
        id="stm32-bluepill",
        name="STM32F103C8T6 Blue Pill",
        aliases=("bluepill", "bluepill_f103c8", "stm32f103", "stm32"),
        valid_pins=frozenset(range(0, 35)),
        input_only_pins=frozenset(),
        flash_pins=frozenset(),
        strapping_pins=frozenset({18}),  # PB2 / BOOT1
        adc_pins=frozenset(range(0, 8)) | frozenset({16, 17}),  # PA0-PA7, PB0-PB1
        adc2_pins=frozenset(),
        pwm_pins=frozenset({0, 1, 2, 3, 6, 7, 8, 9, 10, 16, 17, 22, 23, 24, 25}),
        uart0_pins=frozenset({9, 10}),  # PA9 (TX), PA10 (RX)
        pin_aliases={
            **{f"PA{i}": i for i in range(16)},
            **{f"PB{i}": 16 + i for i in range(16)},
            "PC13": 32,
            "PC14": 33,
            "PC15": 34,
            "LED_BUILTIN": 32,
            "SDA": 23,  # PB7
            "SCL": 22,  # PB6
            "TX": 9,  # PA9
            "RX": 10,  # PA10
        },
        notes=(
            "Encoded indices: PA0-PA15 (0-15), PB0-PB15 (16-31), PC13-PC15 (32-34). "
            "PB2 is BOOT1 strapping pin; PC13 is the onboard active-low LED."
        ),
    ),
    "teensy40": BoardSpec(
        id="teensy40",
        name="Teensy 4.0 / 4.1",
        aliases=("teensy", "teensy41", "teensy-4.0", "teensy-4.1", "teensy4"),
        valid_pins=frozenset(range(0, 40)),
        input_only_pins=frozenset(),
        flash_pins=frozenset(),
        strapping_pins=frozenset(),
        adc_pins=frozenset(range(14, 28)),
        adc2_pins=frozenset(),
        pwm_pins=(
            frozenset(range(0, 16)) | frozenset({18, 19, 22, 23, 24, 25, 28, 29, 33, 36, 37})
        ),
        uart0_pins=frozenset({0, 1}),
        pin_aliases={
            **{f"A{i}": 14 + i for i in range(14)},
            "LED_BUILTIN": 13,
            "SDA": 18,
            "SCL": 19,
            "TX": 1,
            "RX": 0,
        },
        notes=("Analog inputs A0-A13 map to pins 14-27. GPIO are 3.3V only (not 5V tolerant)."),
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
