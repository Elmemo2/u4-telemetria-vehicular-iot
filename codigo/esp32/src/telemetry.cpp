#include "telemetry.h"

#include <ArduinoJson.h>
#include <mbedtls/md.h>

#include "config.h"
#include "secrets.h"

namespace {

int randomBetween(int minValue, int maxValue) {
  const uint32_t range = static_cast<uint32_t>(maxValue - minValue + 1);
  return minValue + static_cast<int>(esp_random() % range);
}

}  // namespace

Telemetry readSensors(uint32_t seq) {
  Telemetry telemetry;
  telemetry.seq = seq;
  telemetry.rpm = randomBetween(1500, 3000);
  telemetry.speed = randomBetween(40, 100);
  telemetry.temperature = randomBetween(80, 95);
  telemetry.voltage = 13.5f + static_cast<float>(esp_random() % 10) / 10.0f;
  telemetry.fuel = randomBetween(60, 75);
  telemetry.vehicleStatus = "CONNECTED";
  telemetry.engineStatus = "NORMAL";
  return telemetry;
}

String buildCanonicalPayload(const Telemetry& telemetry, uint64_t ts) {
  char buffer[192];
  snprintf(
      buffer,
      sizeof(buffer),
      "%s|%llu|%lu|%d|%d|%d|%.1f|%d",
      DEVICE_ID,
      static_cast<unsigned long long>(ts),
      static_cast<unsigned long>(telemetry.seq),
      telemetry.rpm,
      telemetry.speed,
      telemetry.temperature,
      telemetry.voltage,
      telemetry.fuel);
  return String(buffer);
}

String computeHmacHex(const String& payload) {
  uint8_t digest[32];
  mbedtls_md_context_t context;
  mbedtls_md_init(&context);

  const mbedtls_md_info_t* info = mbedtls_md_info_from_type(MBEDTLS_MD_SHA256);
  if (info == nullptr) {
    mbedtls_md_free(&context);
    return String();
  }

  if (mbedtls_md_setup(&context, info, 1) != 0 ||
      mbedtls_md_hmac_starts(
          &context,
          reinterpret_cast<const unsigned char*>(EVA3_HMAC_KEY),
          strlen(EVA3_HMAC_KEY)) != 0 ||
      mbedtls_md_hmac_update(
          &context,
          reinterpret_cast<const unsigned char*>(payload.c_str()),
          payload.length()) != 0 ||
      mbedtls_md_hmac_finish(&context, digest) != 0) {
    mbedtls_md_free(&context);
    return String();
  }

  mbedtls_md_free(&context);

  char hex[65];
  for (size_t i = 0; i < sizeof(digest); ++i) {
    snprintf(hex + (i * 2), sizeof(hex) - (i * 2), "%02x", digest[i]);
  }
  hex[64] = '\0';
  return String(hex);
}

String buildTelemetryJson(const Telemetry& telemetry, uint64_t ts, const String& hmacHex) {
  JsonDocument document;
  document["deviceId"] = DEVICE_ID;
  document["ts"] = ts;
  document["seq"] = telemetry.seq;
  document["rpm"] = telemetry.rpm;
  document["speed"] = telemetry.speed;
  document["temperature"] = telemetry.temperature;
  document["voltage"] = telemetry.voltage;
  document["fuel"] = telemetry.fuel;
  document["vehicleStatus"] = telemetry.vehicleStatus;
  document["engineStatus"] = telemetry.engineStatus;
  document["hmac"] = hmacHex;

  String output;
  serializeJson(document, output);
  return output;
}
