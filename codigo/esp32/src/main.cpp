#include <Arduino.h>
#include <Preferences.h>
#include <PubSubClient.h>
#include <WiFi.h>
#include <esp_wifi.h>
#include <sys/time.h>
#include <time.h>

#include "buffer.h"
#include "config.h"
#include "secrets.h"
#include "serial_protocol.h"
#include "telemetry.h"

WiFiClient wifiClient;
PubSubClient mqttClient(wifiClient);

Preferences sequencePrefs;
TelemetryBuffer telemetryBuffer;
uint32_t sequenceNumber = 0;
uint32_t mqttRetryDelay = MQTT_RETRY_MS;
unsigned long lastPublishAt = 0;
unsigned long lastWifiAttemptAt = 0;
unsigned long lastMqttAttemptAt = 0;
bool timeSynced = false;

void connectWifi() {
  if (WiFi.status() == WL_CONNECTED) {
    return;
  }
  if (millis() - lastWifiAttemptAt < WIFI_RETRY_MS) {
    return;
  }
  lastWifiAttemptAt = millis();
  Serial.printf("# WiFi conectando a %s\n", WIFI_SSID);
  WiFi.mode(WIFI_STA);
  WiFi.begin(WIFI_SSID, WIFI_PASSWORD);
}

bool mqttConnect() {
  if (WiFi.status() != WL_CONNECTED || mqttClient.connected()) {
    return mqttClient.connected();
  }
  if (millis() - lastMqttAttemptAt < mqttRetryDelay) {
    return false;
  }
  lastMqttAttemptAt = millis();

  Serial.println("# MQTT conectando...");
  const bool connected = mqttClient.connect(
      DEVICE_ID,
      MQTT_USER,
      MQTT_PASSWORD,
      TOPIC_STATUS,
      1,
      true,
      "offline");

  if (connected) {
    Serial.println("# MQTT conectado");
    mqttRetryDelay = MQTT_RETRY_MS;
    mqttClient.publish(TOPIC_STATUS, "online", true);
  } else {
    Serial.printf("# MQTT fallo rc=%d\n", mqttClient.state());
    mqttRetryDelay = (mqttRetryDelay * 2 > 60000UL) ? 60000UL : mqttRetryDelay * 2;
    Serial.printf("# proximo intento MQTT en %lu ms\n", static_cast<unsigned long>(mqttRetryDelay));
  }
  return connected;
}

void flushBuffer() {
  while (!telemetryBuffer.isEmpty()) {
    const String queued = telemetryBuffer.pop();
    if (!mqttClient.publish(TOPIC_TELEMETRY, queued.c_str())) {
      telemetryBuffer.push(queued);
      Serial.println("# buffer: no se pudo reenviar; se conserva");
      return;
    }
    Serial.printf("# buffer reenviado (%u pendientes)\n", static_cast<unsigned>(telemetryBuffer.size()));
    delay(20);
  }
}

uint64_t nowEpochMs() {
  struct timeval tv;
  gettimeofday(&tv, nullptr);
  return static_cast<uint64_t>(tv.tv_sec) * 1000ULL + tv.tv_usec / 1000ULL;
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

void publishTelemetry() {
  if (!timeSynced) {
    Serial.println("# Esperando NTP; no se publica telemetria sin timestamp");
    return;
  }

  sequenceNumber++;
  sequencePrefs.putUInt("seq", sequenceNumber);
  const Telemetry telemetry = readSensors(sequenceNumber);
  const uint64_t ts = nowEpochMs();
  const String canonical = buildCanonicalPayload(telemetry, ts);
  const String hmac = computeHmacHex(canonical);
  const String payload = buildTelemetryJson(telemetry, ts, hmac);

  flushBuffer();
  const bool published = mqttClient.publish(TOPIC_TELEMETRY, payload.c_str());
  Serial.printf(
      "# publish seq=%lu ok=%d payload=%s\n",
      static_cast<unsigned long>(telemetry.seq),
      published,
      payload.c_str());

  if (!published) {
    telemetryBuffer.push(payload);
    Serial.printf("# telemetria encolada (%u en buffer)\n", static_cast<unsigned>(telemetryBuffer.size()));
  }
}

void setup() {
  Serial.begin(SERIAL_BAUD);
  delay(200);
  Serial.printf("# EVA3 ESP32 %s\n", FIRMWARE_VERSION);

  serialProtocolBegin();

  sequencePrefs.begin("eva3seq", false);
  sequenceNumber = sequencePrefs.getUInt("seq", 0);
  telemetryBuffer.begin();
  Serial.printf("# secuencia persistida: %lu\n", static_cast<unsigned long>(sequenceNumber));

  WiFi.mode(WIFI_STA);
  esp_wifi_set_ps(WIFI_PS_MIN_MODEM);
  connectWifi();

  configTime(0, 0, "pool.ntp.org", "time.google.com");

  mqttClient.setServer(MQTT_HOST, MQTT_PORT);
  mqttClient.setBufferSize(512);
  mqttClient.setKeepAlive(30);
}

void loop() {
  serialProtocolPoll();
  connectWifi();
  if (WiFi.status() == WL_CONNECTED) {
    updateTimeSync();
    if (mqttConnect()) {
      mqttClient.loop();
      if (timeSynced && millis() - lastPublishAt >= PUBLISH_INTERVAL_MS) {
        lastPublishAt = millis();
        publishTelemetry();
      }
    }
  }
  delay(10);
}
