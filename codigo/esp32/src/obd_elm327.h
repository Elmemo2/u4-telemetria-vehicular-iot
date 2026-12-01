#pragma once

#include <Arduino.h>
#include <BluetoothSerial.h>

#include "config.h"

// -----------------------------------------------------------------------------
// Etapa 1: lectura de datos reales por OBD-II usando un ELM327 Bluetooth Classic.
//
// Regla importante: si el vehiculo no soporta un PID o no responde, el valor
// queda como "no valido". Nunca se inventa un 0, porque un 0 falso de
// combustible dispararia la alerta de "combustible bajo" en la app.
// -----------------------------------------------------------------------------

// Una metrica leida del vehiculo.
struct ObdValue {
  bool valid = false;   // true solo si el PID respondio con datos utilizables
  float value = 0.0f;   // valor en la unidad indicada por el nombre del campo
};

// Ultima lectura conocida de cada metrica.
struct ObdSnapshot {
  ObdValue rpm;          // 010C, revoluciones por minuto
  ObdValue speed;        // 010D, km/h
  ObdValue coolant;      // 0105, grados Celsius
  ObdValue fuel;         // 012F, porcentaje 0-100
  ObdValue voltage;      // 0142 o ATRV, voltios
  uint32_t updatedAt = 0;
};

// Que datos puede entregar realmente este vehiculo.
// Se determina probando cada PID al arrancar, no solo leyendo el mapa 0100.
struct ObdCapabilities {
  bool rpm = false;
  bool speed = false;
  bool coolant = false;
  bool fuel = false;
  bool voltagePid = false;      // el vehiculo responde 0142
  bool voltageAdapter = false;  // el ELM327 responde ATRV (respaldo)
  String protocol;              // "ISO 9141-2 (A3)", etc.
  String adapter;               // "ELM327 v1.5"
};

class ObdElm327 {
 public:
  // Inicia Bluetooth Classic, conecta y ejecuta la secuencia AT.
  // Devuelve false si algo falla; loop() reintenta solo.
  bool begin();

  // Debe llamarse con frecuencia: mantiene la conexion y hace round-robin
  // entre los PIDs soportados (una consulta por llamada, sin bloquear de mas).
  void loop();

  // Reconexion manual (comando 'r' por Serial).
  bool reconnect();

  // Reenvia la secuencia AT sin desconectar (comando 'i' por Serial).
  bool reinitialize();

  bool isConnected();

  // true si el Bluetooth sigue enlazado pero no hay datos frescos del motor
  // (ignicion apagada o adaptador aun sin inicializar). Sirve para no mostrar
  // datos viejos como si fueran actuales.
  bool engineSilent();

  const ObdSnapshot& snapshot() const { return snapshot_; }
  const ObdCapabilities& capabilities() const { return caps_; }
  String lastError() const { return lastError_; }

  // Imprime por Serial el adaptador, el protocolo y los PIDs soportados.
  void printCapabilities() const;

  // Escanea dispositivos Bluetooth Classic y elige un candidato OBD/ELM.
  // Devuelve true si encontro uno (queda listo para 'r').
  bool scanDevices();

 private:
  enum class Metric : uint8_t { Rpm = 0, Speed, Coolant, Fuel, Voltage };
  static const uint8_t kMetricCount = 5;

  // Candidato Bluetooth encontrado en un escaneo.
  struct Candidate {
    uint8_t address[6];
    String name;
    int score;
  };
  static const uint8_t kMaxCandidates = 8;

  bool beginBluetooth();
  bool connectBluetooth();
  bool findObdDevice();
  bool scanCandidates();
  bool runInquiry(uint32_t durationMs);
  bool tryConnect();
  bool verifyAdapter();
  bool initAdapter();
  bool readCapabilities();
  void probeMetrics();

  bool sendCommand(const String& command, String& response, uint16_t timeoutMs);
  bool queryPid(const String& pid, String& data, uint16_t timeoutMs);
  bool readMetric(Metric metric, uint16_t timeoutMs = OBD_CMD_TIMEOUT_MS);
  bool readVoltagePid();
  bool readVoltageAtRv();

  bool metricEnabled(Metric metric) const;
  const char* metricPid(Metric metric) const;

  // Marca una metrica como recien leida y descarta las que caducaron.
  void markMetricFresh(Metric metric);
  void invalidateStaleMetrics(uint32_t now);
  void resetSnapshot();

  BluetoothSerial bt_;
  bool btStarted_ = false;
  bool initialized_ = false;
  uint8_t obdAddress_[6] = {0};
  bool obdAddressValid_ = false;
  String obdDeviceName_;
  Candidate candidates_[kMaxCandidates];
  uint8_t candidateCount_ = 0;
  ObdSnapshot snapshot_;
  ObdCapabilities caps_;
  String lastError_;
  Metric nextMetric_ = Metric::Rpm;
  uint32_t lastQueryAt_ = 0;
  uint32_t lastReconnectAt_ = 0;
  uint32_t reconnectDelay_ = OBD_RECONNECT_MIN_MS;
  // Momento de la ultima lectura valida de cada metrica (0 = nunca).
  uint32_t lastOkAt_[kMetricCount] = {0};
  // Momento de la ultima lectura valida de cualquier metrica.
  uint32_t lastAnyOkAt_ = 0;
};
