#pragma once

#include <Arduino.h>
#include <Preferences.h>

// Buffer circular de telemetría en NVS. Guarda hasta 30 mensajes.
class TelemetryBuffer {
 public:
  void begin();
  bool push(const String& payload);
  String pop();
  size_t size() const;
  bool isEmpty() const;

 private:
  static constexpr uint16_t CAPACITY = 30;
  Preferences prefs;
  uint16_t head = 0;
  uint16_t tail = 0;
  uint16_t count = 0;

  String keyFor(uint16_t index) const;
  void persistIndices();
};
