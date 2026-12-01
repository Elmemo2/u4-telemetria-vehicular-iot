#include "aws_iot.h"

// Los archivos de esp32/certs/ se incrustan con board_build.embed_txtfiles.
// PlatformIO nombra los simbolos con la ruta completa y los puntos cambiados
// por guiones bajos: certs/device.crt.pem -> _binary_certs_device_crt_pem_start
extern const uint8_t aws_root_ca_start[] asm("_binary_certs_root_ca_pem_start");
extern const uint8_t aws_root_ca_end[] asm("_binary_certs_root_ca_pem_end");
extern const uint8_t aws_device_cert_start[] asm("_binary_certs_device_crt_pem_start");
extern const uint8_t aws_device_cert_end[] asm("_binary_certs_device_crt_pem_end");
extern const uint8_t aws_device_key_start[] asm("_binary_certs_device_key_pem_start");
extern const uint8_t aws_device_key_end[] asm("_binary_certs_device_key_pem_end");

bool AwsIotClient::begin() {
  if (configured_) {
    return certsReady_;
  }
  configured_ = true;

  mqtt_.setServer(AWS_IOT_HOST, AWS_IOT_PORT);
  mqtt_.setKeepAlive(AWS_IOT_KEEPALIVE_S);
  mqtt_.setSocketTimeout(AWS_IOT_SOCKET_TIMEOUT_S);

  if (!mqtt_.setBufferSize(MQTT_BUFFER_SIZE)) {
    lastError_ = "no se pudo reservar el buffer MQTT";
    Serial.printf("# MQTT: %s\n", lastError_.c_str());
    return false;
  }

  return loadCertificates();
}

bool AwsIotClient::loadCertificates() {
  // board_build.embed_txtfiles agrega un NUL al final, asi que los simbolos se
  // pueden pasar directo a mbedTLS. Viven en flash: no consumen heap.
  const char* ca = reinterpret_cast<const char*>(aws_root_ca_start);
  const char* cert = reinterpret_cast<const char*>(aws_device_cert_start);
  const char* key = reinterpret_cast<const char*>(aws_device_key_start);

  if (strstr(ca, "BEGIN CERTIFICATE") == nullptr) {
    lastError_ = "CA raiz invalida (esp32/certs/root-ca.pem)";
    return false;
  }
  if (strstr(cert, "PENDIENTE") != nullptr || strstr(key, "PENDIENTE") != nullptr) {
    lastError_ = "faltan los certificados del dispositivo (esp32/certs/device.*)";
    return false;
  }
  if (strstr(cert, "BEGIN CERTIFICATE") == nullptr) {
    lastError_ = "certificado del dispositivo invalido";
    return false;
  }
  if (strstr(key, "PRIVATE KEY") == nullptr) {
    lastError_ = "clave privada del dispositivo invalida";
    return false;
  }

  net_.setCACert(ca);
  net_.setCertificate(cert);
  net_.setPrivateKey(key);
  net_.setHandshakeTimeout(AWS_IOT_HANDSHAKE_TIMEOUT_S);

  certsReady_ = true;
  Serial.printf("# MQTT: certificados cargados (CA %u B, cert %u B, clave %u B)\n",
                static_cast<unsigned>(aws_root_ca_end - aws_root_ca_start),
                static_cast<unsigned>(aws_device_cert_end - aws_device_cert_start),
                static_cast<unsigned>(aws_device_key_end - aws_device_key_start));
  return true;
}

void AwsIotClient::loop() {
  if (mqtt_.connected()) {
    mqtt_.loop();
    return;
  }
  // Mantener la conexion no puede depender de que haya datos que publicar: si
  // el vehiculo esta apagado no se emite JSON, pero el MQTT debe reconectarse
  // igual para estar listo cuando llegue la primera lectura.
  ensureConnected();
}

bool AwsIotClient::ensureConnected() {
  if (mqtt_.connected()) {
    return true;
  }
  if (!certsReady_) {
    return false;
  }

  const uint32_t now = millis();
  if (static_cast<int32_t>(now - nextAttemptAt_) < 0) {
    return false;
  }

  if (WiFi.status() != WL_CONNECTED) {
    lastError_ = "WiFi no conectado";
    // Reintentar pronto: el enlace WiFi suele volver en pocos segundos.
    nextAttemptAt_ = now + MQTT_RETRY_MS;
    return false;
  }

  return connectOnce();
}

bool AwsIotClient::connectOnce() {
  const uint32_t now = millis();
  Serial.printf("# MQTT: conectando a %s:%d como %s (heap %u B, max %u B)\n", AWS_IOT_HOST,
                AWS_IOT_PORT, AWS_IOT_CLIENT_ID,
                static_cast<unsigned>(ESP.getFreeHeap()),
                static_cast<unsigned>(ESP.getMaxAllocHeap()));

  if (mqtt_.connect(AWS_IOT_CLIENT_ID)) {
    Serial.printf("# MQTT: conectado (TLS X.509, heap %u B)\n",
                  static_cast<unsigned>(ESP.getFreeHeap()));
    backoffMs_ = AWS_IOT_BACKOFF_MIN_MS;
    nextAttemptAt_ = now;
    lastError_ = "";
    return true;
  }

  char tlsError[96] = {0};
  const int tlsCode = net_.lastError(tlsError, sizeof(tlsError));
  // state() traduce el fallo de PubSubClient: -4 timeout de socket, -2 fallo de
  // conexion TCP/TLS, 4/5 credenciales o autorizacion denegada por la politica.
  String reason = String("rc=") + mqtt_.state();
  if (tlsCode != 0) {
    reason += String(", tls=0x") + String(static_cast<unsigned long>(tlsCode), HEX) +
              " (" + tlsError + ")";
  }
  onFailure(reason, now);
  return false;
}

void AwsIotClient::onFailure(const String& reason, uint32_t now) {
  lastError_ = reason;
  nextAttemptAt_ = now + backoffMs_;
  Serial.printf("# MQTT: fallo (%s); reintento en %lu ms\n", reason.c_str(),
                static_cast<unsigned long>(backoffMs_));

  const uint32_t doubled = backoffMs_ * 2;
  backoffMs_ = doubled > AWS_IOT_BACKOFF_MAX_MS ? AWS_IOT_BACKOFF_MAX_MS : doubled;

  // Libera el socket TLS; si queda abierto, el siguiente intento no tiene heap.
  net_.stop();
}

bool AwsIotClient::publishTelemetry(const String& json) {
  if (!mqtt_.connected()) {
    lastError_ = "sin conexion MQTT";
    return false;
  }

  if (!mqtt_.publish(TOPIC_TELEMETRY, json.c_str())) {
    lastError_ = String("fallo al publicar (rc=") + mqtt_.state() + ")";
    ++failed_;
    // Si el paquete no cabe o el socket esta roto, se fuerza reconexion.
    mqtt_.disconnect();
    nextAttemptAt_ = millis();
    return false;
  }

  ++published_;
  return true;
}

void AwsIotClient::forceReconnect() {
  mqtt_.disconnect();
  net_.stop();
  nextAttemptAt_ = millis();
  backoffMs_ = AWS_IOT_BACKOFF_MIN_MS;
}

bool AwsIotClient::isConnected() { return mqtt_.connected(); }

const char* AwsIotClient::stateName() {
  if (mqtt_.connected()) {
    return "conectado";
  }
  if (!certsReady_) {
    return "sin certificados";
  }
  return "desconectado";
}

uint32_t AwsIotClient::nextRetryInMs() const {
  const int32_t remaining = static_cast<int32_t>(nextAttemptAt_ - millis());
  return remaining > 0 ? static_cast<uint32_t>(remaining) : 0;
}
