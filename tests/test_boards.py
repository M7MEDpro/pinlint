from pathlib import Path

from pinlint.boards import BOARDS, detect_board_from_platformio, resolve_board


def test_all_expected_boards_present() -> None:
    expected = {
        "esp32",
        "esp32-s3",
        "esp32-s2",
        "esp32-c3",
        "esp32-c6",
        "esp8266",
        "arduino-uno",
        "arduino-nano",
        "arduino-mega",
        "arduino-leonardo",
        "rp2040",
        "rp2350",
        "stm32-bluepill",
        "teensy40",
    }
    assert expected == set(BOARDS)


def test_resolve_board_aliases_and_case() -> None:
    assert resolve_board("ESP32") is BOARDS["esp32"]
    assert resolve_board("esp32dev") is BOARDS["esp32"]
    assert resolve_board("esp32s3") is BOARDS["esp32-s3"]
    assert resolve_board("esp32s2") is BOARDS["esp32-s2"]
    assert resolve_board("esp32c6") is BOARDS["esp32-c6"]
    assert resolve_board("d1_mini") is BOARDS["esp8266"]
    assert resolve_board("uno") is BOARDS["arduino-uno"]
    assert resolve_board("nanoatmega328") is BOARDS["arduino-nano"]
    assert resolve_board("mega2560") is BOARDS["arduino-mega"]
    assert resolve_board("promicro") is BOARDS["arduino-leonardo"]
    assert resolve_board("pico") is BOARDS["rp2040"]
    assert resolve_board("pico2") is BOARDS["rp2350"]
    assert resolve_board("bluepill") is BOARDS["stm32-bluepill"]
    assert resolve_board("teensy41") is BOARDS["teensy40"]
    assert resolve_board("unknown-board") is None


def test_board_to_dict_contains_constraints() -> None:
    data = BOARDS["esp32"].to_dict()
    assert data["id"] == "esp32"
    assert 34 in data["input_only_pins"]
    assert 6 in data["flash_pins"]
    assert 4 in data["adc2_pins"]


def test_detect_board_from_platformio_ini(tmp_path: Path) -> None:
    (tmp_path / "platformio.ini").write_text(
        "[env:esp32dev]\nplatform = espressif32\nboard = esp32dev\nframework = arduino\n",
        encoding="utf-8",
    )
    src = tmp_path / "src" / "main.cpp"
    src.parent.mkdir()
    src.write_text("void setup() {}\n", encoding="utf-8")

    assert detect_board_from_platformio(src) == "esp32"
    assert detect_board_from_platformio(tmp_path) == "esp32"


def test_detect_board_from_platformio_missing_or_unknown(tmp_path: Path) -> None:
    assert detect_board_from_platformio(tmp_path) is None
    (tmp_path / "platformio.ini").write_text(
        "[env:custom]\nboard = mystery_mcu\n", encoding="utf-8"
    )
    assert detect_board_from_platformio(tmp_path) is None
