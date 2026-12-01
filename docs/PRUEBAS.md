# Matriz de pruebas de falla — EVA3

**Indicador:** 3.1.4.13 — Plan de contingencia y pruebas de falla.

## 1. Cómo registrar la evidencia

Para cada prueba guardar:

- Fecha y hora.
- Comando o acción realizada.
- Salida o captura de pantalla.
- Resultado: **OK**, **FALLA** o **PENDIENTE**.
- Si falla, causa y acción correctiva.

## 2. Matriz

| # | Escenario | Acción | Resultado esperado | Estado |
|---|---|---|---|---|
| T1 | MQTT local sin credenciales | `mosquitto_pub` anónimo a `eva3/test` | Conexión rechazada | **OK** (probado) |
| T2 | MQTT local con credenciales | `mosquitto_pub` como `eva3-esp32` | Mensaje aceptado | **OK** (probado) |
| T3 | Telemetría con HMAC válido | Publicar JSON firmado | Gateway acepta, cachea y encola/guarda | **OK** (probado) |
| T4 | Telemetría alterada | Cambiar `temperature` sin recalcular HMAC | Gateway rechaza | **OK** (pytest) |
| T5 | Replay | Publicar el mismo `seq` dos veces | Segundo mensaje rechazado | **OK** (probado) |
| T6 | Timestamp viejo | `ts` de hace 10 minutos | Gateway rechaza | **OK** (pytest) |
| T7 | DynamoDB/AWS no disponible | Sin credenciales AWS | Gateway guarda en SQLite y sigue | **OK** (probado: `buffer_size=1`) |
| T8 | API sin DynamoDB | `GET /api/vehicle/status` sin credenciales | Responde caché con `source=cache, offline=true` | **OK** (probado) |
| T9 | API sin token | `GET /api/vehicle/status` sin JWT | HTTP 401 | **OK** (probado) |
| T10 | API con token | Mismo endpoint con JWT | HTTP 200 | **OK** (probado) |
| T11 | Comando de alerta | `POST /api/commands` | Comando publicado en `eva3/commands/...` | **OK** (simulador recibe y responde) |
| T12 | ACK de comando | Publicar ACK en `eva3/acks/...` | Estado cambia a `acked` | **OK** (extremo a extremo) |
| T13 | Servicios tras reinicio | Apagar y encender la VM | `eva3-gateway` y `eva3-api` activos | **OK** (probado) |
| T14 | ESP32 sin WiFi | Apagar WiFi/AP y esperar | Buffer NVS y reconexión | **PENDIENTE** (hardware) |
| T15 | ESP32 sin broker | Detener Mosquitto y esperar | Buffer NVS y reenvío al volver | **PENDIENTE** (hardware) |
| T16 | Android sin red | Modo avión | Muestra caché y encola comandos | **OK parcial** (badge CACHÉ y datos; la cola de comandos no se expone en la UI) |
| T17 | OTG desconectado | Desconectar cable USB | Error claro; MQTT sigue | **PENDIENTE** (hardware) |
| T18 | Credenciales AWS expiradas | Esperar expiración o revocar | API `degraded`; buffer sigue | **PENDIENTE** (AWS) |
| T19 | Mensaje demasiado grande | Línea serial > 512 bytes | Se descarta con log | **PENDIENTE** (hardware) |
| T20 | Broker local caído | `sudo systemctl stop mosquitto` | Gateway reintenta con backoff | **PENDIENTE** |
| T21 | MQTT TLS a AWS IoT | Publicar y recibir en `eva3/test` por 8883 | Mensaje recibido; certificado y política OK | **OK** (probado) |

## 3. Pruebas ya ejecutadas (evidencia)

### T1 — Anónimo rechazado

```text
$ mosquitto_pub -h 127.0.0.1 -t 'eva3/test' -m x
ANON_DENIED_OK
```

### T4/T5/T6 — HMAC y replay

```text
39 passed in 2.12s
```

```text
WARNING gateway: Replay detectado: device=esp32-eva3-01 seq=9100 ts=...
```

### T7 — Buffer SQLite

```text
device: esp32-eva3-01
latest: {'rpm': 1850, ... 'hmacValid': True, ...}
buffer_size: 1
```

### T8 — Caché y modo degradado

```json
{"cloud":"down","db":"degraded","mqtt":"ok","status":"degraded"}
```

`db: degraded` significa que RDS no responde pero el fallback local de
usuarios (`local_users`) está operativo.

```json
{"rpm":1850,"source":"cache","offline":true,...}
```

### T21 — AWS IoT real (TLS 8883)

```text
mosquitto_sub ... -p 8883 -i eva3-pi-sub-test -t 'eva3/test' -C 1
mosquitto_pub ... -p 8883 -i eva3-pi-pub-test -t 'eva3/test' -m '{"ok":true}'
--> mensaje recibido por el suscriptor

mosquitto_pub ... -p 8883 -i cliente-no-autorizado -t 'eva3/test' -m 'x'
--> Error: The connection was lost  (rechazado por la política)
```

### DynamoDB real

```text
Tabla EVA3: eva3_telemetry ACTIVE
items consultados: 5
seq=20277..20281  temp=80..93  origin=esp32

GET /api/vehicle/status  -> source=dynamodb, offline=false
GET /api/vehicle/history -> X-Data-Source: dynamodb, 5 items
```

### T11/T12 — Comando y ACK extremo a extremo

Con el simulador de ESP32 (`scripts/esp32_simulator.py`) suscrito a
`eva3/commands/esp32-eva3-01`:

```text
POST /api/commands              -> {"commandId":"24baa068-...","status":"sent","transport":"local"}
GET  /api/commands/24baa068-... -> {"status":"acked","detail":"{... \"cmd\": \"ALERT\" ...}"}
journalctl -u eva3-gateway      -> ACK recibido: id=24baa068-... status=OK
```

Se corrigió una condición de carrera entre la API y el gateway: si el ACK
llegaba antes de que la API marcara el comando como `sent`, el estado volvía de
`acked` a `sent`. Ahora `sent` solo se aplica si el comando sigue en `queued` y
SQLite usa WAL para evitar bloqueos entre procesos.

### Actuador móvil — notificación y vibración

Dispositivo **SM-A236M** (`R5CW50ZEE1W`), app debug instalada por ADB, login
con el usuario demo y dashboard mostrando `Origen: dynamodb`.

```text
Acción: Modo demo -> Temp. alta
dumpsys notification --noredact:
  android.title=String (Alerta del vehículo)
  android.text=String (Umbral superado: temperatura 95 °C)
Resultado: notificación visible, sonido y vibración confirmados.
```

```text
Acción: Modo demo -> Combustible bajo
android.text=String (Umbral superado: combustible 15 %)
Resultado: notificación y vibración confirmadas.
```

```text
Acción: Probar alerta
android.title=String (Prueba de alerta EVA3)
android.text=String (El teléfono actúa como actuador: notificación y vibración.)
Resultado: notificación y vibración confirmadas.
```

El modo demo reemplaza la métrica del evento y deja la otra en un valor seguro
(95 °C / 50 % para temperatura; 80 °C / 15 % para combustible), de modo que cada
botón muestra un solo motivo de alerta durante el video. El dashboard continúa
mostrando la telemetría real de DynamoDB; la simulación solo dispara la alerta.

### T16 — Android sin red (modo avión)

```text
adb shell cmd connectivity airplane-mode enable
  -> badge CACHÉ, Origen: cache, última telemetría conservada
adb shell cmd connectivity airplane-mode disable
  -> badge EN VIVO, Origen: dynamodb
```

La app conserva la última lectura en SQLite y la muestra sin red. La cola de
comandos pendientes existe en la base local, pero ya no hay botones de comando
en la UI (el LED salió del alcance); la telemetría y las alertas siguen
funcionando.

### Configuración — probar conexión

```text
Configuración -> Probar conexión
API: ok | MQTT: ok | Nube: ok | DB: ok
```

La URL base se puede editar y guardar sin recompilar (`http://192.168.0.40:5000/`).

## 4. Plan de contingencia

| Falla | Contingencia | Tiempo de recuperación |
|---|---|---|
| WiFi del ESP32 | Buffer NVS + backoff | Al volver la red |
| Mosquitto caído | Gateway reintenta; ESP32 bufferea | Al reiniciar el broker |
| AWS/DynamoDB caído | Buffer SQLite + API con caché | Al volver AWS |
| Credenciales expiradas | Refrescar en AWS Academy; API `degraded` | Minutos |
| RDS caído | Login no disponible; telemetría sigue | Al reiniciar RDS |
| Teléfono sin red | Caché SQLite + cola de comandos | Al volver la red |
| OTG desconectado | Mensaje claro; modo MQTT sigue | Al reconectar |
| VM reiniciada | systemd levanta gateway y API | ~5 s |

## 5. Qué mostrar en el video

1. Detener Mosquitto y mostrar que el ESP32/gateway no pierde datos.
2. Reiniciar Mosquitto y mostrar el reenvío.
3. Cortar WiFi del ESP32 y mostrar el buffer NVS (Monitor Serie).
4. Apagar la API y mostrar que Android conserva la última lectura.
5. Poner modo avión y mostrar la caché/cola.
6. Desconectar el OTG y mostrar el error controlado.
7. Mostrar `journalctl -u eva3-gateway` con los rechazos de HMAC/replay.

> Las pruebas T14–T20 deben completarse cuando estén disponibles el ESP32
> físico y un teléfono con OTG.
