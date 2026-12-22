import pytest

from pinlint import lint_source


def _rules(source: str, board: str = "esp32", ignore: set[str] | None = None) -> list[str]:
    return [d.rule for d in lint_source(source, board=board, ignore=ignore)]


def test_pl001_invalid_pin() -> None:
    assert "PL001" in _rules("void setup() { pinMode(99, OUTPUT); }", "esp32")
    assert "PL001" in _rules("void setup() { pinMode(20, OUTPUT); }", "esp32")


def test_pl002_flash_reserved_pin() -> None:
    assert _rules("void setup() { pinMode(6, OUTPUT); }", "esp32") == ["PL002"]
    assert _rules("void setup() { pinMode(11, INPUT); }", "esp32") == ["PL002"]


def test_pl003_input_only_as_output() -> None:
    for pin in (34, 35, 36, 39):
        rules = _rules(f"void setup() {{ pinMode({pin}, OUTPUT); }}", "esp32")
        assert "PL003" in rules
    # Input-only pin read as INPUT must pass cleanly.
    assert _rules("void setup() { pinMode(34, INPUT); int v = digitalRead(34); }", "esp32") == []
    # Arduino Nano A6/A7 are also input-only.
    assert "PL003" in _rules("void setup() { pinMode(A6, OUTPUT); }", "arduino-nano")


def test_pl004_adc2_with_wifi() -> None:
    code_wifi = """
    #include <WiFi.h>
    void loop() { int x = analogRead(4); }
    """
    assert "PL004" in _rules(code_wifi, "esp32")

    # ADC1 pin with WiFi must NOT trigger PL004.
    code_adc1 = """
    #include <WiFi.h>
    void loop() { int x = analogRead(32); }
    """
    assert "PL004" not in _rules(code_adc1, "esp32")

    # ADC2 pin without WiFi must NOT trigger PL004.
    assert "PL004" not in _rules("void loop() { int x = analogRead(4); }", "esp32")


def test_pl005_strapping_pin_and_inline_ignore() -> None:
    assert "PL005" in _rules("void setup() { pinMode(12, OUTPUT); }", "esp32")
    assert _rules("void setup() { pinMode(12, OUTPUT); // pinlint: ignore PL005\n}", "esp32") == []
    assert _rules("void setup() { pinMode(12, OUTPUT); // pinlint: ignore\n}", "esp32") == []
    assert _rules("void setup() { pinMode(12, OUTPUT); }", "esp32", ignore={"PL005"}) == []


def test_pl006_duplicate_conflicting_roles_and_no_false_positives() -> None:
    # Standard pinMode + digitalWrite on the same pin is valid!
    valid = """
    void setup() { pinMode(18, OUTPUT); }
    void loop() { digitalWrite(18, HIGH); }
    """
    assert _rules(valid, "esp32") == []

    # I2C + OUTPUT on the same pin MUST conflict.
    conflict = """
    void setup() {
      Wire.begin(21, 22);
      pinMode(21, OUTPUT);
    }
    """
    assert "PL006" in _rules(conflict, "esp32")

    # pinMode(OUTPUT) + analogWrite/ledcAttach is valid (compatible).
    pwm_valid = """
    void setup() {
      pinMode(18, OUTPUT);
      analogWrite(18, 128);
    }
    """
    assert _rules(pwm_valid, "esp32") == []


def test_pl007_non_pwm_pin_on_uno() -> None:
    assert "PL007" in _rules("void setup() { analogWrite(2, 128); }", "arduino-uno")
    assert _rules("void setup() { analogWrite(3, 128); }", "arduino-uno") == []


def test_pl008_non_adc_pin() -> None:
    assert "PL008" in _rules("void loop() { analogRead(5); }", "arduino-uno")
    assert _rules("void loop() { analogRead(A0); }", "arduino-uno") == []
    assert "PL008" in _rules("void loop() { analogRead(2); }", "rp2040")
    assert _rules("void loop() { analogRead(26); }", "rp2040") == []


def test_pl009_uart0_pin_warning() -> None:
    assert "PL009" in _rules("void setup() { pinMode(1, OUTPUT); }", "arduino-uno")
    assert "PL009" in _rules("void setup() { pinMode(3, INPUT); }", "esp32")


def test_unknown_board_raises_value_error() -> None:
    with pytest.raises(ValueError, match="Unknown board"):
        lint_source("void setup() {}", board="potato-mcu")


def test_new_boards_constraints() -> None:
    # Arduino Mega 2560: pin 22 is not PWM, pin 44 is PWM, A15 (69) is ADC.
    assert "PL007" in _rules("void setup() { analogWrite(22, 128); }", "arduino-mega")
    assert _rules("void setup() { analogWrite(44, 128); }", "arduino-mega") == []
    assert _rules("void loop() { analogRead(A15); }", "arduino-mega") == []

    # Arduino Leonardo / Pro Micro: pin 4 is ADC, pin 2 is not PWM.
    assert _rules("void loop() { analogRead(4); }", "arduino-leonardo") == []
    assert "PL007" in _rules("void setup() { analogWrite(2, 128); }", "arduino-leonardo")

    # ESP32-S2: GPIO 46 is input-only; ADC2 + WiFi triggers PL004.
    assert "PL003" in _rules("void setup() { pinMode(46, OUTPUT); }", "esp32-s2")
    assert "PL004" in _rules("#include <WiFi.h>\nvoid loop() { analogRead(11); }", "esp32-s2")

    # ESP32-C6: GPIO 8 is strapping, GPIO 0-6 are ADC1 (no WiFi conflict).
    assert "PL005" in _rules("void setup() { pinMode(8, OUTPUT); }", "esp32-c6")
    assert _rules("#include <WiFi.h>\nvoid loop() { analogRead(0); }", "esp32-c6") == []

    # RP2350 (Pico 2): GP2 is not ADC, GP26 is ADC.
    assert "PL008" in _rules("void loop() { analogRead(2); }", "rp2350")
    assert _rules("void loop() { analogRead(26); }", "rp2350") == []

    # STM32 Blue Pill: PA0 is ADC, PC13 is onboard LED, PB2 is BOOT1 strapping.
    assert _rules("void loop() { analogRead(PA0); }", "stm32-bluepill") == []
    assert _rules("void setup() { pinMode(PC13, OUTPUT); }", "stm32-bluepill") == []
    assert "PL005" in _rules("void setup() { pinMode(PB2, OUTPUT); }", "stm32-bluepill")

    # Teensy 4.0/4.1: A0 (14) is ADC, pin 16 is not PWM.
    assert _rules("void loop() { analogRead(A0); }", "teensy40") == []
    assert "PL007" in _rules("void setup() { analogWrite(16, 128); }", "teensy40")
