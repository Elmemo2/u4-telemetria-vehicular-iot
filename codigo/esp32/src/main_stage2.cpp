#include <Arduino.h>
#include <Preferences.h>
#include <WiFi.h>
#include <math.h>
#include <sys/time.h>
#include <time.h>

#include "config.h"
#include "obd_elm327.h"
#include "secrets.h"
#include "telemetry_json.h"

// -----------------------------------------------------------------------------
// Etapa 2: JSON real a partir de los datos OBD-II.
//
// No publica en AWS todavia: imprime el JSON por el monitor serie para validar
// el contrato, la cadena canonica y el HMAC. WiFi/NTP se usan solo para que
// "ts" sea un epoch real (el backend rechaza timestamps con mas de 5 min de
// desfase). MQTT/TLS llegan en la Etapa 3.
// -----------------------------------------------------------------------------

ObdElm327 obd;
Preferences sequencePrefs;
uint32_t sequenceNumber = 0;
uint32_t lastJsonAt = 0;
uint32_t lastWifiAttemptAt = 0;
bool wifiAttemptPending = false;
bool timeSynced = false;
bool warnedNoNtp = false;

uint64_t nowEpochMs() {
  struct timeval tv;
  gettimeofday(&tv, nullptr);
  return static_cast<uint64_t>(tv.tv_sec) * 1000ULL + tv.tv_usec / 1000ULL;
}

void connectWifi() {
  const wl_status_t status = WiFi.status();
  if (status == WL_CONNECTED) {
    if (wifiAttemptPending) {
      wifiAttemptPending = false;
      Serial.printf("# WiFi conectado, IP %s\n", WiFi.localIP().toString().c_str());
    }
    return;
  }

  const uint32_t now = millis();
  // No reiniciar el intento antes de que termine: WiFi.begin() cancela la
  // conexion en curso y el ESP32 se queda reintentando para siempre.
  if (wifiAttemptPending && now - lastWifiAttemptAt < WIFI_CONNECT_TIMEOUT_MS) {
    return;
  }
  if (wifiAttemptPending) {
    Serial.printf("# WiFi no conecto (estado=%d); reintentando\n", static_cast<int>(status));
    WiFi.disconnect();
  }

  lastWifiAttemptAt = now;
  wifiAttemptPending = true;
  Serial.printf("# WiFi conectando a %s (estado=%d)\n", WIFI_SSID, static_cast<int>(status));
  WiFi.mode(WIFI_STA);
  WiFi.begin(WIFI_SSID, WIFI_PASSWORD);
}

void updateTimeSync() {
  if (timeSynced) {
    return;
  }
  if (time(nullptr) > 1700000000) {
    timeSynced = true;
    Serial.println("# NTP sincronizado");
  }
}

String formatInt(const ObdValue& value) {
  if (!value.valid) {
    return "N/D";
  }
  return String(static_cast<long>(lroundf(value.value)));
}

String formatFloat(const ObdValue& value, uint8_t decimals) {
  if (!value.valid) {
    return "N/D";
  }
  return String(value.value, static_cast<unsigned int>(decimals));
}

void printSnapshot() {
  const ObdSnapshot& s = obd.snapshot();

  const char* btState = "desconectado";
  if (obd.isConnected()) {
    btState = obd.engineSilent() ? "conectado (sin datos del motor)" : "conectado";
  }

  Serial.println("# ---------------- Lecturas OBD-II ----------------");
  Serial.printf("# Bluetooth    : %s\n", btState);
  Serial.printf("# RPM          : %s rpm\n", formatInt(s.rpm).c_str());
  Serial.printf("# Velocidad    : %s km/h\n", formatInt(s.speed).c_str());
  Serial.printf("# Refrigerante : %s C\n", formatInt(s.coolant).c_str());
  Serial.printf("# Combustible  : %s %%\n", formatInt(s.fuel).c_str());
  Serial.printf("# Voltaje      : %s V\n", formatFloat(s.voltage, 1).c_str());
}

void emitJson(bool force) {
  if (!obd.isConnected() && !force) {
    return;
  }
  if (!timeSynced && !force) {
    if (!warnedNoNtp) {
      warnedNoNtp = true;
      Serial.println("# JSON: esperando NTP; no se emite telemetria con ts invalido");
    }
    return;
  }

  const uint64_t ts = timeSynced ? nowEpochMs() : 1764500000000ULL;
  const uint32_t nextSeq = sequenceNumber + 1;

  TelemetryJson payload;
  const bool fresh = buildTelemetryFromObd(
      obd.snapshot(), obd.capabilities(), obd.isConnected(), nextSeq, ts, payload);

  if (!fresh && !force) {
    Serial.println("# JSON: sin datos frescos del motor; no se emite");
    return;
  }

  sequenceNumber = nextSeq;
  sequencePrefs.putUInt("seq", sequenceNumber);

  Serial.printf("# canonical: %s\n", payload.canonical.c_str());
  Serial.printf("JSON %s\n", payload.json.c_str());
  Serial.printf(
      "# estado: vehicle=%s engine=%s | caps rpm=%d speed=%d temp=%d volt=%d fuel=%d\n",
      payload.vehicleStatus,
      payload.engineStatus,
      payload.capRpm,
      payload.capSpeed,
      payload.capTemperature,
      payload.capVoltage,
      payload.capFuel);
}

// Vector fijo para comparar el HMAC del ESP32 con el del validador Python sin
// depender del vehiculo. Coincide con el ejemplo del contrato.
void emitSyntheticTest() {
  ObdSnapshot fake;
  fake.rpm.valid = true;
  fake.rpm.value = 1850.0f;
  fake.speed.valid = true;
  fake.speed.value = 62.0f;
  fake.coolant.valid = true;
  fake.coolant.value = 87.0f;
  fake.fuel.valid = false;  // el Terios no soporta 012F
  fake.voltage.valid = true;
  fake.voltage.value = 13.8f;

  ObdCapabilities caps;
  caps.rpm = true;
  caps.speed = true;
  caps.coolant = true;
  caps.fuel = false;
  caps.voltagePid = true;

  const uint64_t ts = timeSynced ? nowEpochMs() : 1764500000000ULL;

  TelemetryJson payload;
  buildTelemetryFromObd(fake, caps, true, 1, ts, payload);

  Serial.println("# Prueba sintetica: rpm=1850 speed=62 temp=87 volt=13.8 fuel=N/D");
  Serial.printf("# canonical: %s\n", payload.canonical.c_str());
  Serial.printf("JSON %s\n", payload.json.c_str());
}

void handleSerialCommands() {
  while (Serial.available() > 0) {
    const char c = static_cast<char>(Serial.read());
    switch (c) {
      case 'j':
      case 'J':
        emitJson(true);
        break;
      case 't':
      case 'T':
        emitSyntheticTest();
        break;
      case 'c':
      case 'C':
        obd.printCapabilities();
        break;
      case 'p':
      case 'P':
        printSnapshot();
        break;
      case 'r':
      case 'R':
        obd.reconnect();
        break;
      case 'i':
      case 'I':
        obd.reinitialize();
        break;
      case 's':
      case 'S':
        obd.scanDevices();
        break;
      case '?':
        Serial.println(
            "# Comandos: j=emitir JSON ahora  t=prueba sintetica  "
            "p=leer ahora  c=capacidades  r=reconectar  i=reiniciar AT  "
            "s=escanear Bluetooth");
        break;
      default:
        break;
    }
  }
}

void setup() {
  Serial.begin(SERIAL_BAUD);
  delay(300);

  Serial.println();
  Serial.println("# =============================================");
  Serial.println("# EVA3 - Etapa 2: JSON real desde OBD-II");
  Serial.printf("# Firmware: %s\n", STAGE2_VERSION);
  Serial.println("# Imprime el JSON por serie; aun no publica en AWS.");
  Serial.println("# Necesita WiFi para sincronizar la hora (ts epoch).");
  Serial.println("# =============================================");

  sequencePrefs.begin("eva3seq", false);
  sequenceNumber = sequencePrefs.getUInt("seq", 0);
  Serial.printf("# secuencia persistida: %lu\n", static_cast<unsigned long>(sequenceNumber));

  WiFi.mode(WIFI_STA);
  connectWifi();
  configTime(0, 0, "pool.ntp.org", "time.google.com");

  if (!obd.begin()) {
    Serial.printf("# OBD: no se pudo iniciar (%s)\n", obd.lastError().c_str());
    Serial.println("# OBD: se reintentara automaticamente.");
  }
}

void loop() {
  obd.loop();
  connectWifi();
  updateTimeSync();
  handleSerialCommands();

  if (millis() - lastJsonAt >= PUBLISH_INTERVAL_MS) {
    lastJsonAt = millis();
    emitJson(false);
  }

  delay(5);
}
