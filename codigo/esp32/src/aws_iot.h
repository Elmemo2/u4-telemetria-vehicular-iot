#pragma once

#include <Arduino.h>
#include <PubSubClient.h>
#include <WiFiClientSecure.h>

#include "config.h"

// -----------------------------------------------------------------------------
// Etapa 3: publicacion en AWS IoT Core por MQTT sobre TLS (puerto 8883).
//
// La identidad del dispositivo es el certificado X.509: no se usan usuario ni
// contrasena. Los tres archivos se incrustan en el firmware desde esp32/certs/
// (ver platformio.ini, entorno stage3) y estan ignorados por Git.
//
// La conexion se reintenta con espera exponencial (3 s a 30 s) sin bloquear el
// bucle principal: mientras no haya MQTT, la lectura OBD sigue funcionando y el
// JSON se imprime por el monitor serie.
// -----------------------------------------------------------------------------
class AwsIotClient {
 public:
  // Carga los certificados y configura el cliente. No abre la conexion.
  // Devuelve false si faltan los certificados o son invalidos.
  bool begin();

  // Mantiene vivo el MQTT. Debe llamarse con frecuencia.
  void loop();

  // Conecta si hace falta y si ya vencio la espera del reintento.
  // Devuelve true si el MQTT quedo conectado.
  bool ensureConnected();

  // Publica el JSON en TOPIC_TELEMETRY. Requiere conexion activa.
  bool publishTelemetry(const String& json);

  // Corta la conexion y permite reconectar en el proximo ensureConnected().
  void forceReconnect();

  bool isConnected();
  bool ready() const { return certsReady_; }

  String lastError() const { return lastError_; }
  const char* stateName();
  uint32_t publishedCount() const { return published_; }
  uint32_t failedCount() const { return failed_; }
  uint32_t nextRetryInMs() const;

 private:
  bool loadCertificates();
  bool connectOnce();
  void onFailure(const String& reason, uint32_t now);

  WiFiClientSecure net_;
  PubSubClient mqtt_{net_};
  bool certsReady_ = false;
  bool configured_ = false;
  uint32_t nextAttemptAt_ = 0;
  uint32_t backoffMs_ = AWS_IOT_BACKOFF_MIN_MS;
  uint32_t published_ = 0;
  uint32_t failed_ = 0;
  String lastError_;
};
