---
name: pinlint
description: Static hardware pinout and GPIO safety linter for Arduino, ESP32, ESP32-S3, ESP32-C3, ESP8266, RP2040, PlatformIO, and ESPHome. Use whenever writing, reviewing, or modifying embedded firmware code that configures GPIO pins, PWM, ADC, I2C, SPI, UART, Servo, or WiFi.
---

# pinlint — Hardware Pinout & GPIO Safety Linter

Before finishing, delivering, or flashing any Arduino, ESP32, ESP8266, RP2040, PlatformIO, or ESPHome code, run `pinlint` to catch real hardware bugs statically.

## When to use

- After writing or editing `.ino`, `.cpp`, `.c`, `.h`, `.hpp`, or ESPHome `.yaml` files.
- Before running `arduino-cli upload` or `pio run -t upload`.
- When diagnosing bootloops, silent `analogRead()` failures with WiFi, dead output pins, or peripheral conflicts.

## Commands

```bash
# Lint a sketch for a specific board
uvx pinlint check sketch.ino --board esp32

# Auto-detect board from platformio.ini or ESPHome YAML
uvx pinlint check .

# Machine-readable JSON output
uvx pinlint check sketch.ino --board esp32 --format json

# Inspect exact hardware constraints for a board
uvx pinlint boards esp32

# List all supported rules (PL001-PL009)
uvx pinlint rules
```

## Rules you must fix before finishing

- **PL001 (error):** Pin does not exist on target board.
- **PL002 (error):** Pin is connected to internal SPI Flash (causes crash/bootloop).
- **PL003 (error):** Input-only pin used as OUTPUT, PWM, `digitalWrite`, or Servo.
- **PL004 (error):** ADC2 pin read with `analogRead()` while WiFi is enabled (returns garbage or fails on ESP32).
- **PL005 (warning):** Strapping / boot-mode pin used (verify external pull-up/pull-down won't break flashing/boot).
- **PL006 (warning):** Same GPIO assigned to multiple distinct peripherals/roles.
- **PL007 (error):** PWM / `analogWrite()` on a pin that does not support PWM.
- **PL008 (error):** `analogRead()` on a pin that does not support ADC.
- **PL009 (warning):** UART0 TX/RX pin used (may interfere with USB Serial monitor or flashing).

## Suppressing intentional hardware choices

Only suppress a warning when the hardware wiring is confirmed safe:

```cpp
pinMode(2, OUTPUT); // pinlint: ignore PL005
```

## MCP integration

If `pinlint mcp` is configured as an MCP server, prefer calling the `lint_code`, `lint_path`, `list_boards`, and `get_board_pinout` tools directly.
