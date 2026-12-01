#pragma once

#include <Arduino.h>

struct Telemetry {
  uint32_t seq;
  int rpm;
  int speed;
  int temperature;
  float voltage;
  int fuel;
  const char* vehicleStatus;
  const char* engineStatus;
};

// Simula las métricas del vehículo con esp_random(). No hay sensores físicos.
Telemetry readSensors(uint32_t seq);

// Cadena canónica firmada: deviceId|ts|seq|rpm|speed|temperature|voltage|fuel
String buildCanonicalPayload(const Telemetry& telemetry, uint64_t ts);

// HMAC-SHA256 en hexadecimal con EVA3_HMAC_KEY.
String computeHmacHex(const String& payload);

// JSON que se publica en eva3/telemetry/esp32-eva3-01.
String buildTelemetryJson(const Telemetry& telemetry, uint64_t ts, const String& hmacHex);
