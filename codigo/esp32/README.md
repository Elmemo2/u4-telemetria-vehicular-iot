# ESP32 — EVA3

Proyecto PlatformIO con cuatro entornos:

| Entorno | Uso |
|---|---|
| `stage3` | **Etapa 3 (actual):** JSON real + publicación en AWS IoT Core (MQTT/TLS 8883, X.509) |
| `stage2` | Etapa 2: JSON real desde OBD-II + `capabilities`, validable por Serial |
| `stage1` | Etapa 1: ESP32 ↔ ELM327 por Bluetooth Classic, lecturas reales por Serial |
| `esp32dev` | Firmware heredado de la Unidad 3 (telemetría simulada + MQTT), se conserva como referencia |

## 0.1 Etapa 3 — publicación en AWS IoT Core

Archivos:

- `src/aws_iot.h` / `.cpp`: cliente MQTT/TLS con certificado X.509, reintento
  exponencial (3–30 s) y contadores de publicación.
- `src/main_stage3.cpp`: lectura OBD + JSON + publicación cada 10 s.
- `src/config.h`: endpoint, puerto, clientId, keepalive y buffer MQTT.
- `certs/root-ca.pem`, `certs/device.crt.pem`, `certs/device.key.pem`: se
  incrustan en el binario (`board_build.embed_txtfiles`).

Preparar el certificado (ver `../aws/README.md`, sección 7):

```powershell
python codigo\aws\setup_esp32_thing.py
```

Compilar, subir y ver:

```powershell
& "$env:USERPROFILE\.platformio\penv\Scripts\pio.exe" run -e stage3
& "$env:USERPROFILE\.platformio\penv\Scripts\pio.exe" run -e stage3 -t upload --upload-port COM8
& "$env:USERPROFILE\.platformio\penv\Scripts\pio.exe" device monitor -b 115200 -p COM8
```

Comandos por monitor serie: `j` publicar JSON ahora, `x` publicar vector
sintético, `m` estado MQTT, `t` vector sintético (solo imprime), `p` leer ahora,
`c` capacidades, `w` reiniciar WiFi/MQTT, `r` reconectar Bluetooth,
`i` reiniciar AT, `s` escanear Bluetooth, `?` ayuda.

El JSON se publica en `eva3/telemetry/esp32-eva3-01` con QoS 0 (limitación de
PubSubClient). Si falta WiFi, NTP o certificados, el firmware sigue leyendo el
vehículo e imprimiendo el JSON, pero no publica.

### Memoria: Bluetooth + WiFi + TLS en el mismo ESP32

El ELM327 usa Bluetooth clásico, y ese stack comparte RAM y radio con el WiFi.
Medido en hardware: 162 KB de heap tras conectar WiFi, 77 KB tras arrancar
Bluetooth y ~32 KB tras el handshake TLS. Por eso:

- El certificado **debe ser ECC P-256** (`setup_esp32_thing.py --ecc`): con
  RSA-2048 el handshake no cabe y falla con `MBEDTLS_ERR_SSL_ALLOC_FAILED`.
- `obd_elm327.cpp` libera la memoria de BLE
  (`esp_bt_controller_mem_release(ESP_BT_MODE_BLE)`) e inicializa el controlador
  solo en modo clásico (`cfg.mode = ESP_BT_MODE_CLASSIC_BT`). Esto recupera
  ~40 KB.
- `AWS_IOT_HANDSHAKE_TIMEOUT_S` es 40 s: la coexistencia con Bluetooth hace
  lento el handshake y con 15 s expiraba.
- Queda ~32 KB libre en operación normal. No añadir otro cliente TLS
  simultáneo.

## 0.2 Etapa 2 — JSON real desde OBD-II

Archivos:

- `src/telemetry_json.h` / `.cpp`: convierte la lectura OBD al contrato JSON,
  agrega `capabilities` y calcula el HMAC.
- `src/main_stage2.cpp`: monitor serie que emite el JSON cada 10 s.
- `src/config.h`: `STAGE2_VERSION`.

Compilar, subir y ver:

```powershell
& "$env:USERPROFILE\.platformio\penv\Scripts\pio.exe" run -e stage2
& "$env:USERPROFILE\.platformio\penv\Scripts\pio.exe" run -e stage2 -t upload
& "$env:USERPROFILE\.platformio\penv\Scripts\pio.exe" device monitor -e stage2
```

La Etapa 2 usa WiFi solo para sincronizar la hora (NTP) y que `ts` sea un epoch
válido. No abre MQTT ni TLS. Usa la partición `huge_app.csv` porque WiFi +
mbedTLS no caben en la partición de 1.3 MB. La red debe ser **2.4 GHz**: el
ESP32 no ve las de 5 GHz (`WL_NO_SSID_AVAIL`).

Comandos por monitor serie: `j` emitir JSON ahora, `t` prueba sintética
(comparable con el validador), `p` leer ahora, `c` capacidades, `r` reconectar,
`i` reiniciar AT, `s` escanear Bluetooth, `?` ayuda.

Validar el JSON contra el contrato real (lee la clave de `src/secrets.h`):

```powershell
python codigo\tools\validate_telemetry.py --selftest
python codigo\tools\validate_telemetry.py --file salida_serial.txt
```

## 0.3 Etapa 1 — lecturas OBD-II reales

Archivos:

- `src/obd_elm327.h` / `.cpp`: conexión Bluetooth Classic, secuencia AT, PIDs y reconexión.
- `src/main_stage1.cpp`: monitor serie de la Etapa 1.
- `src/config.h`: nombre/PIN del ELM327 y tiempos.

Compilar, subir y ver:

```powershell
& "$env:USERPROFILE\.platformio\penv\Scripts\pio.exe" run -e stage1
& "$env:USERPROFILE\.platformio\penv\Scripts\pio.exe" run -e stage1 -t upload
& "$env:USERPROFILE\.platformio\penv\Scripts\pio.exe" device monitor -e stage1
```

Requisitos para probar:

- ELM327 conectado al puerto OBD-II y llave en **ON**.
- Bluetooth del teléfono apagado (el ELM327 solo acepta una conexión).
- ESP32 por USB a 115200 baudios.

Comandos por monitor serie: `r` reconectar, `i` reiniciar AT, `c` capacidades,
`p` imprimir ahora, `s` escanear Bluetooth, `?` ayuda.

Salida esperada y criterios de aceptación: ver `../PROGRESO.md` (Etapa 1).

---

## Firmware heredado de la Unidad 3

Firmware PlatformIO para un ESP32 DevKit. No usa sensores físicos: genera
telemetría simulada con `esp_random()`. La placa solo tiene un LED de
encendido, que no se controla; el actuador del sistema es el teléfono.

## 1. Configurar secretos

```bash
cp src/secrets.example.h src/secrets.h
```

Editar `src/secrets.h` con:

- `WIFI_SSID` y `WIFI_PASSWORD` de la red WiFi a la que está conectada la VM.
- `MQTT_HOST`: IP actual de la Raspberry (en el laboratorio actual
  `192.168.0.40`; si cambia la red WiFi, actualizar y recompilar).
- `MQTT_USER` / `MQTT_PASSWORD`: usuario `eva3-esp32` creado en Mosquitto.
- `EVA3_HMAC_KEY`: la misma clave que usa el gateway.

`secrets.h` está ignorado por Git.

## 2. Compilar y subir

```bash
pio run
pio run --target upload
pio device monitor
```

Si `pio` no está en el PATH, usar:

```powershell
& "$env:USERPROFILE\.platformio\penv\Scripts\pio.exe" run
```

## 3. Verificar

En la Raspberry:

```bash
mosquitto_sub -h 127.0.0.1 -u eva3-pi -P '<password>' -t 'eva3/#' -v
```

Debe aparecer un JSON cada 10 segundos en `eva3/telemetry/esp32-eva3-01`.

## 4. Conexión

| Señal | Pin |
|---|---|
| USB serial | 115200 baudios |

El mismo USB se usa para alimentar y para el protocolo serial OTG con el
teléfono. Si el teléfono no entrega corriente suficiente, alimentar el ESP32
por separado.

## 5. Notas

- El timestamp se obtiene por NTP; si no hay internet, el ESP32 no publica
  telemetría (el modo local se puede demostrar con el serial USB).
- El topic de estado usa LWT: `offline` retenido cuando se cae la conexión.
- La telemetría está etiquetada como simulada en `origin` por el gateway.
