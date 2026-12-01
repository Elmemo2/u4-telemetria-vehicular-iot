#include "obd_elm327.h"

#include <cctype>
#include <cstdlib>
#include <cstring>

#include "config.h"
#include "esp_bt.h"

namespace {

// Busca texto sin distinguir mayusculas/minusculas (util para "NO DATA").
bool containsIgnoreCase(const String& text, const char* needle) {
  if (needle == nullptr || needle[0] == '\0') {
    return false;
  }
  String lowerText = text;
  lowerText.toLowerCase();
  String lowerNeedle(needle);
  lowerNeedle.toLowerCase();
  return lowerText.indexOf(lowerNeedle) >= 0;
}

// Deja solo los caracteres hexadecimales. El ELM327 puede responder con
// espacios, saltos de linea, "SEARCHING..." o el eco del comando.
String normalizeHex(const String& input) {
  String output;
  output.reserve(input.length());
  for (size_t i = 0; i < input.length(); ++i) {
    const char c = input[i];
    if (isxdigit(static_cast<unsigned char>(c))) {
      output += static_cast<char>(toupper(static_cast<unsigned char>(c)));
    }
  }
  return output;
}

// Convierte "1AF8" en dos bytes. Devuelve false si no hay suficientes digitos.
bool parseHexBytes(const String& hex, uint8_t* output, size_t count) {
  if (output == nullptr || hex.length() < count * 2) {
    return false;
  }
  for (size_t i = 0; i < count; ++i) {
    const String byteText = hex.substring(i * 2, i * 2 + 2);
    char* end = nullptr;
    const unsigned long value = strtoul(byteText.c_str(), &end, 16);
    if (end == byteText.c_str()) {
      return false;
    }
    output[i] = static_cast<uint8_t>(value & 0xFF);
  }
  return true;
}

// Respuestas que no contienen datos utiles.
// Ojo: "BUS INIT: ...OK" y "SEARCHING..." son informativos y pueden venir
// antes de los datos, por eso NO se tratan como error.
bool isErrorText(const String& text) {
  return text.indexOf('?') >= 0 ||
         containsIgnoreCase(text, "ERROR") ||
         containsIgnoreCase(text, "UNABLE") ||
         containsIgnoreCase(text, "NO DATA") ||
         containsIgnoreCase(text, "STOPPED") ||
         containsIgnoreCase(text, "BUFFER FULL") ||
         containsIgnoreCase(text, "CAN ERROR");
}

String hexByte(uint8_t value) {
  char buffer[3];
  snprintf(buffer, sizeof(buffer), "%02X", value);
  return String(buffer);
}

// Convierte "00:1D:A5:09:1D:D0" (o con guiones) en 6 bytes.
bool parseMac(const char* text, uint8_t* output) {
  if (text == nullptr || output == nullptr) {
    return false;
  }
  int values[6] = {0};
  const int found = sscanf(text, "%x:%x:%x:%x:%x:%x", &values[0], &values[1],
                           &values[2], &values[3], &values[4], &values[5]);
  if (found != 6) {
    const int foundDash = sscanf(text, "%x-%x-%x-%x-%x-%x", &values[0],
                                 &values[1], &values[2], &values[3],
                                 &values[4], &values[5]);
    if (foundDash != 6) {
      return false;
    }
  }
  for (int i = 0; i < 6; ++i) {
    if (values[i] < 0 || values[i] > 0xFF) {
      return false;
    }
    output[i] = static_cast<uint8_t>(values[i]);
  }
  return true;
}

// Puntua el nombre anunciado por un dispositivo Bluetooth.
// 0 = no parece un adaptador OBD.
int scoreDeviceName(const String& raw) {
  String name = raw;
  name.trim();
  name.toUpperCase();
  name.replace(" ", "");
  name.replace("-", "");
  name.replace("_", "");

  if (name == "OBDII") return 100;
  if (name.startsWith("OBD")) return 90;
  if (name.indexOf("ELM") >= 0) return 80;
  if (name.indexOf("VLINK") >= 0 || name.indexOf("VGATE") >= 0) return 70;
  if (name.indexOf("ICAR") >= 0) return 60;
  if (name.indexOf("OBD") >= 0) return 50;
  return 0;
}

// Descarta por clase de dispositivo los que claramente no son un ELM327:
// computadores (1), telefonos (2), audio (4), imagen (6), wearable (7),
// juguetes (8) y salud (9). El ELM327 se anuncia como clase 0 (miscelaneo).
bool isLikelyNonObd(uint32_t cod) {
  const uint32_t majorClass = (cod >> 8) & 0x1F;
  return majorClass == 1 || majorClass == 2 || majorClass == 4 ||
         majorClass == 6 || majorClass == 7 || majorClass == 8 ||
         majorClass == 9;
}

// Traduce la respuesta de ATDPN ("A3", "6", ...) a un nombre legible.
String describeProtocol(const String& raw) {
  String code = raw;
  code.trim();

  bool automatic = false;
  if (code.length() > 0 && (code[0] == 'A' || code[0] == 'a')) {
    automatic = true;
    code = code.substring(1);
  }

  const int number = code.toInt();
  const char* name = "desconocido";
  switch (number) {
    case 0: name = "automatico (sin determinar)"; break;
    case 1: name = "SAE J1850 PWM"; break;
    case 2: name = "SAE J1850 VPW"; break;
    case 3: name = "ISO 9141-2"; break;
    case 4: name = "ISO 14230-4 KWP (5 baud)"; break;
    case 5: name = "ISO 14230-4 KWP (fast)"; break;
    case 6: name = "ISO 15765-4 CAN (11 bit, 500 kbps)"; break;
    case 7: name = "ISO 15765-4 CAN (29 bit, 500 kbps)"; break;
    case 8: name = "ISO 15765-4 CAN (11 bit, 250 kbps)"; break;
    case 9: name = "ISO 15765-4 CAN (29 bit, 250 kbps)"; break;
    case 10: name = "SAE J1939 CAN"; break;
    case 11: name = "USER1 CAN"; break;
    case 12: name = "USER2 CAN"; break;
    default: break;
  }

  String description(name);
  description += " (";
  if (automatic) {
    description += "auto ";
  }
  description += raw;
  description += ")";
  return description;
}

}  // namespace

bool ObdElm327::begin() {
  reconnectDelay_ = OBD_RECONNECT_MIN_MS;
  if (!beginBluetooth()) {
    return false;
  }
  if (!connectBluetooth()) {
    return false;
  }
  return initAdapter();
}

bool ObdElm327::beginBluetooth() {
  if (btStarted_) {
    return true;
  }
  Serial.println("# OBD: iniciando Bluetooth Classic en modo maestro");

  // El framework compila el controlador en modo dual (BTDM), pero el ELM327 usa
  // SPP clasico. Liberar la memoria de BLE antes de inicializar deja varios KB
  // de heap libre, que hacen falta para el handshake TLS de AWS IoT.
  esp_bt_controller_mem_release(ESP_BT_MODE_BLE);

  // Inicializar el controlador solo en modo clasico. BluetoothSerial::begin()
  // detecta que ya esta encendido (btStarted()) y no vuelve a inicializarlo.
  if (esp_bt_controller_get_status() == ESP_BT_CONTROLLER_STATUS_IDLE) {
    esp_bt_controller_config_t cfg = BT_CONTROLLER_INIT_CONFIG_DEFAULT();
    // esp_bt_controller_enable() exige el mismo modo que se uso en init().
    cfg.mode = ESP_BT_MODE_CLASSIC_BT;
    if (esp_bt_controller_init(&cfg) != ESP_OK) {
      lastError_ = "no se pudo inicializar el controlador Bluetooth";
      Serial.println("# OBD: ERROR al inicializar el controlador Bluetooth");
      return false;
    }
  }
  if (esp_bt_controller_get_status() == ESP_BT_CONTROLLER_STATUS_INITED) {
    if (esp_bt_controller_enable(ESP_BT_MODE_CLASSIC_BT) != ESP_OK) {
      lastError_ = "no se pudo habilitar Bluetooth Classic";
      Serial.println("# OBD: ERROR al habilitar Bluetooth Classic");
      return false;
    }
  }

  if (!bt_.begin(OBD_BT_LOCAL_NAME, true)) {
    lastError_ = "no se pudo iniciar Bluetooth Classic";
    Serial.println("# OBD: ERROR al iniciar Bluetooth Classic");
    return false;
  }
  btStarted_ = true;
  delay(300);
  Serial.printf("# OBD: MAC local del ESP32 = %s\n", bt_.getBtAddressString().c_str());

  // Si hay una MAC configurada, conectarse directo a ella: algunos clones
  // dejan de anunciar el nombre despues de emparejarse.
  if (!obdAddressValid_ && strlen(OBD_BT_MAC) > 0) {
    if (parseMac(OBD_BT_MAC, obdAddress_)) {
      obdAddressValid_ = true;
      obdDeviceName_ = "ELM327 (MAC configurada)";
      Serial.printf("# OBD: usando MAC configurada %s\n", OBD_BT_MAC);
    } else {
      Serial.printf("# OBD: OBD_BT_MAC invalida: %s\n", OBD_BT_MAC);
    }
  }
  return true;
}

bool ObdElm327::connectBluetooth() {
  if (!btStarted_) {
    return false;
  }
  if (bt_.connected()) {
    return true;
  }

  // 1. Atajo: probar la ultima direccion conocida (si sigue siendo valida).
  if (obdAddressValid_) {
    Serial.printf(
        "# OBD: probando la ultima direccion [%s]\n",
        BTAddress(obdAddress_).toString().c_str());
    if (tryConnect() && verifyAdapter()) {
      Serial.println("# OBD: Bluetooth conectado");
      return true;
    }
    if (bt_.connected()) {
      bt_.disconnect();
    }
    delay(300);
    obdAddressValid_ = false;
    obdDeviceName_ = "";
  }

  // 2. Escanear y probar candidatos hasta que uno responda como ELM327.
  //    La MAC de este clon cambia entre encendidos, por eso no se fija.
  if (!scanCandidates()) {
    lastError_ = "no se encontro ningun dispositivo Bluetooth";
    return false;
  }

  for (uint8_t i = 0; i < candidateCount_; ++i) {
    memcpy(obdAddress_, candidates_[i].address, sizeof(obdAddress_));
    obdDeviceName_ = candidates_[i].name;
    obdAddressValid_ = true;

    Serial.printf(
        "# OBD: probando %s [%s] sin autenticacion\n",
        obdDeviceName_.c_str(),
        BTAddress(obdAddress_).toString().c_str());
    if (tryConnect() && verifyAdapter()) {
      Serial.println("# OBD: adaptador ELM327 confirmado");
      delay(300);
      while (bt_.available() > 0) {
        bt_.read();
      }
      return true;
    }
    if (bt_.connected()) {
      bt_.disconnect();
    }
    delay(300);
    obdAddressValid_ = false;
  }

  obdAddressValid_ = false;
  lastError_ = "ningun dispositivo respondio como ELM327";
  return false;
}

bool ObdElm327::tryConnect() {
  if (!obdAddressValid_) {
    return false;
  }
  if (bt_.connected()) {
    return true;
  }

  // Este ELM327 no acepta emparejamiento con PIN: abre el canal SPP sin
  // seguridad. Se usa solo este modo, que es el que funciona en el vehiculo.
  Serial.printf(
      "# OBD: conectando a %s [%s] sin autenticacion ...\n",
      obdDeviceName_.c_str(),
      BTAddress(obdAddress_).toString().c_str());
  if (bt_.connect(obdAddress_, 0, ESP_SPP_SEC_NONE, ESP_SPP_ROLE_MASTER)) {
    return true;
  }
  Serial.println("# OBD: fallo sin autenticacion");
  return false;
}

bool ObdElm327::verifyAdapter() {
  // Un ELM327 real responde ATZ con "ELM327 vX.Y". Un telefono o parlante
  // no responde o devuelve otra cosa.
  String response;
  if (!sendCommand("ATZ", response, OBD_INIT_TIMEOUT_MS)) {
    return false;
  }
  return containsIgnoreCase(response, "ELM") ||
         containsIgnoreCase(response, "OBD") ||
         containsIgnoreCase(response, "OK") ||
         containsIgnoreCase(response, "V1.") ||
         containsIgnoreCase(response, "V2.");
}

bool ObdElm327::runInquiry(uint32_t durationMs) {
  bt_.discoverClear();

  // Un inquiry anterior pudo quedar colgado; cancelarlo antes de empezar.
  esp_bt_gap_cancel_discovery();
  delay(100);

  int inqLen = static_cast<int>(durationMs / 1280UL);
  if (inqLen < 1) {
    inqLen = 1;
  }
  if (inqLen > 0x30) {
    inqLen = 0x30;
  }

  Serial.printf(
      "# OBD: escaneando Bluetooth Classic (%d s)...\n",
      (inqLen * 1280) / 1000);

  esp_bt_gap_set_scan_mode(ESP_BT_CONNECTABLE, ESP_BT_GENERAL_DISCOVERABLE);

  esp_err_t err = esp_bt_gap_start_discovery(ESP_BT_INQ_MODE_GENERAL_INQUIRY, inqLen, 0);
  if (err != ESP_OK) {
    Serial.printf("# OBD: inquiry fallo (err=0x%X), reintentando\n", err);
    esp_bt_gap_cancel_discovery();
    delay(300);
    err = esp_bt_gap_start_discovery(ESP_BT_INQ_MODE_GENERAL_INQUIRY, inqLen, 0);
    if (err != ESP_OK) {
      Serial.printf("# OBD: inquiry no disponible (err=0x%X)\n", err);
      return false;
    }
  }

  // Una unidad de inquiry equivale a 1.28 s.
  delay(static_cast<uint32_t>(inqLen) * 1280UL + 200UL);
  esp_bt_gap_cancel_discovery();
  delay(150);
  return true;
}

bool ObdElm327::scanCandidates() {
  candidateCount_ = 0;

  // No se usa BluetoothSerial::discover(): tras una conexion exitosa deja
  // _isRemoteAddressSet en true y se niega a escanear para siempre. Se lanza
  // el inquiry directo con la API ESP-IDF; la libreria igual llena
  // scanResults con su callback GAP.
  if (bt_.connected()) {
    bt_.disconnect();
  }

  if (!runInquiry(12000)) {
    Serial.println("# OBD: el stack Bluetooth no permitio escanear");
    return false;
  }

  BTScanResults* results = bt_.getScanResults();
  if (results == nullptr) {
    Serial.println("# OBD: escaneo sin resultados");
    return false;
  }

  const int count = results->getCount();
  Serial.printf("# OBD: %d dispositivo(s) encontrados\n", count);

  for (int i = 0; i < count && candidateCount_ < kMaxCandidates; ++i) {
    BTAdvertisedDevice* device = results->getDevice(i);
    if (device == nullptr) {
      continue;
    }
    const String name =
        device->haveName() ? String(device->getName().c_str()) : String("(sin nombre)");
    const String address = device->getAddress().toString();
    const int rssi = device->haveRSSI() ? device->getRSSI() : -127;
    const uint32_t cod = device->haveCOD() ? device->getCOD() : 0;
    int score = scoreDeviceName(name);

    // Respaldo: el ELM327 de este proyecto anuncia COD 0x001F00 y a veces
    // no incluye el nombre en la respuesta de inquiry.
    if (score == 0 && cod == OBD_BT_COD) {
      score = 40;
    }

    // Evitar intentar conectar a computadores, telefonos, audio, etc.
    Serial.printf(
        "#   %s  %-22s RSSI=%4d COD=0x%06X%s\n",
        address.c_str(),
        name.c_str(),
        rssi,
        static_cast<unsigned int>(cod),
        score > 0 ? "  <-- OBD" : "");

    if (score == 0 && isLikelyNonObd(cod)) {
      continue;
    }

    Candidate& candidate = candidates_[candidateCount_++];
    memcpy(candidate.address, device->getAddress().getNative(), sizeof(candidate.address));
    candidate.name = name;
    candidate.score = score;
  }

  // Ordenar por puntaje descendente (insercion; son pocos dispositivos).
  for (uint8_t i = 1; i < candidateCount_; ++i) {
    Candidate key = candidates_[i];
    int j = static_cast<int>(i) - 1;
    while (j >= 0 && candidates_[j].score < key.score) {
      candidates_[j + 1] = candidates_[j];
      --j;
    }
    candidates_[j + 1] = key;
  }

  if (candidateCount_ == 0) {
    Serial.println("# OBD: no se encontro ningun dispositivo util");
    Serial.println("# OBD: apaga el Bluetooth del telefono y desconecta la app");
    return false;
  }
  return true;
}

bool ObdElm327::findObdDevice() {
  if (!scanCandidates()) {
    return false;
  }
  memcpy(obdAddress_, candidates_[0].address, sizeof(obdAddress_));
  obdDeviceName_ = candidates_[0].name;
  obdAddressValid_ = true;
  Serial.printf(
      "# OBD: candidato elegido: %s [%s]\n",
      obdDeviceName_.c_str(),
      BTAddress(obdAddress_).toString().c_str());
  return true;
}

bool ObdElm327::initAdapter() {
  initialized_ = false;
  lastError_ = "";

  if (!bt_.connected()) {
    lastError_ = "Bluetooth no conectado";
    return false;
  }

  Serial.println("# OBD: secuencia de inicializacion AT");
  String response;

  // ATZ reinicia el adaptador; su respuesta suele ser "ELM327 v1.5".
  if (!sendCommand("ATZ", response, OBD_INIT_TIMEOUT_MS)) {
    lastError_ = "ATZ sin respuesta";
    Serial.printf("# OBD: ATZ sin respuesta (%s)\n", lastError_.c_str());
    return false;
  }
  Serial.printf("# OBD: ATZ -> %s\n", response.c_str());
  delay(1500);

  const char* commands[] = {"ATE0", "ATL0", "ATS0", "ATH0", "ATSP0"};
  for (size_t i = 0; i < sizeof(commands) / sizeof(commands[0]); ++i) {
    const char* command = commands[i];
    if (!sendCommand(command, response, OBD_CMD_TIMEOUT_MS) || isErrorText(response)) {
      Serial.printf("# OBD: %s fallo (%s)\n", command, response.c_str());
      // ATE0/ATL0/ATS0/ATH0 solo simplifican el formato. ATSP0 es obligatorio.
      if (strcmp(command, "ATSP0") == 0) {
        lastError_ = "ATSP0 fallo";
        return false;
      }
    } else {
      Serial.printf("# OBD: %s -> %s\n", command, response.c_str());
    }
    delay(50);
  }

  caps_ = ObdCapabilities();

  if (sendCommand("ATI", response, OBD_CMD_TIMEOUT_MS) && !isErrorText(response)) {
    caps_.adapter = response;
  }

  // 0100 fuerza la busqueda del protocolo; luego ATDPN dice cual se uso.
  readCapabilities();

  if (sendCommand("ATDPN", response, OBD_CMD_TIMEOUT_MS) && !isErrorText(response)) {
    caps_.protocol = describeProtocol(response);
  }

  probeMetrics();

  const bool vehicleResponded =
      caps_.rpm || caps_.speed || caps_.coolant || caps_.fuel || caps_.voltagePid;
  printCapabilities();

  if (!vehicleResponded) {
    lastError_ = "ningun PID del vehiculo respondio (revisa la ignicion)";
    Serial.println("# OBD: el vehiculo no respondio; se reintentara la inicializacion");
    return false;
  }

  initialized_ = true;
  Serial.println("# OBD: adaptador listo");
  return true;
}

bool ObdElm327::readCapabilities() {
  // Mapas estandar de PIDs soportados: 0100, 0120 y 0140.
  const uint8_t bases[] = {0x00, 0x20, 0x40};
  bool any = false;

  for (size_t i = 0; i < sizeof(bases) / sizeof(bases[0]); ++i) {
    const String pid = String("01") + hexByte(bases[i]);
    String data;
    const uint16_t timeout = (bases[i] == 0x00) ? OBD_SEARCH_TIMEOUT_MS : OBD_CMD_TIMEOUT_MS;
    if (!queryPid(pid, data, timeout)) {
      continue;
    }
    uint8_t bytes[4];
    if (!parseHexBytes(data, bytes, 4)) {
      continue;
    }
    Serial.printf(
        "# OBD: mapa %s = %02X %02X %02X %02X\n",
        pid.c_str(),
        bytes[0],
        bytes[1],
        bytes[2],
        bytes[3]);
    any = true;
  }

  return any;
}

void ObdElm327::probeMetrics() {
  Serial.println("# OBD: probando PIDs del vehiculo");
  caps_.rpm = readMetric(Metric::Rpm, OBD_SEARCH_TIMEOUT_MS);
  caps_.speed = readMetric(Metric::Speed);
  caps_.coolant = readMetric(Metric::Coolant);
  caps_.fuel = readMetric(Metric::Fuel);

  caps_.voltagePid = readVoltagePid();
  if (!caps_.voltagePid) {
    caps_.voltageAdapter = readVoltageAtRv();
  }
}

bool ObdElm327::readMetric(Metric metric, uint16_t timeoutMs) {
  if (metric == Metric::Voltage) {
    if (caps_.voltagePid) {
      return readVoltagePid();
    }
    if (caps_.voltageAdapter) {
      return readVoltageAtRv();
    }
    return readVoltagePid() || readVoltageAtRv();
  }

  const char* pid = metricPid(metric);
  if (pid == nullptr) {
    return false;
  }

  String data;
  if (!queryPid(String(pid), data, timeoutMs)) {
    return false;
  }

  switch (metric) {
    case Metric::Rpm: {
      uint8_t bytes[2];
      if (!parseHexBytes(data, bytes, 2)) {
        return false;
      }
      // Formula SAE J1979: ((A * 256) + B) / 4
      snapshot_.rpm.valid = true;
      snapshot_.rpm.value = ((bytes[0] << 8) | bytes[1]) / 4.0f;
      break;
    }
    case Metric::Speed: {
      uint8_t bytes[1];
      if (!parseHexBytes(data, bytes, 1)) {
        return false;
      }
      // Formula SAE J1979: A km/h
      snapshot_.speed.valid = true;
      snapshot_.speed.value = bytes[0];
      break;
    }
    case Metric::Coolant: {
      uint8_t bytes[1];
      if (!parseHexBytes(data, bytes, 1)) {
        return false;
      }
      // Formula SAE J1979: A - 40 grados Celsius
      snapshot_.coolant.valid = true;
      snapshot_.coolant.value = static_cast<int>(bytes[0]) - 40;
      break;
    }
    case Metric::Fuel: {
      uint8_t bytes[1];
      if (!parseHexBytes(data, bytes, 1)) {
        return false;
      }
      // Formula SAE J1979: A * 100 / 255
      snapshot_.fuel.valid = true;
      snapshot_.fuel.value = bytes[0] * 100.0f / 255.0f;
      break;
    }
    case Metric::Voltage:
      break;  // ya se manejo arriba
  }

  snapshot_.updatedAt = millis();
  markMetricFresh(metric);
  return true;
}

bool ObdElm327::readVoltagePid() {
  String data;
  if (!queryPid("0142", data, OBD_CMD_TIMEOUT_MS)) {
    return false;
  }

  uint8_t bytes[2];
  if (!parseHexBytes(data, bytes, 2)) {
    return false;
  }

  // Formula SAE J1979: ((A * 256) + B) / 1000 voltios
  snapshot_.voltage.valid = true;
  snapshot_.voltage.value = ((bytes[0] << 8) | bytes[1]) / 1000.0f;
  snapshot_.updatedAt = millis();
  markMetricFresh(Metric::Voltage);
  return true;
}

bool ObdElm327::readVoltageAtRv() {
  String response;
  if (!sendCommand("ATRV", response, OBD_CMD_TIMEOUT_MS) || isErrorText(response)) {
    return false;
  }

  // Respuesta tipica: "12.6V". toFloat ignora la letra final.
  const float voltage = response.toFloat();
  if (voltage <= 0.0f || voltage > 30.0f) {
    return false;
  }

  snapshot_.voltage.valid = true;
  snapshot_.voltage.value = voltage;
  snapshot_.updatedAt = millis();
  markMetricFresh(Metric::Voltage);
  return true;
}

bool ObdElm327::sendCommand(const String& command, String& response, uint16_t timeoutMs) {
  response = "";
  if (!bt_.connected()) {
    lastError_ = "Bluetooth desconectado";
    return false;
  }

  // Descartar datos viejos antes de preguntar.
  while (bt_.available() > 0) {
    bt_.read();
  }

  bt_.print(command);
  bt_.print('\r');

  const uint32_t startedAt = millis();
  bool gotPrompt = false;

  while (millis() - startedAt < timeoutMs) {
    if (!bt_.connected()) {
      lastError_ = "Bluetooth desconectado durante " + command;
      return false;
    }

    while (bt_.available() > 0) {
      const int value = bt_.read();
      if (value < 0) {
        break;
      }
      const char c = static_cast<char>(value);
      if (c == '>') {
        gotPrompt = true;
        break;
      }
      if (c != '\r' && c != '\n') {
        response += c;
      }
    }

    if (gotPrompt) {
      break;
    }
    delay(2);
  }

  response.trim();

  // Si ATE0 no se aplico, el ELM327 repite el comando al principio.
  if (response.startsWith(command)) {
    response = response.substring(command.length());
    response.trim();
  }

  if (!gotPrompt) {
    lastError_ = "sin prompt '>' para " + command;
    return false;
  }
  return true;
}

bool ObdElm327::queryPid(const String& pid, String& data, uint16_t timeoutMs) {
  data = "";

  String raw;
  if (!sendCommand(pid, raw, timeoutMs)) {
    return false;
  }

  if (isErrorText(raw)) {
    lastError_ = raw;
    return false;
  }

  const String hex = normalizeHex(raw);
  // Respuesta modo 01: "41" + PID + datos, por ejemplo "410C1AF8".
  const String needle = String("41") + pid.substring(2);
  const int index = hex.indexOf(needle);
  if (index < 0) {
    lastError_ = "respuesta inesperada a " + pid;
    return false;
  }

  data = hex.substring(index + needle.length());
  return data.length() >= 2;
}

void ObdElm327::loop() {
  // Aun no se inicia Bluetooth: intentar con retroceso exponencial.
  if (!btStarted_) {
    if (millis() - lastReconnectAt_ < reconnectDelay_) {
      return;
    }
    lastReconnectAt_ = millis();
    if (begin()) {
      reconnectDelay_ = OBD_RECONNECT_MIN_MS;
    } else {
      reconnectDelay_ = (reconnectDelay_ * 2 > OBD_RECONNECT_MAX_MS)
                            ? OBD_RECONNECT_MAX_MS
                            : reconnectDelay_ * 2;
      Serial.printf("# OBD: reintento en %lu ms\n", static_cast<unsigned long>(reconnectDelay_));
    }
    return;
  }

  // Se perdio la conexion Bluetooth: reconectar.
  if (!bt_.connected()) {
    if (initialized_) {
      Serial.println("# OBD: Bluetooth desconectado; se invalidan las lecturas");
    }
    initialized_ = false;
    resetSnapshot();
    // La MAC de este clon cambia al reencender: no insistir con la vieja.
    obdAddressValid_ = false;
    obdDeviceName_ = "";
    const uint32_t now = millis();
    if (now - lastReconnectAt_ < reconnectDelay_) {
      return;
    }
    lastReconnectAt_ = now;
    Serial.println("# OBD: conexion perdida, reconectando...");
    if (connectBluetooth() && initAdapter()) {
      reconnectDelay_ = OBD_RECONNECT_MIN_MS;
      Serial.println("# OBD: reconectado");
    } else {
      reconnectDelay_ = (reconnectDelay_ * 2 > OBD_RECONNECT_MAX_MS)
                            ? OBD_RECONNECT_MAX_MS
                            : reconnectDelay_ * 2;
      Serial.printf("# OBD: reintento en %lu ms\n", static_cast<unsigned long>(reconnectDelay_));
    }
    return;
  }

  // Conectado pero sin inicializar (por ejemplo, ignicion apagada al arrancar).
  if (!initialized_) {
    const uint32_t now = millis();
    if (now - lastReconnectAt_ < reconnectDelay_) {
      return;
    }
    lastReconnectAt_ = now;
    if (initAdapter()) {
      reconnectDelay_ = OBD_RECONNECT_MIN_MS;
    } else {
      reconnectDelay_ = (reconnectDelay_ * 2 > OBD_RECONNECT_MAX_MS)
                            ? OBD_RECONNECT_MAX_MS
                            : reconnectDelay_ * 2;
      Serial.printf(
          "# OBD: init fallo, reintento en %lu ms\n",
          static_cast<unsigned long>(reconnectDelay_));
    }
    return;
  }

  if (millis() - lastQueryAt_ < OBD_QUERY_GAP_MS) {
    return;
  }

  // Round-robin: una consulta por llamada para no bloquear el resto del firmware.
  for (uint8_t i = 0; i < kMetricCount; ++i) {
    const Metric metric = nextMetric_;
    nextMetric_ = static_cast<Metric>((static_cast<uint8_t>(nextMetric_) + 1) % kMetricCount);
    if (!metricEnabled(metric)) {
      continue;
    }
    const bool ok = readMetric(metric);
    const uint32_t now = millis();
    lastQueryAt_ = now;

    // El motor dejo de responder: los valores viejos pasan a N/D para no
    // mostrar datos congelados como si fueran actuales.
    invalidateStaleMetrics(now);

    // Si ademas lleva mucho tiempo sin responder, reiniciar el enlace por si
    // el stack Bluetooth quedo marcado como conectado sin estarlo.
    if (!ok && lastAnyOkAt_ != 0 && now - lastAnyOkAt_ > OBD_LINK_LOST_MS) {
      Serial.println("# OBD: el motor no responde hace mucho; reinicio del enlace");
      resetSnapshot();
      bt_.disconnect();
      initialized_ = false;
      lastReconnectAt_ = now - reconnectDelay_;  // permitir intento inmediato
    }
    return;
  }
}

bool ObdElm327::reconnect() {
  Serial.println("# OBD: reconexion manual");
  initialized_ = false;
  resetSnapshot();
  if (btStarted_) {
    bt_.disconnect();
  }
  delay(800);
  if (!beginBluetooth()) {
    return false;
  }
  if (!connectBluetooth()) {
    return false;
  }
  return initAdapter();
}

bool ObdElm327::reinitialize() {
  if (!bt_.connected()) {
    return reconnect();
  }
  return initAdapter();
}

bool ObdElm327::isConnected() {
  return btStarted_ && bt_.connected();
}

bool ObdElm327::engineSilent() {
  if (!isConnected()) {
    return false;
  }
  // Conectado pero sin inicializar = el vehiculo no respondio.
  if (!initialized_) {
    return true;
  }
  return lastAnyOkAt_ != 0 && (millis() - lastAnyOkAt_ > OBD_STALE_MS);
}

bool ObdElm327::metricEnabled(Metric metric) const {
  switch (metric) {
    case Metric::Rpm: return caps_.rpm;
    case Metric::Speed: return caps_.speed;
    case Metric::Coolant: return caps_.coolant;
    case Metric::Fuel: return caps_.fuel;
    case Metric::Voltage: return caps_.voltagePid || caps_.voltageAdapter;
  }
  return false;
}

const char* ObdElm327::metricPid(Metric metric) const {
  switch (metric) {
    case Metric::Rpm: return "010C";
    case Metric::Speed: return "010D";
    case Metric::Coolant: return "0105";
    case Metric::Fuel: return "012F";
    case Metric::Voltage: return "0142";
  }
  return nullptr;
}

void ObdElm327::markMetricFresh(Metric metric) {
  const uint32_t now = millis();
  lastOkAt_[static_cast<uint8_t>(metric)] = now;
  lastAnyOkAt_ = now;
}

void ObdElm327::invalidateStaleMetrics(uint32_t now) {
  for (uint8_t i = 0; i < kMetricCount; ++i) {
    if (lastOkAt_[i] == 0 || now - lastOkAt_[i] <= OBD_STALE_MS) {
      continue;
    }
    switch (static_cast<Metric>(i)) {
      case Metric::Rpm: snapshot_.rpm.valid = false; break;
      case Metric::Speed: snapshot_.speed.valid = false; break;
      case Metric::Coolant: snapshot_.coolant.valid = false; break;
      case Metric::Fuel: snapshot_.fuel.valid = false; break;
      case Metric::Voltage: snapshot_.voltage.valid = false; break;
    }
  }
}

void ObdElm327::resetSnapshot() {
  snapshot_ = ObdSnapshot();
  for (uint8_t i = 0; i < kMetricCount; ++i) {
    lastOkAt_[i] = 0;
  }
  lastAnyOkAt_ = 0;
}

bool ObdElm327::scanDevices() {
  if (!btStarted_ && !beginBluetooth()) {
    return false;
  }
  if (bt_.connected()) {
    Serial.println("# OBD: ya hay una conexion activa; no se escanea");
    return false;
  }

  // Forzar un escaneo nuevo y elegir el mejor candidato OBD/ELM.
  obdAddressValid_ = false;
  obdDeviceName_ = "";
  return findObdDevice();
}

void ObdElm327::printCapabilities() const {
  Serial.println();
  Serial.println("# ===== Capacidades del vehiculo =====");
  Serial.printf(
      "# Adaptador : %s\n",
      caps_.adapter.length() > 0 ? caps_.adapter.c_str() : "(sin respuesta)");
  Serial.printf(
      "# Protocolo : %s\n",
      caps_.protocol.length() > 0 ? caps_.protocol.c_str() : "(sin determinar)");
  Serial.printf("# RPM          (010C) : %s\n", caps_.rpm ? "SI" : "NO");
  Serial.printf("# Velocidad    (010D) : %s\n", caps_.speed ? "SI" : "NO");
  Serial.printf("# Refrigerante (0105) : %s\n", caps_.coolant ? "SI" : "NO");
  Serial.printf("# Combustible  (012F) : %s\n", caps_.fuel ? "SI" : "NO");
  Serial.printf("# Voltaje      (0142) : %s\n", caps_.voltagePid ? "SI" : "NO");
  if (!caps_.voltagePid) {
    Serial.printf("# Voltaje de respaldo ATRV : %s\n", caps_.voltageAdapter ? "SI" : "NO");
  }
  Serial.println("# ====================================");
  Serial.println();
}
