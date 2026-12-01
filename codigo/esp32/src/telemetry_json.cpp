#include "telemetry_json.h"

#include <ArduinoJson.h>
#include <math.h>
#include <mbedtls/md.h>

#include "config.h"
#include "secrets.h"

namespace {

int clampInt(long value, int minimum, int maximum) {
  if (value < minimum) {
    return minimum;
  }
  if (value > maximum) {
    return maximum;
  }
  return static_cast<int>(value);
}

float clampVoltage(float value) {
  if (value < 0.0f) {
    return 0.0f;
  }
  if (value > 30.0f) {
    return 30.0f;
  }
  return value;
}

// La cadena canonica firma el voltaje con un decimal (%.1f); se redondea antes
// para que el valor del JSON y el firmado sean exactamente el mismo.
float roundVoltage(float value) {
  return roundf(value * 10.0f) / 10.0f;
}

}  // namespace

bool buildTelemetryFromObd(
    const ObdSnapshot& snapshot,
    const ObdCapabilities& capabilities,
    bool linkUp,
    uint32_t seq,
    uint64_t ts,
    TelemetryJson& out) {
  const bool rpmFresh = capabilities.rpm && snapshot.rpm.valid;
  const bool speedFresh = capabilities.speed && snapshot.speed.valid;
  const bool coolantFresh = capabilities.coolant && snapshot.coolant.valid;
  const bool fuelFresh = capabilities.fuel && snapshot.fuel.valid;
  const bool voltageSupported = capabilities.voltagePid || capabilities.voltageAdapter;
  const bool voltageFresh = voltageSupported && snapshot.voltage.valid;

  out = TelemetryJson();
  out.seq = seq;
  out.ts = ts;

  // Que PID entrega realmente el vehiculo (se muestra como N/D si es false).
  out.capRpm = capabilities.rpm;
  out.capSpeed = capabilities.speed;
  out.capTemperature = capabilities.coolant;
  out.capVoltage = voltageSupported;
  out.capFuel = capabilities.fuel;

  // Un PID no soportado o caducado viaja como 0 para respetar el rango del
  // validador; capabilities indica que ese 0 no es una lectura real.
  out.rpm = rpmFresh ? clampInt(lroundf(snapshot.rpm.value), 0, 10000) : 0;
  out.speed = speedFresh ? clampInt(lroundf(snapshot.speed.value), 0, 300) : 0;
  out.temperature =
      coolantFresh ? clampInt(lroundf(snapshot.coolant.value), -40, 150) : 0;
  out.voltage = voltageFresh ? clampVoltage(roundVoltage(snapshot.voltage.value)) : 0.0f;
  out.fuel = fuelFresh ? clampInt(lroundf(snapshot.fuel.value), 0, 100) : 0;

  const bool anyFresh = rpmFresh || speedFresh || coolantFresh || fuelFresh || voltageFresh;

  out.vehicleStatus = linkUp ? "CONECTADO" : "SIN_CONEXION";
  if (!linkUp || !anyFresh) {
    out.engineStatus = "SIN_DATOS";
  } else if (rpmFresh && out.rpm > 0) {
    out.engineStatus = "NORMAL";
  } else {
    // El enlace responde y hay datos frescos, pero el motor esta detenido.
    out.engineStatus = "DETENIDO";
  }

  char canonical[192];
  snprintf(
      canonical,
      sizeof(canonical),
      "%s|%llu|%lu|%d|%d|%d|%.1f|%d",
      DEVICE_ID,
      static_cast<unsigned long long>(out.ts),
      static_cast<unsigned long>(out.seq),
      out.rpm,
      out.speed,
      out.temperature,
      out.voltage,
      out.fuel);
  out.canonical = canonical;

  const String hmac = computeTelemetryHmac(out.canonical);

  JsonDocument document;
  document["deviceId"] = DEVICE_ID;
  document["ts"] = out.ts;
  document["seq"] = out.seq;
  document["rpm"] = out.rpm;
  document["speed"] = out.speed;
  document["temperature"] = out.temperature;
  document["voltage"] = out.voltage;
  document["fuel"] = out.fuel;
  document["vehicleStatus"] = out.vehicleStatus;
  document["engineStatus"] = out.engineStatus;

  JsonObject caps = document["capabilities"].to<JsonObject>();
  caps["rpm"] = out.capRpm;
  caps["speed"] = out.capSpeed;
  caps["temperature"] = out.capTemperature;
  caps["voltage"] = out.capVoltage;
  caps["fuel"] = out.capFuel;

  document["hmac"] = hmac;

  String output;
  serializeJson(document, output);
  out.json = output;
  return anyFresh;
}

String computeTelemetryHmac(const String& canonical) {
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
          reinterpret_cast<const unsigned char*>(canonical.c_str()),
          canonical.length()) != 0 ||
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
