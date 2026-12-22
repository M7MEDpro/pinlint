# pinlint

**Static hardware pinout & GPIO safety linter for Arduino, ESP32, ESP32-S3, ESP32-C3, ESP8266, RP2040, PlatformIO, and ESPHome.**

*Like `ruff`, but for your microcontroller pins — catch bootloops, input-only outputs, `ADC2` + WiFi bugs, strapping pin traps, and GPIO conflicts **before** you flash.*

[![CI](https://github.com/M7MEDpro/pinlint/actions/workflows/ci.yml/badge.svg)](https://github.com/M7MEDpro/pinlint/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue.svg)](https://www.python.org/)
[![Zero Dependencies](https://img.shields.io/badge/dependencies-0-brightgreen.svg)](pyproject.toml)
[![MCP Server](https://img.shields.io/badge/MCP-stdio%20server-purple.svg)](server.json)
[![GitHub Action](https://img.shields.io/badge/GitHub%20Action-ready-2088FF.svg)](action.yml)

---

## Why `pinlint`?

Most Arduino and ESP32 bugs are **hardware constraint mistakes** that compile with zero errors:

- Setting **GPIO 34–39 as `OUTPUT`** on ESP32 (they are input-only — nothing happens).
- Touching **GPIO 6–11** on ESP32 (connected to internal SPI Flash — instant crash/bootloop).
- Calling **`analogRead()` on ADC2** while **`WiFi.begin()`** is active (silently fails or returns garbage).
- Putting pull-ups/pull-downs on **strapping pins** (GPIO 0, 2, 12, 15) that prevent flashing or booting.
- Reusing an **I2C/SPI/UART pin** for a second conflicting peripheral.
- Calling **`analogWrite()`** on a non-PWM pin on Arduino Uno/Nano.

`pinlint` catches all of these **statically in milliseconds**, with **zero runtime dependencies**, and ships as:

1. **CLI** (`pinlint check`) — terminal, JSON, and GitHub Actions annotations.
2. **MCP Server** (`pinlint mcp`) — lets Claude Code, Cursor, Antigravity, and VS Code verify pinouts before giving you code.
3. **Agent Skill** ([`SKILL.md`](SKILL.md)) — drop-in hardware safety instructions for AI coding agents.
4. **GitHub Action** ([`action.yml`](action.yml)) — fail PRs that introduce pinout bugs.

---

## Demo

```bash
pinlint check examples/buggy_esp32.ino --board esp32
```

```text
examples/buggy_esp32.ino:13:11: PL003 (error) GPIO 34 is input-only on ESP32 DevKit (WROOM-32) and cannot be used in `pinMode(..., OUTPUT)`.
  13 |   pinMode(LED_PIN, OUTPUT);      // PL003: GPIO 34 is input-only on ESP32
     |           ^
  = hint: Move this output to a bidirectional GPIO (GPIO 34-39 on ESP32 / A6-A7 on Nano are input-only).

examples/buggy_esp32.ino:14:11: PL002 (error) GPIO 6 is reserved for internal SPI Flash on ESP32 DevKit (WROOM-32).
  14 |   pinMode(FLASH_PIN, OUTPUT);    // PL002: GPIO 6 is reserved for SPI Flash
     |           ^
  = hint: Using flash pins causes an immediate crash or bootloop. Choose a free GPIO.

examples/buggy_esp32.ino:15:11: PL005 (warning) GPIO 12 is a strapping/boot-mode pin on ESP32 DevKit (WROOM-32).
  15 |   pinMode(STRAP_PIN, OUTPUT);    // PL005: GPIO 12 is a strapping pin
     |           ^
  = hint: External pull-ups/pull-downs may prevent flashing or booting. Add `// pinlint: ignore PL005` if verified safe.

examples/buggy_esp32.ino:17:11: PL006 (warning) Pin 21 conflicts: used as `pinMode(..., OUTPUT)` (output) and previously as `Wire.begin (SDA)` (i2c, line 16).
  17 |   pinMode(21, OUTPUT);           // PL006: GPIO 21 conflicts with I2C
     |           ^
  = hint: Assign each peripheral or distinct role to its own dedicated GPIO.

examples/buggy_esp32.ino:21:24: PL004 (error) GPIO 4 uses ADC2, which cannot be read with `analogRead` while WiFi is enabled.
  21 |   int val = analogRead(SENSOR_PIN); // PL004: GPIO 4 is ADC2 (breaks with WiFi)
     |                        ^
  = hint: Use an ADC1 pin instead (e.g., GPIO 32, 33, 34, 35, 36, 39).

examples/buggy_esp32.ino:22:16: PL003 (error) GPIO 34 is input-only on ESP32 DevKit (WROOM-32) and cannot be used in `digitalWrite`.
  22 |   digitalWrite(LED_PIN, val > 500 ? HIGH : LOW);
     |                ^
  = hint: Move this output to a bidirectional GPIO (GPIO 34-39 on ESP32 / A6-A7 on Nano are input-only).

Found 4 errors, 2 warnings.
```

---

## Quick Start

Run with **zero setup** using [`uv`](https://docs.astral.sh/uv/):

```bash
# Lint an Arduino / ESP32 sketch
uvx --from git+https://github.com/M7MEDpro/pinlint pinlint check sketch.ino --board esp32

# Auto-detect board from platformio.ini or ESPHome YAML
uvx --from git+https://github.com/M7MEDpro/pinlint pinlint check .

# Machine-readable JSON output
uvx --from git+https://github.com/M7MEDpro/pinlint pinlint check sketch.ino --board esp32 --format json

# Treat warnings as errors in CI
uvx --from git+https://github.com/M7MEDpro/pinlint pinlint check . --strict
```

Or install locally from source:

```bash
git clone https://github.com/M7MEDpro/pinlint.git
cd pinlint
pip install .
```

---

## Use as an MCP Server (Claude, Cursor, Antigravity, VS Code)

`pinlint mcp` is a **zero-dependency stdio MCP server** with 4 tools:

| Tool | Description |
|---|---|
| `lint_code` | Lint raw Arduino C/C++ or ESPHome YAML source code for a target board |
| `lint_path` | Lint a local file or directory (auto-detecting `platformio.ini` / ESPHome YAML) |
| `list_boards` | List all supported microcontrollers and aliases |
| `get_board_pinout` | Return valid, input-only, flash, strapping, ADC, ADC2, PWM, and UART0 pins |

Add to your MCP config (`claude_desktop_config.json`, `.cursor/mcp.json`, etc.):

```json
{
  "mcpServers": {
    "pinlint": {
      "command": "uvx",
      "args": ["--from", "git+https://github.com/M7MEDpro/pinlint", "pinlint", "mcp"]
    }
  }
}
```

---

## Use as a GitHub Action

```yaml
name: Hardware Pinout Lint

on: [push, pull_request]

jobs:
  pinlint:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: M7MEDpro/pinlint@main
        with:
          path: .
          # board: esp32   # optional: auto-detected from platformio.ini / ESPHome YAML
          # ignore: PL005,PL009
          # strict: "true"
```

---

## Supported Boards (14)

| Board ID | Name | Common Aliases |
|---|---|---|
| `esp32` | ESP32 DevKit (WROOM-32) | `esp32dev`, `esp32-wroom-32`, `nodemcu-32s`, `lolin32` |
| `esp32-s3` | ESP32-S3 DevKitC | `esp32s3`, `esp32-s3-devkitc-1`, `esp32s3box` |
| `esp32-s2` | ESP32-S2 DevKit / Mini | `esp32s2`, `esp32-s2-saola-1`, `lolin_s2_mini` |
| `esp32-c3` | ESP32-C3 DevKit / SuperMini | `esp32c3`, `esp32-c3-supermini`, `lolin_c3_mini` |
| `esp32-c6` | ESP32-C6 DevKit | `esp32c6`, `esp32-c6-devkitc-1`, `esp32-c6-devkitm-1` |
| `esp8266` | ESP8266 (NodeMCU / Wemos D1 Mini) | `nodemcuv2`, `d1_mini`, `wemos_d1_mini`, `esp12e` |
| `arduino-uno` | Arduino Uno (ATmega328P) | `uno`, `arduino_uno`, `atmega328p` |
| `arduino-nano` | Arduino Nano (ATmega328P) | `nano`, `nanoatmega328`, `nanoatmega328new` |
| `arduino-mega` | Arduino Mega 2560 | `mega`, `mega2560`, `megaatmega2560` |
| `arduino-leonardo` | Arduino Leonardo / Pro Micro (ATmega32U4) | `leonardo`, `promicro`, `atmega32u4` |
| `rp2040` | Raspberry Pi Pico (RP2040) | `pico`, `rpipico`, `pico_w`, `rp2040-zero` |
| `rp2350` | Raspberry Pi Pico 2 (RP2350) | `pico2`, `rpipico2`, `pico2_w` |
| `stm32-bluepill` | STM32F103C8T6 Blue Pill | `bluepill`, `bluepill_f103c8`, `stm32f103`, `stm32` |
| `teensy40` | Teensy 4.0 / 4.1 | `teensy`, `teensy41`, `teensy-4.0`, `teensy-4.1` |

Inspect any board's exact GPIO table from the terminal:

```bash
pinlint boards esp32
```

---

## Rules Reference

| Rule | Severity | Description |
|---|---|---|
| `PL001` | error | Pin does not exist on the target board |
| `PL002` | error | Pin is reserved for internal SPI Flash (crash / bootloop) |
| `PL003` | error | Input-only pin used as OUTPUT, PWM, `digitalWrite`, or Servo |
| `PL004` | error | ADC2 pin read with `analogRead()` while WiFi is enabled (ESP32 family) |
| `PL005` | warning | Strapping / boot-mode pin used (verify boot safety) |
| `PL006` | warning | Same GPIO assigned to conflicting peripherals or roles |
| `PL007` | error | PWM / `analogWrite()` on a pin without PWM support |
| `PL008` | error | `analogRead()` / ADC on a pin without ADC support |
| `PL009` | warning | UART0 TX/RX pin used (may interfere with USB Serial or flashing) |

### Inline Suppression

```cpp
pinMode(2, OUTPUT); // pinlint: ignore PL005
```

---

## Supported Inputs

- **Arduino sketches:** `.ino`
- **C / C++ firmware:** `.cpp`, `.cc`, `.cxx`, `.c`, `.h`, `.hpp` (with `#define` / `const` / `constexpr` / `GPIO_NUM_*` / `A0`–`A7` / `D0`–`D8` resolution)
- **PlatformIO projects:** auto-detects `board = ...` from `platformio.ini`
- **ESPHome YAML:** `.yaml` / `.yml` configs with `esp32:`, `esp8266:`, or `rp2040:` sections (zero YAML dependency)

---

## Contributing

Adding a new board (e.g., STM32, Teensy, Arduino Mega, ESP32-C6, nRF52840) takes one `BoardSpec` entry in [`src/pinlint/boards.py`](src/pinlint/boards.py) plus a test in [`tests/test_boards.py`](tests/test_boards.py).

```bash
uv run --with pytest pytest -v
uv run --with ruff ruff check src tests
```

## License

[MIT](LICENSE) © 2026 [M7MEDpro](https://github.com/M7MEDpro)
