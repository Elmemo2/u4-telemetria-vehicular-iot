#include "serial_protocol.h"

#include <ArduinoJson.h>

namespace {

constexpr size_t MAX_LINE_LENGTH = 512;

String g_buffer;

uint32_t crc32(const String& data) {
  uint32_t crc = 0xFFFFFFFFu;
  for (size_t index = 0; index < data.length(); ++index) {
    crc ^= static_cast<uint8_t>(data[index]);
    for (int bit = 0; bit < 8; ++bit) {
      const uint32_t mask = 0u - (crc & 1u);
      crc = (crc >> 1) ^ (0xEDB88320u & mask);
    }
  }
  return ~crc;
}

String crcHex(const String& data) {
  uint32_t value = crc32(data);
  char buffer[9];
  snprintf(buffer, sizeof(buffer), "%08X", value);
  return String(buffer);
}

void sendJson(const JsonDocument& document) {
  String output;
  serializeJson(document, output);
  Serial.println(output);
}

void sendError(const String& id, const String& message) {
  JsonDocument response;
  response["id"] = id;
  response["status"] = "ERROR";
  response["message"] = message;
  sendJson(response);
}

void processLine(const String& line) {
  JsonDocument request;
  const DeserializationError error = deserializeJson(request, line);
  if (error) {
    sendError("", "JSON invalido");
    return;
  }

  const String id = request["id"] | "";
  const String command = request["cmd"] | "";
  const int value = request["value"] | 0;
  const String receivedCrc = request["crc"] | "";

  const String canonical = id + "|" + command + "|" + String(value);
  const String expectedCrc = crcHex(canonical);
  if (receivedCrc.length() == 0 || receivedCrc != expectedCrc) {
    sendError(id, "CRC invalido");
    return;
  }

  JsonDocument response;
  response["id"] = id;
  response["ts"] = millis();

  if (command == "PING") {
    response["status"] = "OK";
    response["pong"] = true;
  } else if (command == "GET_STATUS") {
    response["status"] = "OK";
    response["cmd"] = "GET_STATUS";
    response["uptime"] = millis() / 1000;
  } else {
    sendError(id, "Comando desconocido");
    return;
  }

  sendJson(response);
}

}  // namespace

void serialProtocolBegin() {
  g_buffer.reserve(MAX_LINE_LENGTH);
}

void serialProtocolPoll() {
  while (Serial.available() > 0) {
    const char current = static_cast<char>(Serial.read());
    if (current == '\n') {
      const String line = g_buffer;
      g_buffer = "";
      if (line.length() > 0) {
        processLine(line);
      }
    } else if (current != '\r') {
      if (g_buffer.length() < MAX_LINE_LENGTH) {
        g_buffer += current;
      } else {
        g_buffer = "";
        Serial.println("# linea serial demasiado larga; descartada");
      }
    }
  }
}
