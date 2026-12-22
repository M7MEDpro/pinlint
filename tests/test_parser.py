from pinlint.boards import BOARDS
from pinlint.parser import detect_esphome_board, is_esphome_yaml, parse_cpp, parse_esphome_yaml


def test_parse_cpp_resolves_defines_consts_and_chained_aliases() -> None:
    code = """
    #define LED_PIN 2
    #define ALIAS_BTN A0
    constexpr uint8_t RELAY_PIN = 18;
    const int MOTOR_PIN = GPIO_NUM_25;

    void setup() {
      pinMode(LED_PIN, OUTPUT);
      pinMode(ALIAS_BTN, INPUT);
      digitalWrite(RELAY_PIN, HIGH);
      analogWrite(MOTOR_PIN, 128);
    }
    """
    parsed = parse_cpp(code, BOARDS["esp32"])
    by_call = {(u.call, u.pin) for u in parsed.usages}
    assert ("pinMode(..., OUTPUT)", 2) in by_call
    assert ("pinMode(..., INPUT)", 36) in by_call
    assert ("digitalWrite", 18) in by_call
    assert ("analogWrite", 25) in by_call


def test_parse_cpp_ignores_comments_and_strings_while_preserving_lines() -> None:
    code = """
    // pinMode(34, OUTPUT);
    /*
       pinMode(6, OUTPUT);
    */
    const char* msg = "digitalWrite(35, HIGH)";
    void setup() {
      pinMode(34, OUTPUT); // pinlint: ignore PL003
    }
    """
    parsed = parse_cpp(code, BOARDS["esp32"])
    assert len(parsed.usages) == 1
    assert parsed.usages[0].pin == 34
    assert parsed.usages[0].line == 8
    assert parsed.suppressions[8] == {"PL003"}


def test_parse_cpp_detects_wifi_and_peripherals() -> None:
    code = """
    #include <WiFi.h>
    void setup() {
      Wire.begin(21, 22);
      SPI.begin(18, 19, 23, 5);
      Serial2.begin(9600, SERIAL_8N1, 16, 17);
      servo.attach(13);
      attachInterrupt(digitalPinToInterrupt(4), isr, RISING);
    }
    """
    parsed = parse_cpp(code, BOARDS["esp32"])
    assert parsed.uses_wifi is True
    roles = {(u.pin, u.role) for u in parsed.usages}
    assert (21, "i2c") in roles
    assert (22, "i2c") in roles
    assert (18, "spi") in roles
    assert (16, "uart") in roles
    assert (13, "servo") in roles
    assert (4, "interrupt") in roles


def test_parse_esphome_yaml_detection_and_pins() -> None:
    yaml_cfg = """
esphome:
  name: sensor-node

esp32:
  board: esp32-s3-devkitc-1
  variant: esp32s3

wifi:
  ssid: "test"

sensor:
  - platform: adc
    pin: GPIO12
    name: "Battery"

switch:
  - platform: gpio
    pin:
      number: GPIO12
      mode: OUTPUT
"""
    assert is_esphome_yaml(yaml_cfg) is True
    assert detect_esphome_board(yaml_cfg) == "esp32-s3"
    parsed = parse_esphome_yaml(yaml_cfg, BOARDS["esp32-s3"])
    assert parsed.uses_wifi is True
    assert [(u.pin, u.role) for u in parsed.usages] == [(12, "adc"), (12, "output")]


def test_non_esphome_yaml_is_ignored() -> None:
    assert (
        is_esphome_yaml("name: CI\non: push\njobs:\n  test:\n    runs-on: ubuntu-latest\n") is False
    )
