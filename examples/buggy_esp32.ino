#include <WiFi.h>
#include <Wire.h>

#define LED_PIN 34
#define FLASH_PIN 6
#define SENSOR_PIN 4
#define STRAP_PIN 12

void setup() {
  Serial.begin(115200);
  WiFi.begin("my-ssid", "my-password");

  pinMode(LED_PIN, OUTPUT);      // PL003: GPIO 34 is input-only on ESP32
  pinMode(FLASH_PIN, OUTPUT);    // PL002: GPIO 6 is reserved for SPI Flash
  pinMode(STRAP_PIN, OUTPUT);    // PL005: GPIO 12 is a strapping pin
  Wire.begin(21, 22);
  pinMode(21, OUTPUT);           // PL006: GPIO 21 conflicts with I2C
}

void loop() {
  int val = analogRead(SENSOR_PIN); // PL004: GPIO 4 is ADC2 (breaks with WiFi)
  digitalWrite(LED_PIN, val > 500 ? HIGH : LOW);
  delay(100);
}
