#include <Arduino.h>
#include <Preferences.h>
#include <WiFi.h>
#include <math.h>
#include <sys/time.h>
#include <time.h>

#include "aws_iot.h"
#include "config.h"
#include "obd_elm327.h"
#include "secrets.h"
#include "telemetry_json.h"

// -----------------------------------------------------------------------------
// Etapa 3: lectura OBD-II real + publicacion en AWS IoT Core.
//
// Flujo: ELM327 (Bluetooth) -> ObdSnapshot -> JSON con HMAC (Etapa 2) ->
// MQTT/TLS 8883 con certificado X.509 -> topico eva3/telemetry/esp32-eva3-01.
//
// Si no hay WiFi, NTP o certificados, la lectura OBD sigue funcionando y el
// JSON se imprime por el monitor serie; nunca se publican datos inventados.
// -----------------------------------------------------------------------------

ObdElm327 obd;
AwsIotClient aws;
Preferences sequencePrefs;
uint32_t sequenceNumber = 0;
uint32_t lastPublishAt = 0;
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
  // TLS valida la fecha del certificado: sin hora correcta el handshake falla.
  if (time(nullptr) > 1700000000) {
    timeSynced = true;
    const time_t now = time(nullptr);
    struct tm utc;
    localtime_r(&now, &utc);
    char stamp[32];
    strftime(stamp, sizeof(stamp), "%Y-%m-%d %H:%M:%S", &utc);
    Serial.printf("# NTP sincronizado: %s UTC (epoch %lu)\n", stamp,
                  static_cast<unsigned long>(now));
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

void printMqttStatus() {
  Serial.printf("# MQTT: estado=%s host=%s puerto=%d cliente=%s\n", aws.stateName(),
                AWS_IOT_HOST, AWS_IOT_PORT, AWS_IOT_CLIENT_ID);
  Serial.printf("# MQTT: topico=%s\n", TOPIC_TELEMETRY);
  Serial.printf("# MQTT: publicados=%lu fallos=%lu\n",
                static_cast<unsigned long>(aws.publishedCount()),
                static_cast<unsigned long>(aws.failedCount()));
  if (aws.lastError().length() > 0) {
    Serial.printf("# MQTT: ultimo_error=%s\n", aws.lastError().c_str());
  }
  if (!aws.isConnected()) {
    Serial.printf("# MQTT: reintento en %lu ms\n",
                  static_cast<unsigned long>(aws.nextRetryInMs()));
  }
}

// Publica un JSON ya construido. Devuelve true solo si AWS lo acepto.
bool publishPayload(const TelemetryJson& payload) {
  if (!aws.ensureConnected()) {
    Serial.printf("# MQTT: no conectado (%s); reintento en %lu ms\n",
                  aws.lastError().c_str(),
                  static_cast<unsigned long>(aws.nextRetryInMs()));
    return false;
  }

  if (!aws.publishTelemetry(payload.json)) {
    Serial.printf("# MQTT: %s\n", aws.lastError().c_str());
    return false;
  }

  Serial.printf("# MQTT: publicado seq=%lu en %s\n",
                static_cast<unsigned long>(payload.seq), TOPIC_TELEMETRY);
  return true;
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
      payload.vehicleStatus, payload.engineStatus, payload.capRpm, payload.capSpeed,
      payload.capTemperature, payload.capVoltage, payload.capFuel);

  publishPayload(payload);
}

// Vector fijo para comparar el HMAC del ESP32 con el del validador Python sin
// depender del vehiculo. Coincide con el ejemplo del contrato.
void fillSynthetic(ObdSnapshot& fake, ObdCapabilities& caps) {
  fake.rpm.valid = true;
  fake.rpm.value = 1850.0f;
  fake.speed.valid = true;
  fake.speed.value = 62.0f;
  fake.coolant.valid = true;
  fake.coolant.value = 87.0f;
  fake.fuel.valid = false;  // el Terios no soporta 012F
  fake.voltage.valid = true;
  fake.voltage.value = 13.8f;

  caps.rpm = true;
  caps.speed = true;
  caps.coolant = true;
  caps.fuel = false;
  caps.voltagePid = true;
}

// Imprime el vector sintetico sin publicar (comparable con el validador).
void printSyntheticTest() {
  ObdSnapshot fake;
  ObdCapabilities caps;
  fillSynthetic(fake, caps);

  const uint64_t ts = timeSynced ? nowEpochMs() : 1764500000000ULL;

  TelemetryJson payload;
  buildTelemetryFromObd(fake, caps, true, 1, ts, payload);

  Serial.println("# Prueba sintetica: rpm=1850 speed=62 temp=87 volt=13.8 fuel=N/D");
  Serial.printf("# canonical: %s\n", payload.canonical.c_str());
  Serial.printf("JSON %s\n", payload.json.c_str());
}

// Publica el vector sintetico: sirve para probar la nube sin el vehiculo.
void publishSyntheticTest() {
  ObdSnapshot fake;
  ObdCapabilities caps;
  fillSynthetic(fake, caps);

  const uint64_t ts = timeSynced ? nowEpochMs() : 1764500000000ULL;
  const uint32_t nextSeq = sequenceNumber + 1;

  TelemetryJson payload;
  buildTelemetryFromObd(fake, caps, true, nextSeq, ts, payload);

  sequenceNumber = nextSeq;
  sequencePrefs.putUInt("seq", sequenceNumber);

  Serial.println("# Prueba sintetica publicada (no es una lectura del vehiculo)");
  Serial.printf("# canonical: %s\n", payload.canonical.c_str());
  Serial.printf("JSON %s\n", payload.json.c_str());
  publishPayload(payload);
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
        printSyntheticTest();
        break;
      case 'x':
      case 'X':
        publishSyntheticTest();
        break;
      case 'm':
      case 'M':
        printMqttStatus();
        break;
      case 'c':
      case 'C':
        obd.printCapabilities();
        break;
      case 'p':
      case 'P':
        printSnapshot();
        break;
      case 'w':
      case 'W':
        Serial.println("# WiFi/MQTT: reiniciando enlaces");
        WiFi.disconnect();
        wifiAttemptPending = false;
        aws.forceReconnect();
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
            "# Comandos: j=publicar JSON ahora  t=vector sintetico (solo imprime)  "
            "x=publicar vector sintetico  m=estado MQTT  p=leer ahora  "
            "c=capacidades  w=reiniciar WiFi/MQTT  r=reconectar BT  "
            "i=reiniciar AT  s=escanear Bluetooth");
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
  Serial.println("# EVA3 - Etapa 3: publicacion en AWS IoT Core");
  Serial.printf("# Firmware: %s\n", STAGE3_VERSION);
  Serial.printf("# Endpoint: %s:%d\n", AWS_IOT_HOST, AWS_IOT_PORT);
  Serial.printf("# Topico  : %s\n", TOPIC_TELEMETRY);
  Serial.println("# =============================================");

  sequencePrefs.begin("eva3seq", false);
  sequenceNumber = sequencePrefs.getUInt("seq", 0);
  Serial.printf("# secuencia persistida: %lu\n", static_cast<unsigned long>(sequenceNumber));

  WiFi.mode(WIFI_STA);
  connectWifi();
  configTime(0, 0, "pool.ntp.org", "time.google.com");

  if (!aws.begin()) {
    Serial.printf("# MQTT: sin certificados (%s)\n", aws.lastError().c_str());
    Serial.println("# MQTT: coloca esp32/certs/device.crt.pem y device.key.pem y recompila.");
  }

  if (!obd.begin()) {
    Serial.printf("# OBD: no se pudo iniciar (%s)\n", obd.lastError().c_str());
    Serial.println("# OBD: se reintentara automaticamente.");
  }
  Serial.printf("# heap libre tras OBD: %u B\n", static_cast<unsigned>(ESP.getFreeHeap()));
}

void loop() {
  obd.loop();
  connectWifi();
  updateTimeSync();
  aws.loop();
  handleSerialCommands();

  if (millis() - lastPublishAt >= PUBLISH_INTERVAL_MS) {
    lastPublishAt = millis();
    emitJson(false);
  }

  delay(5);
}
