#include "buffer.h"

void TelemetryBuffer::begin() {
  prefs.begin("eva3buf", false);
  head = prefs.getUShort("head", 0);
  tail = prefs.getUShort("tail", 0);
  count = prefs.getUShort("count", 0);

  if (head >= CAPACITY || tail >= CAPACITY || count > CAPACITY) {
    head = 0;
    tail = 0;
    count = 0;
    prefs.putUShort("head", head);
    prefs.putUShort("tail", tail);
    prefs.putUShort("count", count);
  }
}

String TelemetryBuffer::keyFor(uint16_t index) const {
  return "q" + String(index);
}

void TelemetryBuffer::persistIndices() {
  prefs.putUShort("head", head);
  prefs.putUShort("tail", tail);
  prefs.putUShort("count", count);
}

bool TelemetryBuffer::push(const String& payload) {
  if (payload.length() == 0 || payload.length() > 1500) {
    return false;
  }

  if (count == CAPACITY) {
    prefs.remove(keyFor(tail).c_str());
    tail = (tail + 1) % CAPACITY;
    count--;
  }

  if (!prefs.putString(keyFor(head).c_str(), payload)) {
    return false;
  }

  head = (head + 1) % CAPACITY;
  count++;
  persistIndices();
  return true;
}

String TelemetryBuffer::pop() {
  if (count == 0) {
    return "";
  }

  const String payload = prefs.getString(keyFor(tail).c_str(), "");
  prefs.remove(keyFor(tail).c_str());
  tail = (tail + 1) % CAPACITY;
  count--;
  persistIndices();
  return payload;
}

size_t TelemetryBuffer::size() const {
  return count;
}

bool TelemetryBuffer::isEmpty() const {
  return count == 0;
}
