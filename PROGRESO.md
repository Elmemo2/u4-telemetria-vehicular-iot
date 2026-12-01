# PROGRESO — Unidad 4 (TI3042) · ESP32 + ELM327 + AWS IoT Core

> Bitácora del proyecto. Se actualiza al cerrar cada etapa.
> Ruta del código: `UNIDAD 4/codigo APK y extras/`

---

## ETAPA 0 — Reconocimiento

**Estado:** COMPLETADA (2026-11-30). Sin cambios de código.
**Siguiente:** esperando decisiones del estudiante (ver §0.7).

### 0.1 Cómo funciona hoy el sistema (Unidad 3)

```
Datos simulados (esp_random)
        │
      ESP32 ── USB OTG ── App Android (pantalla Serial)
        │ MQTT local 1883 (Mosquitto en VM/Raspberry)
        ▼
   Gateway Python (VM)
        ├── boto3 ──────► DynamoDB  eva3_telemetry
        └── MQTT TLS 8883 ► AWS IoT Core  eva3/telemetry/...
                                 ▲
   App Android ── HTTP+JWT ──► API Flask (VM) ── boto3 ──► DynamoDB
```

- La app **no lee IoT Core ni DynamoDB**: lee una **API Flask** por HTTP.
- El **gateway** (Python) es quien escribe DynamoDB y quien republica en IoT Core.
- No existe regla IoT Core → DynamoDB; se evitó a propósito por las restricciones de AWS Academy (sin roles IAM).

### 0.2 App Android (no modificar salvo autorización)

- Kotlin + Jetpack Compose + Retrofit + Gson + SQLite.
- URL base configurable en la app; por defecto `http://192.168.0.40:5000/` (JWT en `SessionStore`).
- Sondeo cada **10 s**:
  - `GET /api/vehicle/status` → un objeto `VehicleData`.
  - `GET /api/vehicle/history?limit=50` → lista `VehicleHistory`.
- Alertas locales (`AlertManager`): **temperatura > 90 °C** y **combustible < 20 %**, con enfriamiento de **60 s**, notificación + vibración. Botones de demo fuerzan 95 °C / 15 %.
- Protocolo serial OTG ya implementado: línea JSON `{"id","cmd","value","crc"}` con CRC32 de `"id|cmd|value"`; el ESP32 responde JSON. Comandos: `PING`, `GET_STATUS`.
- La app **ignora campos JSON desconocidos** (Gson), pero **no tiene UI** para mostrar PIDs soportados/no soportados.

### 0.3 Esquema JSON exacto (contrato de la Unidad 3)

Lo que el ESP32 publica en `eva3/telemetry/esp32-eva3-01`:

```json
{
  "deviceId": "esp32-eva3-01",
  "ts": 1764500000000,
  "seq": 1,
  "rpm": 1850,
  "speed": 62,
  "temperature": 87,
  "voltage": 13.8,
  "fuel": 72,
  "vehicleStatus": "CONNECTED",
  "engineStatus": "NORMAL",
  "hmac": "<sha256-hex>"
}
```

Reglas que valida el backend (`raspberry-api/models.py`):

| Campo | Tipo | Rango / regla |
|---|---|---|
| `deviceId` | string | no vacío; debe coincidir con el topic |
| `ts` | int | epoch **ms**; ±5 min respecto al servidor |
| `seq` | int | 1 … 4294967295 (anti-replay) |
| `rpm` | int | 0 … 10000 |
| `speed` | int | 0 … 300 |
| `temperature` | int | −40 … 150 |
| `voltage` | float | 0 … 30 (se publica con 1 decimal) |
| `fuel` | int | 0 … 100 |
| `vehicleStatus` | string | por defecto `CONNECTED` |
| `engineStatus` | string | por defecto `NORMAL` |
| `hmac` | string | HMAC-SHA256 hex de la cadena canónica |

Cadena canónica firmada (exacta):

```
deviceId|ts|seq|rpm|speed|temperature|voltage(1 decimal)|fuel
```

Al guardar en DynamoDB el gateway **añade**: `hmacValid: true`, `origin: "esp32"`, `receivedAt` (ms). La app no usa esos tres campos.
La API traduce `ts` → `timestamp` y añade `source` y `offline`.

### 0.4 MQTT / AWS IoT Core

| Dato | Valor |
|---|---|
| Endpoint | `<ENDPOINT_IOT>` |
| Puerto | 8883, TLS 1.2, certificado X.509 |
| Región | `us-east-1` |
| Cuenta | `<ID_CUENTA>` (AWS Academy, credenciales temporales) |
| Topic telemetría | `eva3/telemetry/esp32-eva3-01` |
| Topic comandos | `eva3/commands/esp32-eva3-01` |
| Topic ACK | `eva3/acks/esp32-eva3-01` |
| Topic estado (LWT) | `eva3/status/esp32-eva3-01` (`online`/`offline` retenido) |
| Thing/cert existente | `RASPBERRYpi` |
| Política existente | `EVA3-Pi-Policy` → clientId `eva3-pi-*`, topics `eva3/*` |
| Tabla DynamoDB | `eva3_telemetry` (PK `deviceId` String, SK `ts` Number) |

> El ESP32 necesitará **su propio Thing, certificado y política** (clientId `esp32-eva3-01`), no reutilizar el de la Raspberry.

### 0.5 Gaps detectados (importante)

1. **La app depende de la API Flask.** Si se elimina la Raspbian completa, la app deja de ver datos. "IoT Core → DynamoDB → app" **no existe hoy**: hay que decidir dónde vive la API.
2. **Nadie escribe DynamoDB sin el gateway.** No hay regla IoT. Una regla IoT → DynamoDB exige un **rol IAM**, que AWS Academy puede no permitir.
3. **El HMAC solo lo valida el gateway Python.** Si el ESP32 publica directo a IoT Core, la firma viaja pero nadie la comprueba (haría falta regla + Lambda o un puente).
4. **PIDs no soportados:** si el auto no entrega `012F` (combustible) y enviamos `0`, la app dispararía "combustible bajo" permanentemente. Hay que definir qué enviar y si se toca la app.
5. **La disponibilidad de PIDs no se muestra en la app.** Hoy solo podría mostrarse por Serial; para verlo en la app hay que modificarla.
6. **BT Classic + WiFi + TLS** comparten radio y RAM: requiere partición con app grande (~3 MB) y diseño cuidadoso (se abordará en Etapa 3).

### 0.6 Evidencias que hay que ir guardando para el informe

| Indicador rúbrica | Evidencia a capturar |
|---|---|
| 4.1.1.1 Selección del microcontrolador | Tabla comparativa ESP32 vs Arduino UNO+HC-05 vs ESP32-S3 (BT Classic, WiFi, RAM, flash, costo) |
| 4.1.1.2 Integración de sensores | PIDs OBD-II usados, capturas de respuestas `010C`, `010D`, `0105`, `012F`, `0142`/`ATRV` |
| 4.1.1.3 Integración de actuadores | El teléfono como actuador (notificación/vibración); justificar ausencia de actuador físico |
| 4.1.1.4 Esquema de conexión | Diagrama auto → OBD-II → ELM327 → BT → ESP32 → WiFi → AWS; alimentación 12 V→5 V, masa y fusible |
| 4.1.1.5 Pruebas y validación | Tabla de lecturas reales, casos `NO DATA`/`?`/timeout, tiempos de respuesta |
| 4.1.2.6 Selección de antenas | Antena PCB 2,4 GHz; BT Classic 2.1+EDR y WiFi 802.11 b/g/n; alcance y coexistencia |
| 4.1.2.7 Integración de dispositivos | Emparejamiento, MAC/nombre, PIN, secuencia AT |
| 4.1.2.8 Configuración y programación | Fragmentos de código, init AT, MQTT+TLS, reconexión |
| 4.1.2.9 Seguridad | TLS 1.2, X.509, política de mínimo privilegio, `secrets.h`, límites del PIN del ELM327 |
| 4.1.3.10–15 Entornos / factibilidad / OT / limitaciones / pruebas / recomendaciones | 3 entornos (taller, flota, aseguradora), SAE J1979, ISO 15765, ISO 27001, ISO 21434, análisis costo |
| 4.1.4.16–19 App | Requisitos, capturas de pantallas, integración hardware, pruebas, escalabilidad |
| Video | Enlace ≤ 10 min con demo real |

Capturas/logs concretos a acumular: monitor serie del ESP32, MQTT test client de AWS recibiendo, ítems en DynamoDB, pantalla de la app en vivo, notificación/vibración, prueba de corte de BT/WiFi con reconexión y latencias.

### 0.7 Decisiones tomadas (2026-11-30)

| Tema | Decisión |
|---|---|
| Arquitectura | **Todo serverless:** IoT Core → regla → DynamoDB; Lambda + API Gateway reemplazan Flask. **Sujeto a verificación de permisos de AWS Academy.** |
| Fallback | Si Lambda/API Gateway están bloqueados: regla IoT + API Flask en PC. Si la regla también está bloqueada: puente Python en PC + API Flask. |
| Endpoints | Conservar las mismas rutas y el mismo JSON; en la app solo cambia la URL base. |
| PIDs no soportados | Agregar campo `capabilities` al JSON y mostrarlo en la app (cambio de app autorizado solo para esto). |
| Placa | **ESP32-WROOM-32 DevKit** (Bluetooth Classic). |
| Entorno | **PlatformIO**, reutilizando `esp32/`. |
| deviceId | Mantener `esp32-eva3-01` y los topics actuales (salvo objeción). |

#### Consecuencias de la decisión serverless (a resolver en Etapa 3/4)

- La app necesitará un **cambio mínimo**: modelo `VehicleData` + indicador visual de PIDs no disponibles + `AlertManager` debe ignorar métricas no soportadas (si no, `fuel = 0` dispara una alerta falsa). Se mostrará el diff antes de tocar nada.
- La Lambda debe replicar exactamente: `/api/health`, `/api/login`, `/api/register`, `/api/vehicle/status`, `/api/vehicle/history`, `/api/commands`, `/api/commands/{id}`, JWT Bearer y los mismos JSON.
- **Usuarios:** Flask usaba RDS MySQL con fallback SQLite. Lambda no tiene disco persistente. Hay que decidir: mover usuarios a DynamoDB (`u4_users`) o conectar Lambda a RDS por VPC. Se resolverá tras la verificación.
- El campo `capabilities` debe viajar: ESP32 → IoT Core → DynamoDB → API → app.
- Si se usa una regla IoT directa a DynamoDB, el ítem no tendrá `hmacValid`, `origin` ni `receivedAt` salvo que se agreguen en el propio JSON o con una Lambda. La app no los usa, pero cambia el ítem respecto de la U3.

### 0.8 Permisos de AWS Academy — CONFIRMADO POR DOCUMENTACIÓN

El Learner Lab documenta explícitamente que estos servicios **pueden asumir `LabRole`**:

- Amazon API Gateway
- AWS IoT Core
- AWS Lambda (recomienda asociar `LabRole` a cada función)
- Amazon DynamoDB
- Amazon CloudWatch (para logs de Lambda)

Restricciones relevantes:

- **IAM muy limitado:** no se pueden crear usuarios, grupos ni roles (salvo roles vinculados a servicios). Hay que usar **`LabRole`** para todo.
- Regiones permitidas: **us-east-1** y **us-west-2** (seguimos en `us-east-1`).
- **CloudShell** viene con credenciales y `boto3` preconfigurados.
- Límite: 10 ejecuciones simultáneas de Lambda.
- El presupuesto del lab está en **$34,9 de $50**; evitar dejar recursos caros encendidos.

**Conclusión:** el plan serverless es viable con `LabRole`. Queda solo una prueba de humo en la Etapa 3 (crear la regla IoT real y verificar que escribe en DynamoDB); no bloquea la Etapa 1.

Guía de comprobación runtime (opcional): `docs/VERIFICAR_AWS_ACADEMY.md`.

### 0.9 Hardware confirmado

| Elemento | Dato |
|---|---|
| Vehículo | **Daihatsu Terios 2007** |
| Adaptador | **ELM327 Mini v1.5** (azul, "Supports all OBDII protocols") — Bluetooth Classic SPP |
| Microcontrolador | **ESP32-WROOM-32 DevKit** |
| Alimentación | **USB** (5 V) |
| Entorno | **PlatformIO** |

Notas técnicas del Terios 2007:

- Es de la era pre-CAN en muchos mercados: probablemente **ISO 9141-2** o **KWP2000 (ISO 14230-4)**. `ATSP0` (auto) debe detectarlo; confirmaremos con `ATDPN`.
- Es esperable que **`012F` (nivel de combustible) no esté soportado**. También puede faltar `0142`; el voltaje se obtendrá con `ATRV`.
- Por eso el campo `capabilities` es importante: la app debe distinguir “no soportado” de “valor 0”.
- El ELM327 Mini suele tener PIN **1234** o **0000**; se probarán ambos.
- El ESP32 por USB permite ver el monitor serie; para la demo en el auto hará falta un cargador USB de 5 V o power bank.

### 0.10 Datos aún faltantes

- **ELM327:** nombre Bluetooth visible al emparejar (suele ser `OBDII`, `V-LINK` o `ELM327`) y/o MAC. Se puede descubrir desde el ESP32 en la Etapa 1.
- **Usuarios:** decidir si Lambda usa una tabla DynamoDB nueva (`u4_users`) o si se intenta RDS por VPC. Propuesta: DynamoDB + registro desde la app.
- **AWS:** confirmación runtime de la regla IoT (Etapa 3).

### 0.11 Cierre de la etapa

- [x] Confirmar placa, auto, adaptador y alimentación.
- [x] Confirmar que AWS Academy permite `LabRole` en IoT/Lambda/API Gateway/DynamoDB.
- [x] Aprobación del estudiante para iniciar la Etapa 1 (2026-11-30).

---

## ETAPA 1 — ESP32 ↔ ELM327 por Bluetooth Classic

**Estado:** implementada y compila (`pio run -e stage1` y `-e esp32dev` OK).
**Pendiente:** prueba real en el Daihatsu Terios 2007.
**Sin cambios en la app Android.**

### 1.1 Archivos creados/modificados

| Archivo | Cambio |
|---|---|
| `esp32/src/obd_elm327.h` | Interfaz del módulo OBD-II |
| `esp32/src/obd_elm327.cpp` | Bluetooth Classic, AT, PIDs, reconexión |
| `esp32/src/main_stage1.cpp` | Monitor serie de la Etapa 1 |
| `esp32/src/config.h` | Constantes OBD y nombres/PIN Bluetooth |
| `esp32/platformio.ini` | Entorno `stage1` aislado |

El firmware de la Unidad 3 (`main.cpp`, `telemetry.cpp`, `buffer.cpp`,
`serial_protocol.cpp`) **no se modificó**. El entorno `stage1` los excluye.

### 1.2 Qué hace el firmware de la Etapa 1

1. Inicia Bluetooth Classic en modo **maestro** con nombre local `ESP32-EVA3`.
2. **Escanea** Bluetooth Classic, lista los dispositivos con nombre/MAC/RSSI y
   los ordena (nombre OBD/ELM, luego COD `0x001F00`). Descarta computadores,
   teléfonos y audio por clase de dispositivo, se conecta **sin autenticación**
   (único modo que acepta este clon) y confirma con `ATZ` que responda `ELM327`.
   La MAC no se fija porque este clon la cambia entre encendidos.
3. Secuencia AT: `ATZ`, `ATE0`, `ATL0`, `ATS0`, `ATH0`, `ATSP0`.
4. Identifica adaptador (`ATI`) y protocolo (`ATDPN`, tras forzar la búsqueda con `0100`).
5. Lee los mapas de PIDs soportados `0100`, `0120`, `0140` (diagnóstico).
6. **Prueba uno por uno** los PIDs reales: `010C`, `010D`, `0105`, `012F`, `0142`.
7. Si `0142` no existe, usa `ATRV` como respaldo de voltaje.
8. Consulta en round-robin (100 ms entre consultas) y muestra todo cada 2 s.
9. Reconexión automática con retroceso exponencial de 3 s a 30 s.
10. Comandos por monitor serie: `r` reconectar, `i` reiniciar AT, `c` capacidades,
    `p` imprimir ahora, `s` escanear Bluetooth, `?` ayuda.

**Regla clave:** si un PID no está soportado o no responde, se muestra `N/D`.
Nunca se envía `0` como si fuera un dato real (evita la alerta falsa de
combustible bajo).

### 1.3 Fórmulas SAE J1979 implementadas

| PID | Métrica | Fórmula | Unidad |
|---|---|---|---|
| `010C` | RPM | `((A×256)+B)/4` | r/min |
| `010D` | Velocidad | `A` | km/h |
| `0105` | Refrigerante | `A−40` | °C |
| `012F` | Combustible | `A×100/255` | % |
| `0142` | Voltaje | `((A×256)+B)/1000` | V |
| `ATRV` | Voltaje (respaldo) | texto, ej. `12.6V` | V |

### 1.4 Compilar y subir

```powershell
cd "UNIDAD 4\codigo APK y extras\esp32"
& "$env:USERPROFILE\.platformio\penv\Scripts\pio.exe" run -e stage1
& "$env:USERPROFILE\.platformio\penv\Scripts\pio.exe" run -e stage1 -t upload
& "$env:USERPROFILE\.platformio\penv\Scripts\pio.exe" device monitor -e stage1
```

Evidencia de compilación:

- `stage1`: SUCCESS — RAM 12,2 %, flash 83,9 % de 1.310.720 B.
- `esp32dev`: SUCCESS — RAM 13,8 %, flash 59,4 %.

> Flash al 83,9 % en la partición por defecto. En la Etapa 3 (WiFi + TLS +
> Bluetooth) habrá que usar una partición de app grande (`huge_app.csv`).

### 1.5 Prueba en el vehículo (la hace el estudiante)

Preparación:

1. Conectar el ELM327 al puerto OBD-II del Terios.
2. Poner la llave en **ON** (tablero encendido). Para leer RPM y voltaje con
   valores reales, encender el motor.
3. **Desconectar el ELM327 del teléfono** y apagar el Bluetooth del teléfono:
   el ELM327 solo admite una conexión a la vez.
4. Alimentar el ESP32 por USB y abrir el monitor serie a 115200.

Salida esperada al arrancar:

```
# OBD: iniciando Bluetooth Classic en modo maestro
# OBD: escaneando Bluetooth Classic (12 s)...
#   00:1d:a5:09:1d:d0  OBDII   RSSI= -76 COD=0x001F00  <-- OBD
# OBD: candidato elegido: OBDII [00:1d:a5:09:1d:d0]
# OBD: conectando a OBDII [...] con PIN 1234 ...
# OBD: Bluetooth conectado
# OBD: ATZ -> ELM327 v1.5
# OBD: ATE0 -> OK
...
# OBD: ATI -> ELM327 v1.5
# OBD: mapa 0100 = ...
# OBD: mapa 0120 = ...
# OBD: ATDPN -> A6
# ===== Capacidades del vehiculo =====
# Adaptador : ELM327 v1.5
# Protocolo : ISO 15765-4 CAN (11 bit, 500 kbps) (auto A6)
# RPM          (010C) : SI
# Velocidad    (010D) : SI
# Refrigerante (0105) : SI
# Combustible  (012F) : NO
# Voltaje      (0142) : SI
# ====================================
```

Y luego, cada 2 segundos:

```
# ---------------- Lecturas OBD-II ----------------
# Bluetooth    : conectado
# RPM          : 850 rpm
# Velocidad    : 0 km/h
# Refrigerante : 82 C
# Combustible  : 64 %
# Voltaje      : 12.6 V
DATA rpm=850 speed=0 coolant=82 fuel=64 voltage=12.6
```

Pruebas adicionales:

- **Ignición apagada al arrancar:** debe reintentar cada 3-30 s y comenzar a
  leer al encender la llave.
- **Cortar el Bluetooth** (apagar el ELM327 o alejarlo): debe reconectar solo.
- **Acelerar:** RPM y velocidad deben cambiar de forma coherente.
- **Calentar el motor:** refrigerante debe subir gradualmente.
- **`s`:** lista dispositivos cercanos con nombre, MAC y RSSI.

### 1.5.1 Resultado de la prueba real (2026-11-30)

Prueba en el Daihatsu Terios 2007 con ELM327 Mini v1.5 (`OBDII`,
MAC `00:1D:A5:09:1D:D0`), motor encendido:

| Dato | Resultado |
|---|---|
| Bluetooth Classic | Conectado por MAC (los PIN 1234/0000/6789 fallaron; funcionó **sin autenticación**) |
| Adaptador | `ELM327 v1.5` |
| Protocolo | `ISO 15765-4 CAN (11 bit, 500 kbps)`, auto `A6` |
| `010C` RPM | **SI** — 700-730 rpm en ralentí, 4197 rpm al acelerar |
| `010D` Velocidad | **SI** — 0 km/h con el auto detenido |
| `0105` Refrigerante | **SI** — 83-85 °C |
| `012F` Combustible | **NO** — el Terios no lo soporta (queda `N/D`) |
| `0142` Voltaje | **SI** — 12.6 V con contacto, 13.6-14.0 V con motor andando |

**Fallo detectado:** al apagar el motor, el Bluetooth seguía enlazado (el módulo
del ELM327 se alimenta del pin 16 permanente), las consultas fallaban y el
firmware **conservaba el último valor válido** (`rpm=1062` congelado) porque
nunca invalidaba una métrica al fallar.

**Corrección aplicada:** cada métrica guarda su marca de tiempo; si no se
refresca en `OBD_STALE_MS` (4 s) pasa a `N/D`. Si el motor no responde durante
`OBD_LINK_LOST_MS` (60 s), se reinicia el enlace Bluetooth. La pantalla ahora
distingue `conectado`, `conectado (motor sin respuesta)` y `desconectado`.

**Segunda prueba (misma fecha):** con contacto y motor apagado conectó y leyó
`rpm=0`, refrigerante y voltaje; al encender el motor aparecieron RPM reales; al
quitar el contacto los valores pasaron a `N/D` en ~4 s y, al volver a dar
contacto sin encender, se recuperaron solos **sin reiniciar el ESP32**. Se
observó una lectura transitoria de `6.3 V` durante el corte de contacto
(medición del propio ECU al apagarse); en la siguiente muestra ya era `N/D`.
No dispara ninguna alerta porque la app no alerta por voltaje.

**Identificación del adaptador:** la MAC cambia entre encendidos, por eso no se
fija. Se ordena por nombre (`OBDII`) y por COD `0x001F00`, se descartan
computadores/teléfonos y se confirma cada candidato con `ATZ` (debe responder
`ELM327`).

### 1.5.2 Pérdida total del Bluetooth (desenchufar el ELM327)

**Fallo detectado:** al desenchufar el ELM327 del puerto OBD, el enlace caía y
los datos pasaban a `N/D`, pero el ESP32 ya no podía volver a escanear:
`# OBD: el stack Bluetooth no permitio escanear` en cada intento, incluso con
`r`. Causa en `BluetoothSerial::discover()`:

```cpp
if (timeoutMs < MIN_INQ_TIME || timeoutMs > MAX_INQ_TIME ||
    strlen(_remote_name) || _isRemoteAddressSet)
    return nullptr;
```

`_isRemoteAddressSet` se pone en `true` al conectar y **solo se limpia si la
conexión falla**. Tras una conexión exitosa y su posterior caída queda en `true`
para siempre, así que `discover()` se niega a escanear hasta reiniciar el ESP32.
`end()`/`begin()` tampoco lo limpian.

**Corrección aplicada:** `runInquiry()` lanza el inquiry directamente con
`esp_bt_gap_start_discovery()` (API ESP-IDF), sin ese candado, y lee los
resultados con `bt_.getScanResults()`. Así se puede reescanear y reconectar
indefinidamente sin reiniciar.

**Verificado:** se desenchufó el ELM327, los datos pasaron a `N/D`, el ESP32
siguió escaneando y al reenchufarlo reconectó solo (`adaptador ELM327
confirmado` → `ATZ -> ELM327 v1.5` → `reconectado`) sin reiniciar.

**Ajuste posterior:** se eliminaron los intentos con PIN 1234/0000/6789 porque
este clon solo abre SPP sin autenticación; insistir con PIN hacía perder tiempo
(y probaba dispositivos equivocados, como un parlante `G7`). Ahora se descartan
por clase de dispositivo los equipos/audio/teléfonos y solo se usa SPP sin
autenticación.

### 1.6 Criterios de aceptación de la Etapa 1

- [x] Conecta por Bluetooth Classic con el nombre `OBDII`.
- [x] La secuencia AT termina en `OK`.
- [x] `ATDPN` identifica el protocolo del Terios.
- [x] Al menos RPM, velocidad y refrigerante entregan valores reales.
- [x] Los PIDs no soportados muestran `N/D`, no un cero.
- [x] Al perder Bluetooth, reconecta sin reiniciar el ESP32.
- [x] La salida `DATA ...` es estable y se puede copiar al informe.

### 1.7 Notas y pendientes de la etapa

- [x] Confirmar en el auto el protocolo real y qué PIDs soporta: CAN 500 kbps;
  sin `012F`; con `0142`.
- [x] Verificar que al apagar el motor los valores pasan a `N/D` en ~4 s y que
  al volver a encender se recuperan solos.
- [x] Confirmar que el COD `0x001F00` se mantiene entre encendidos del ELM327
  (la MAC cambia; el nombre `OBDII` a veces no aparece en el inquiry).
- [x] Probar la reconexión automática desenchufando y reenchufando el ELM327.
- [ ] Registrar capturas del monitor serie para los indicadores 4.1.1.2,
  4.1.1.5 y 4.1.2.7.
- [x] Decidir en la Etapa 2 el JSON exacto con `capabilities` y cómo representar
  `N/D` sin romper el contrato de la app.
- [x] En la Etapa 3 cambiar a partición `huge_app.csv` antes de sumar WiFi/TLS.
  (Se aplicó ya en `stage2`.)

---

## ETAPA 2 - JSON real desde OBD-II

### 2.1 Objetivo y alcance

Convertir las lecturas reales de la Etapa 1 al JSON que ya consumen la app y
DynamoDB, sin inventar datos. En esta etapa **no** se publica en AWS: el JSON se
imprime por el monitor serie y se valida con el mismo `models.py` del gateway.
WiFi/NTP se usan solo para que `ts` sea un epoch real.

### 2.2 Contrato final (v2, aditivo)

```json
{
  "deviceId": "esp32-eva3-01",
  "ts": 1764500000000,
  "seq": 42,
  "rpm": 850,
  "speed": 0,
  "temperature": 77,
  "voltage": 12.6,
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
  "hmac": "<sha256-hex>"
}
```

Reglas:

- Los 8 campos numéricos siguen siendo obligatorios y dentro de rango.
- `capabilities` indica qué PID entrega realmente el vehículo.
- PID no soportado o sin lectura fresca: el campo viaja como `0`, pero
  `capabilities.<campo> = false`. La app muestra `N/D` y no alerta.
- `vehicleStatus`: `CONECTADO` si el enlace Bluetooth está arriba;
  `SIN_CONEXION` si se perdió.
- `engineStatus`: `NORMAL` con RPM > 0 y datos frescos; `DETENIDO` con datos
  frescos y RPM 0; `SIN_DATOS` sin lecturas frescas.
- La cadena HMAC **no cambia**:
  `deviceId|ts|seq|rpm|speed|temperature|voltage(1 decimal)|fuel`.
  `capabilities` no se firma (decisión de mínimo impacto; revisar en Etapa 5).

### 2.3 Archivos

| Archivo | Cambio |
|---|---|
| `esp32/src/telemetry_json.h/.cpp` | Nuevo: conversión OBD → contrato, `capabilities` y HMAC |
| `esp32/src/main_stage2.cpp` | Nuevo: monitor serie que emite el JSON |
| `esp32/src/config.h` | `STAGE2_VERSION` |
| `esp32/platformio.ini` | Entorno `stage2` + partición `huge_app.csv` |
| `esp32/tools/validate_telemetry.py` | Nuevo: valida el JSON con `models.py` |
| `raspberry-api/models.py` | Acepta y conserva `capabilities` |
| `raspberry-api/dynamodb_repo.py` | `to_api_status` devuelve `capabilities` |
| `raspberry-api/app.py` | `default_status` incluye `capabilities: {}` |
| `android/.../VehicleData.kt` | Nuevo campo `capabilities` |
| `android/.../MonitoringScreen.kt` | Muestra `N/D` si el PID no está soportado |
| `android/.../AlertManager.kt` | No alerta por un PID no soportado |

### 2.4 Verificación hecha (sin vehículo)

- `pio run -e stage1` OK (84.2% de 1.31 MB).
- `pio run -e stage2` OK (48.2% de 3 MB, RAM 18%).
- `pio run -e esp32dev` OK (59.5% de 1.31 MB).
- `python tools/validate_telemetry.py --selftest` → `SELFTEST OK`, con vector
  sintético, HMAC, `capabilities` y pruebas negativas (rpm fuera de rango,
  HMAC inválido, dispositivo no autorizado).
- `gradlew :app:assembleDebug` → `BUILD SUCCESSFUL`.
- En hardware (COM8), el comando `t` emitió el vector sintético y
  `validate_telemetry.py --ignore-skew` respondió `Contrato OK`: el HMAC del
  firmware coincide exactamente con el del validador.
- WiFi: el ESP32 no veía la red `CASA U` (`estado=1`, `WL_NO_SSID_AVAIL`).
  Se corrigió el reintento: antes `WiFi.begin()` se llamaba cada 5 s y
  cancelaba el intento en curso; ahora espera 15 s y reporta el estado.
  Se cambió `secrets.h` a la red `<WIFI_SSID>` (2.4 GHz): conectó con IP
  `192.168.1.12` y `NTP sincronizado`.
- Lectura real validada (llave en ON, motor apagado):

  ```text
  canonical: esp32-eva3-01|1796077019949|786|0|0|84|12.7|0
  JSON {"deviceId":"esp32-eva3-01","ts":1796077019949,"seq":786,"rpm":0,
        "speed":0,"temperature":84,"voltage":12.7,"fuel":0,
        "vehicleStatus":"CONECTADO","engineStatus":"DETENIDO",
        "capabilities":{"rpm":true,"speed":true,"temperature":true,
                        "voltage":true,"fuel":false},"hmac":"d69d04..."}
  ```

  `validate_telemetry.py` respondió `Contrato OK`, con `temperature=84`,
  `voltage=12.7`, `fuel=0` y `capabilities.fuel=false`.
- Lectura real con el motor encendido (tres emisiones automáticas seguidas):

  ```text
  seq 795  rpm 715  temp 86  volt 13.9  engine NORMAL
  seq 796  rpm 661  temp 86  volt 13.8  engine NORMAL
  seq 797  rpm 720  temp 86  volt 13.7  engine NORMAL
  ```

  `validate_telemetry.py` respondió `Contrato OK` sobre la emisión `seq=797`.
  El `seq` se conserva entre reinicios (persistido en NVS) y avanza de 1 en 1
  cada 10 s.

### 2.5 Pruebas en hardware (hechas)

1. Subir `stage2` a `COM8`:

   ```powershell
   & "$env:USERPROFILE\.platformio\penv\Scripts\pio.exe" run -e stage2 -t upload --upload-port COM8
   & "$env:USERPROFILE\.platformio\penv\Scripts\pio.exe" device monitor -b 115200 -p COM8 -f default -f log2file
   ```

2. Esperar `NTP sincronizado` y `adaptador listo`.
3. Escribir `t` y copiar el bloque `JSON ...` a un archivo.
4. Validar:

   ```powershell
   python tools\validate_telemetry.py --file salida.txt
   ```

   Debe imprimir `Contrato OK` y `capabilities` con `fuel: false`.
5. Si no hay NTP, escribir `j` para emitir una lectura real con un `ts` de
   prueba y validar con `--ignore-skew`:

   ```powershell
   python tools\validate_telemetry.py --file salida.txt --ignore-skew
   ```

6. Con el motor encendido, esperar una emisión automática cada 10 s y validar
   una de ellas. Debe tener RPM real, `fuel: 0` y `capabilities.fuel: false`.
7. Apagar el motor: `engineStatus` debe pasar a `DETENIDO`/`SIN_DATOS` y no
   deben aparecer valores viejos.

### 2.6 Criterios de aceptación

- [x] El JSON respeta nombres, tipos y rangos del contrato.
- [x] `capabilities` indica los PIDs reales del Terios.
- [x] El HMAC se calcula con la misma cadena canónica de la Unidad 3.
- [x] El validador Python acepta el JSON y rechaza alteraciones.
- [x] La app compila y muestra `N/D` para combustible.
- [x] Validar en hardware el JSON sintético (HMAC real) con el validador.
- [x] Validar en hardware una lectura real con el vehículo (refrigerante y
  voltaje reales, `engineStatus=DETENIDO`).
- [x] Capturar una emisión con el motor encendido (`rpm > 0`,
  `engineStatus=NORMAL`) y validarla.

### 2.7 Pendientes que pasan a la Etapa 3

- Publicar el JSON en AWS IoT Core (MQTT/TLS 8883, X.509).
- Propagar `capabilities` en la regla IoT / Lambda / DynamoDB.
- Decidir si se firma `capabilities` en la Etapa 5.
- Historial: la app aún no muestra `N/D` en `HistoryScreen` para PIDs no
  soportados.

---

## ETAPA 3 - Publicacion en AWS IoT Core

### 3.1 Objetivo y alcance

Publicar el JSON de la Etapa 2 en AWS IoT Core por MQTT sobre TLS (puerto 8883)
con un certificado X.509 propio del ESP32. En esta etapa solo se publica y se
verifica en el **MQTT test client** de AWS; la regla IoT → DynamoDB y la app se
prueban en la Etapa 4.

### 3.2 Arquitectura del firmware

```text
ELM327 (Bluetooth) -> ObdSnapshot -> telemetry_json (contrato + HMAC)
                                        |
                                        v
                        AwsIotClient (WiFiClientSecure + PubSubClient)
                                        |
                                        v
        MQTT/TLS 8883 -> eva3/telemetry/esp32-eva3-01 -> AWS IoT Core
```

- La identidad es el certificado: no hay usuario ni contraseña MQTT.
- Si falta WiFi, NTP o el certificado, la lectura OBD sigue funcionando y el
  JSON se imprime por el monitor serie. Nunca se publican datos inventados.
- Reconexión MQTT con espera exponencial de 3 s a 30 s; el bucle no se bloquea
  más allá del intento de handshake.

### 3.3 Archivos

| Archivo | Cambio |
|---|---|
| `esp32/src/aws_iot.h/.cpp` | Nuevo: MQTT/TLS, certificados, backoff y contadores |
| `esp32/src/main_stage3.cpp` | Nuevo: OBD + JSON + publicación cada 10 s |
| `esp32/src/config.h` | `STAGE3_VERSION`, endpoint, puerto, clientId, buffer |
| `esp32/platformio.ini` | Entorno `stage3` y `board_build.embed_txtfiles` |
| `esp32/certs/root-ca.pem` | CA raíz de Amazon (pública) |
| `esp32/certs/device.crt.pem` / `device.key.pem` | Certificado del thing (ignorados por Git) |
| `esp32/certs/README.md` | Cómo generar y colocar los certificados |
| `aws/setup_esp32_thing.py` | Crea política, thing y certificado con boto3 |
| `aws/README.md` | Sección 7 con el procedimiento |
| `esp32/README.md` | Sección de la Etapa 3 |

### 3.4 Detalles del contrato y del transporte

- Tópico: `eva3/telemetry/esp32-eva3-01`.
- `clientId`: `esp32-eva3-01` (el mismo `deviceId` del JSON).
- QoS 0: es la única calidad que ofrece PubSubClient; AWS IoT acepta QoS 0/1.
- Buffer MQTT de 1024 B: el JSON ronda los 400 B.
- `keepAlive` de 30 s y timeout de socket de 10 s.
- Política `EVA3-ESP32-Policy` (mínimo privilegio):
  - `iot:Connect` solo a `client/esp32-eva3-01`.
  - `iot:Publish` / `iot:Receive` en `topic/eva3/*`.
  - `iot:Subscribe` en `topicfilter/eva3/*`.
- El JSON y el HMAC no cambian respecto de la Etapa 2.

### 3.5 Verificación hecha

**Sin certificados (comportamiento degradado):**

- `pio run -e stage3` → OK.
- En hardware (COM8), con certificados placeholder:
  - WiFi `<WIFI_SSID>` conectado (IP `192.168.1.12`).
  - `NTP sincronizado`.
  - `# MQTT: sin certificados (faltan los certificados del dispositivo ...)`.
  - El firmware no intenta publicar y sigue operativo; el JSON se sigue
    imprimiendo por serie.
- `aws/setup_esp32_thing.py` sin credenciales muestra el mensaje guía y sale
  con código 1 (no falla con traza).

**Con el certificado real (verificado):**

- `aws/setup_esp32_thing.py --ecc --force` → cuenta `<ID_CUENTA>`, región
  `us-east-1`, política `EVA3-ESP32-Policy`, thing `esp32-eva3-01`, certificado
  ECC P-256 (`cert/c42e5448...b2e28`).
- `# MQTT: conectado (TLS X.509, heap 32 604 B)`.
- `# MQTT: publicado seq=866 en eva3/telemetry/esp32-eva3-01`.
- Un suscriptor independiente (`paho-mqtt` en el PC, thing de la Raspberry,
  `clientId=eva3-pi-sub`) recibió el mensaje completo de 334 B en
  `eva3/telemetry/esp32-eva3-01`, con `capabilities` y `hmac`. Es decir, el
  mensaje **llegó a AWS IoT Core**, no solo salió del ESP32.
- Prueba final repetida con el firmware `1.5.1-etapa3`: `seq=867`, heap 32 552 B
  tras el handshake, y el suscriptor recibió el mismo JSON byte a byte (mismo
  `hmac` `34d268bc...24a7`).

**Reconexión (fallo encontrado y corregido):**

- `AwsIotClient::loop()` solo llamaba a `mqtt_.loop()` y la reconexión se
  intentaba dentro de `publishPayload()`. Si el vehículo estaba apagado no se
  emitía JSON y el MQTT **nunca volvía a conectar** tras una caída.
- Ahora `loop()` llama a `ensureConnected()` cuando no hay conexión, y si el
  WiFi está caído reintenta cada 5 s (`MQTT_RETRY_MS`) en vez de esperar 30 s.
- Prueba con el comando `w` (reinicia WiFi + MQTT) y Bluetooth encendido:
  `WiFi/MQTT: reiniciando enlaces` → `WiFi conectado` → `MQTT: conectado
  (TLS X.509, heap 33 280 B)` → `MQTT: publicado seq=869`. Sin reiniciar la
  placa.
- Certificado comprobado con `describe_certificate`: `status=ACTIVE`, ECC,
  adjunto al thing `esp32-eva3-01`, política `EVA3-ESP32-Policy`.

### 3.5.1 Problemas de memoria encontrados y solución

El ESP32 comparte radio y RAM entre Bluetooth clásico, WiFi y TLS. Medido en
hardware:

| Momento | Heap libre | Bloque contiguo máximo |
|---|---|---|
| Tras conectar WiFi | 162 448 B | 110 580 B |
| Tras arrancar Bluetooth (modo dual) | 62 796 B | 45 044 B |
| Tras el handshake TLS | 32 604 B | ~30 000 B |

Con 62 KB libres el handshake fallaba con `MBEDTLS_ERR_SSL_ALLOC_FAILED`
(0x7F00): mbedTLS reserva ~32 KB para los búferes TLS (16 KB de entrada +
16 KB de salida, `MBEDTLS_SSL_MAX_CONTENT_LEN = 16384` en el framework) y no
quedaba espacio contiguo para parsear la cadena X.509 del servidor.

Soluciones aplicadas:

1. **Certificado ECC P-256** en lugar de RSA-2048 (`setup_esp32_thing.py --ecc`):
   la firma y la clave consumen mucha menos RAM durante el handshake.
2. **Bluetooth solo en modo clásico** (`obd_elm327.cpp`): el framework compila
   el controlador en modo dual (BTDM). Antes de `esp_bt_controller_init()` se
   llama `esp_bt_controller_mem_release(ESP_BT_MODE_BLE)` y se inicializa con
   `cfg.mode = ESP_BT_MODE_CLASSIC_BT`. El ELM327 usa SPP clásico, así que BLE
   no hace falta. Esto libera ~40 KB y sube el heap tras Bluetooth de 62 KB a
   77 KB.
3. **Timeout de handshake de 40 s** (`AWS_IOT_HANDSHAKE_TIMEOUT_S`): el
   Bluetooth y el WiFi comparten radio. Mientras el firmware escanea el ELM327,
   el handshake se ralentiza y con 15 s expiraba (WiFiClientSecure devolvía -1,
   que significa *timeout*, no error de memoria).

Resultado: el handshake completa incluso con Bluetooth ya encendido y queda
~32 KB de heap libre durante la operación normal.

> Limitación conocida: `MBEDTLS_SSL_MAX_CONTENT_LEN` está fijado en el
> framework precompilado, por lo que los 32 KB de búferes TLS no se pueden
> reducir sin cambiar de versión del core de Arduino-ESP32. Con 32 KB libres el
> firmware es estable para este caso de uso, pero no hay margen para añadir
> otro cliente TLS simultáneo.
>
> Además, el handshake TLS es bloqueante (hasta 40 s): mientras se reconecta,
> la lectura OBD se pausa. Solo ocurre cuando el MQTT está caído; con la
> conexión establecida el bucle no se bloquea.

### 3.6 Prueba con vehículo (hecha)

Con el motor encendido y el ELM327 emparejado:

```text
# OBD: mapa 0100 = BE 3E B8 11
# OBD: mapa 0120 = 80 04 00 01
# OBD: mapa 0140 = 40 00 00 00
# RPM          (010C) : SI
# Velocidad    (010D) : SI
# Refrigerante (0105) : SI
# Combustible  (012F) : NO
# Voltaje      (0142) : SI
# OBD: adaptador listo
# canonical: esp32-eva3-01|1796081670471|872|875|0|77|13.9|0
# MQTT: publicado seq=872 en eva3/telemetry/esp32-eva3-01
```

- Lectura real con el motor al ralentí: `rpm=875`, `speed=0`, `temperature=77`,
  `voltage=13.9`, `fuel=0`, `capabilities.fuel=false`.
- Heap con OBD + MQTT activos: 70 044 B antes del handshake, 26 636 B después.
- El voltaje de 13.9 V confirma que el alternador está cargando (motor encendido).

Pendiente todavía:

1. Repetir con el auto en movimiento para ver `speed > 0`.
2. Cortar el WiFi con el vehículo encendido y confirmar que vuelve a publicar.

### 3.7 Criterios de aceptación

- [x] El firmware compila con WiFi + TLS y entra en la partición `huge_app`.
- [x] Sin certificados no publica y avisa por el monitor serie.
- [x] La conexión MQTT usa X.509 y el endpoint correcto (8883).
- [x] El backoff evita reintentos cada segundo.
- [x] El certificado del thing `esp32-eva3-01` se crea en AWS (ECC P-256).
- [x] El JSON sintético (`x`) llega a `eva3/telemetry/esp32-eva3-01`
  (verificado con un suscriptor independiente: `seq=867` y `seq=869`).
- [x] El JSON real (lectura OBD) llega al mismo tópico: `seq=872` con
  `rpm=875`, `temperature=77`, `voltage=13.9`, `capabilities.fuel=false`,
  recibido por el suscriptor independiente con el mismo `hmac`.
- [x] La reconexión tras cortar WiFi no requiere reiniciar el ESP32 (probado con
  `w`: WiFi + MQTT se restablecen solos).


### 3.8 Pendientes que pasan a la Etapa 4

- Regla IoT → DynamoDB (o Lambda) para guardar el JSON publicado.
- Verificar que `capabilities` llegue a DynamoDB y a la API.
- Cambiar la URL base de la app al API Gateway.
- Prueba extremo a extremo ESP32 → AWS → app.

---

## Etapa 4: backend serverless en AWS

Objetivo: sacar la Raspberry del camino de los datos. El ESP32 publica en IoT
Core, una regla guarda en DynamoDB y una API HTTP en Lambda lee para la app.

```
ESP32 --MQTT/TLS 8883--> AWS IoT Core --regla SQL--> DynamoDB (eva3_telemetry)
                                                              ^
                                       App Android <-- API Gateway + Lambda
```

Decisiones:

- Se conserva `deviceId = esp32-eva3-01` y los topics de las etapas 1-3.
- La regla usa un `SELECT` explícito: solo entra a DynamoDB lo que define el
  contrato; un campo nuevo exige actualizar la regla a propósito.
- La Lambda empaqueta `raspberry-api/dynamodb_repo.py`, así el JSON de la API es
  idéntico al que ya consumía la app con Flask.
- La Lambda valida el JWT HS256 con la librería estándar (sin dependencias).

### 4.1 Etapa 4A: regla IoT -> DynamoDB (completada 30-11-2026)

Ejecutado `aws/setup_iot_rule.py`:

- Tabla verificada: `eva3_telemetry` con `deviceId` (HASH) y `ts` (RANGE).
- Regla creada: `eva3_telemetry_a_dynamodb`.
- Rol: `LabRole` (ya confiaba en `iot.amazonaws.com`), sin rol adicional.
- SQL: `SELECT deviceId, ts, seq, rpm, speed, temperature, voltage, fuel,
  vehicleStatus, engineStatus, capabilities, hmac FROM 'eva3/telemetry/+'`.

Pruebas:

- Mensaje de prueba con `deviceId=eva3-rulecheck` publicado con el certificado
  del Raspberry: el item apareció en DynamoDB con todos los campos,
  `capabilities` como `Map` de `BOOL`, y se borró después.
- Publicación sintética del propio ESP32 (comando `x`, `seq=1363`): el item
  llegó con `capabilities` y `hmac` intactos; también se borró. La cadena
  ESP32 -> IoT Core -> regla -> DynamoDB queda validada.

### 4.2 Etapa 4B: Lambda + API Gateway (completada 30-11-2026)

Ejecutado `aws/deploy_api.py`:

- Función `eva3-api` (Python 3.12, 256 MB, timeout 10 s), rol `LabRole`.
- Variables: `TABLE_NAME`, `DEVICE_ID`, `JWT_SECRET_KEY`, `FRESH_WINDOW_S`.
  `AWS_REGION` la inyecta Lambda y no se puede declarar (el servicio la rechaza).
- HTTP API `eva3-api` (`m3llbzhzzi`) con `/api/health`,
  `/api/vehicle/status`, `/api/vehicle/history` y sus `OPTIONS` (CORS).
- URL base: `https://m3llbzhzzi.execute-api.us-east-1.amazonaws.com/`

Pruebas contra la nube (JWT generado con el mismo secreto de `.env`):

- `GET /api/health` -> 200 `{cloud: ok, db: ok, mqtt: down}` (sin datos frescos).
- `GET /api/vehicle/status` sin token -> 401.
- `GET /api/vehicle/status` con token -> 200, 11 campos del contrato,
  `source: dynamodb`.
- `GET /api/vehicle/history?limit=3` -> 200, lista ordenada por `ts`.

Nota: el último item real de la tabla era del 13-11 (datos simulados) y no
tenía `capabilities`; por eso `mqtt: down` hasta que el ESP32 publique de nuevo.

### 4.3 Pendientes de la Etapa 4

- [ ] Prueba con lectura OBD real (motor encendido) -> regla -> DynamoDB -> API.
- [ ] Etapa 4C: login/registro y comandos en AWS. Recién entonces cambiar la URL
  de la app al API Gateway: hoy `/api/login` solo existe en Flask y la app no
  podría autenticarse contra el API Gateway.
- [ ] Borrar `UNIDAD 4\.aws\credentials.txt` (copia de credenciales en texto
  plano dentro del proyecto).

---

## Anexo M2: copia al entregable de la Unidad 4 (01-12-2026)

La carpeta `codigo APK y extras` (entrega de la Unidad 3) queda **intacta** como
referencia "antes". El trabajo de la Unidad 4 vive en `UNIDAD 4/Entregables`,
con repositorio Git propio (rama `main`, sin remoto).

### Qué se copió

- `codigo/android` (sin `build/`, `.gradle/`, `.kotlin/`, `local.properties`).
- `codigo/esp32` (sin `secrets.h`, `.pio/`, `certs/`).
- `codigo/aws` + `lambda/api/dynamodb_repo.py` (paquete autocontenido).
- `codigo/tools`: `validate_telemetry.py` + `models.py`.
- `docs/AWS_PASO_A_PASO.md`, `docs/PRUEBAS.md` (base, se reescriben con u4).
- `PROGRESO.md`.

No se copió: `raspberry-api`, `deploy/`, scripts de la U3, `PLAN_EVA3.md`,
material de video de la U3, `.git`, venvs, `.pio`, `build`, `.gradle`,
`secrets.h`, `.env` ni certificados.

### Rutas ajustadas

- `deploy_api.py`: empaqueta `codigo/aws/lambda/api/dynamodb_repo.py`; el JWT se
  lee de `JWT_SECRET_KEY` del entorno o de `codigo/.env`.
- `test_api_lambda.py`: `sys.path` solo con `lambda/api`.
- `validate_telemetry.py`: `CODIGO_DIR = parents[1]`, `models.py` local,
  `secrets.h` en `codigo/esp32/src/`.
- READMEs de `aws` y `esp32` actualizados a las rutas nuevas.

### Secretos y certificados

- `secrets.h` local generado en la copia con una **clave HMAC nueva** (64 hex),
  sin imprimirla ni versionarla.
- Certificados de relleno ECC P-256 con `CN=PLACEHOLDER-NO-USAR-*` y archivo
  `PLACEHOLDER_CERTS_NO_USAR.txt`: solo permiten compilar. **No se grabó nada**
  en el ESP32 durante M2 (`-t upload` no se ejecutó).
- Datos saneados en documentación: `<ID_CUENTA>`, `<ENDPOINT_IOT>`,
  `<WIFI_SSID>`. `config.h` e `iot-policy.json` conservan el endpoint y la cuenta
  porque el código los necesita para funcionar.

### Repositorio

- `git init -b main`, commit `c8650a7` "copia inicial del entregable sin
  secretos", 123 archivos, sin remoto.

### Verificaciones

| Prueba | Comando | Resultado |
|---|---|---|
| Firmware | `pio run -e stage3` | SUCCESS 42.91 s; RAM 18.7 % (61 124 B), flash 52.8 % (1 662 213 B) |
| App Android | `gradlew :app:assembleDebug` | BUILD SUCCESSFUL 21 s, 37 tareas; APK debug 68.9 MB |
| API (Lambda) | `python codigo\aws\test_api_lambda.py` | 18/18 comprobaciones OK |
| Contrato JSON | `python codigo\tools\validate_telemetry.py --selftest` | SELFTEST OK (3 negativos OK) |

Logs en `evidencias/esp32/20261201_pio_stage3.log`,
`evidencias/android/20261201_gradle_assembleDebug.log`,
`evidencias/aws/20261201_test_api_lambda.log`,
`evidencias/esp32/20261201_validate_telemetry_selftest.log`.

---
