#pragma once

#include <Arduino.h>

#include "obd_elm327.h"

// -----------------------------------------------------------------------------
// Etapa 2: convierte una lectura real de OBD-II al JSON que ya consume la app.
//
// Contrato (raspberry-api/models.py + VehicleData.kt):
//   deviceId, ts, seq, rpm, speed, temperature, voltage, fuel,
//   vehicleStatus, engineStatus, hmac
//
// Se agrega "capabilities" para que la app sepa que PID entrega realmente el
// vehiculo. Un PID no soportado viaja como 0 (para no romper el rango numerico)
// pero capabilities.<campo> = false indica que debe mostrarse como N/D.
// -----------------------------------------------------------------------------

struct TelemetryJson {
  uint32_t seq = 0;
  uint64_t ts = 0;
  int rpm = 0;
  int speed = 0;
  int temperature = 0;
  float voltage = 0.0f;
  int fuel = 0;
  const char* vehicleStatus = "SIN_CONEXION";
  const char* engineStatus = "SIN_DATOS";

  bool capRpm = false;
  bool capSpeed = false;
  bool capTemperature = false;
  bool capVoltage = false;
  bool capFuel = false;

  // Cadena firmada y JSON final, listos para publicar.
  String canonical;
  String json;
};

// Convierte la ultima lectura del ELM327 al contrato.
// Devuelve true si hay al menos una metrica fresca (publicable). Si devuelve
// false, el JSON igual se construye con ceros y estados "SIN_DATOS", pero no
// debe publicarse automaticamente: no se inventan datos.
bool buildTelemetryFromObd(
    const ObdSnapshot& snapshot,
    const ObdCapabilities& capabilities,
    bool linkUp,
    uint32_t seq,
    uint64_t ts,
    TelemetryJson& out);

// HMAC-SHA256 en hexadecimal con EVA3_HMAC_KEY. Misma cadena canonica de la
// Unidad 3: deviceId|ts|seq|rpm|speed|temperature|voltage(1 decimal)|fuel
String computeTelemetryHmac(const String& canonical);
