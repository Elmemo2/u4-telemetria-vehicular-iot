#include <Arduino.h>
#include <math.h>

#include "config.h"
#include "obd_elm327.h"

// -----------------------------------------------------------------------------
// Etapa 1: ESP32 <-> ELM327 por Bluetooth Classic.
// No publica en WiFi/MQTT todavia: solo muestra las lecturas por el monitor
// serie para validar el enlace y los PIDs reales del Daihatsu Terios 2007.
// -----------------------------------------------------------------------------

ObdElm327 obd;
uint32_t lastPrintAt = 0;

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

  // Linea compacta para copiar al informe o reutilizar en la Etapa 2.
  Serial.printf(
      "DATA rpm=%s speed=%s coolant=%s fuel=%s voltage=%s\n",
      formatInt(s.rpm).c_str(),
      formatInt(s.speed).c_str(),
      formatInt(s.coolant).c_str(),
      formatInt(s.fuel).c_str(),
      formatFloat(s.voltage, 1).c_str());
}

void handleSerialCommands() {
  while (Serial.available() > 0) {
    const char c = static_cast<char>(Serial.read());
    switch (c) {
      case 'r':
      case 'R':
        obd.reconnect();
        break;
      case 'i':
      case 'I':
        obd.reinitialize();
        break;
      case 'c':
      case 'C':
        obd.printCapabilities();
        break;
      case 'p':
      case 'P':
        printSnapshot();
        break;
      case 's':
      case 'S':
        obd.scanDevices();
        break;
      case '?':
        Serial.println(
            "# Comandos: r=reconectar  i=reiniciar AT  c=capacidades  "
            "p=leer ahora  s=escanear Bluetooth");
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
  Serial.println("# EVA3 - Etapa 1: ESP32 <-> ELM327 Bluetooth");
  Serial.printf("# Firmware: %s\n", STAGE1_VERSION);
  Serial.println("# El ELM327 debe estar encendido, con la ignicion");
  Serial.println("# en ON y SIN conectado a otro dispositivo (telefono).");
  Serial.println("# =============================================");

  if (!obd.begin()) {
    Serial.printf("# OBD: no se pudo iniciar (%s)\n", obd.lastError().c_str());
    Serial.println("# OBD: se reintentara automaticamente.");
  }
}

void loop() {
  obd.loop();
  handleSerialCommands();

  if (millis() - lastPrintAt >= 2000) {
    lastPrintAt = millis();
    printSnapshot();
  }

  delay(5);
}
