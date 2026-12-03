# ESP32 — U4

Firmware PlatformIO del ESP32. Lee el ELM327 por Bluetooth Classic, consulta
PIDs OBD-II reales y publica telemetría en AWS IoT Core por MQTT/TLS.

## Compilar

```powershell
cd codigo\esp32
pio run -e stage3
```

El entorno `stage3` es el que se entrega. Los entornos `stage1` y `stage2` se
conservan para depurar el enlace OBD y el JSON sin AWS.

## Grabar

```powershell
pio run -e stage3 -t upload --upload-port COM8
pio device monitor --port COM8 --baud 115200
```

No se graba automáticamente en ninguna fase de la copia: el comando de carga se
ejecuta a mano cuando el hardware está conectado.

## Configuración

`src/config.h` contiene los valores no secretos:

| Constante | Valor U4 |
|---|---|
| `DEVICE_ID` | `esp32-u4-01` |
| `TOPIC_TELEMETRY` | `u4/telemetry/esp32-u4-01` |
| `TOPIC_COMMANDS` | `u4/commands/esp32-u4-01` (reservado) |
| `TOPIC_ACKS` | `u4/acks/esp32-u4-01` (reservado) |
| `TOPIC_STATUS` | `u4/status/esp32-u4-01` (reservado) |
| `OBD_BT_LOCAL_NAME` | `ESP32-U4` |
| `STAGE3_VERSION` | `1.6.0-u4` |

`src/secrets.h` no se versiona. Se crea a partir de `src/secrets.example.h` y
contiene:

- `WIFI_SSID` / `WIFI_PASSWORD`
- `MQTT_HOST`, `MQTT_PORT`, `MQTT_USER`, `MQTT_PASSWORD` (solo si se usa el
  broker local de laboratorio)
- `U4_HMAC_KEY`: clave HMAC-SHA256 de la Unidad 4. No se escribe en documentos
  ni se commitea.

## Certificados

El firmware incrusta los PEM con `board_build.embed_txtfiles`:

| Archivo | Uso |
|---|---|
| `certs/root-ca.pem` | Amazon Root CA 1 |
| `certs/device.crt.pem` | certificado del thing `esp32-u4-01` |
| `certs/device.key.pem` | clave privada ECC P-256 |

Se generan con `python codigo\aws\setup_esp32_thing.py --ecc`. En la copia local
ya están los certificados reales de U4: el dispositivo tiene `CN=esp32-u4-01` y
clave ECC P-256, y la CA es la Amazon Root CA 1. `certs/` está ignorado por Git;
las claves privadas no se versionan ni se comparten.

## Contrato del JSON

Cada mensaje publicado en `u4/telemetry/esp32-u4-01` tiene:

```json
{
  "deviceId": "esp32-u4-01",
  "ts": 1796092810627,
  "seq": 1,
  "rpm": 1850,
  "speed": 62,
  "temperature": 87,
  "voltage": 13.8,
  "fuel": 0,
  "vehicleStatus": "CONECTADO",
  "engineStatus": "NORMAL",
  "capabilities": {
    "rpm": true,
    "speed": true,
    "temperature": true,
    "voltage": true,
    "fuel": false
  },
  "hmac": "..."
}
```

Los campos numéricos siempre viajan. Si un PID no está soportado, el valor va
en `0` y `capabilities.<campo>` va en `false`; la app muestra `N/D` y nunca un
`0` como dato real.

La cadena canónica de la HMAC es:

```
deviceId|ts|seq|rpm|speed|temperature|voltage(1 decimal)|fuel
```

`capabilities` no entra en la firma.

## Comandos por monitor serie

El harness de `stage3` acepta:

| Tecla | Acción |
|---|---|
| `j` | inicia el escaneo Bluetooth |
| `t` | imprime un JSON sintético |
| `x` | publica el JSON sintético en AWS |
| `m` | muestra el estado MQTT |
| `p` | publica la telemetría actual |
| `c` | muestra la configuración |
| `w` | reconecta WiFi |
| `r` | reinicia el enlace OBD |
| `i` | muestra información del dispositivo |
| `s` | muestra estadísticas |
| `?` | ayuda |

## Verificación

```powershell
python codigo\tools\validate_telemetry.py --selftest
python codigo\tools\validate_telemetry.py --file salida_serial.txt
```

El validador lee `U4_HMAC_KEY` de `src/secrets.h` o de la variable de entorno
`U4_HMAC_KEY`.

## Notas de hardware

- El ELM327 solo responde con el vehículo encendido; con el auto apagado el
  escaneo puede devolver `0 dispositivo(s) encontrados`.
- El ESP32 solo usa WiFi 2.4 GHz.
- Bluetooth Classic y WiFi comparten radio: el handshake TLS puede tardar; el
  timeout es de 40 s.
- El certificado debe ser ECC P-256; RSA-2048 no cabe en RAM con Bluetooth
  Classic activo.
