# Matriz de pruebas — U4

Cada prueba se guarda en `evidencias/` con el nombre del recurso nuevo
(`u4_*`, `esp32-u4-01`). Las pruebas de AWS se ejecutan solo después de crear
los recursos de U4.

## 1. Pruebas locales (sin AWS)

| ID | Prueba | Comando | Resultado esperado |
|---|---|---|---|
| L1 | Firmware compila | `pio run -e stage3` | `SUCCESS`, sin errores |
| L2 | App compila | `gradlew clean :app:assembleDebug` | `BUILD SUCCESSFUL` |
| L3 | Contrato JSON | `python codigo\tools\validate_telemetry.py --selftest` | `SELFTEST OK` y negativos rechazados |
| L4 | Lambda con repo falso | `python codigo\aws\test_api_lambda.py` | Todas las comprobaciones OK |
| L5 | Plantilla de política | ejecutar `build_policy("<ID_CUENTA>")` sin AWS | JSON sin marcadores, clientId `esp32-u4-01` |
| L6 | `applicationId` | `aapt dump badging app-debug.apk` | `com.example.u4` |

Evidencias: `evidencias/esp32/`, `evidencias/android/`, `evidencias/aws/`.

## 2. Pruebas del ESP32 y OBD-II

| ID | Prueba | Procedimiento | Resultado esperado |
|---|---|---|---|
| E1 | WiFi | Encender el ESP32 y mirar el monitor serie | `WiFi conectado` con IP 2.4 GHz |
| E2 | Bluetooth | Pulsar `j` con el vehículo encendido | `OBD: 1 dispositivo(s) encontrados` |
| E3 | PIDs soportados | Esperar el escaneo de PIDs | `010C`, `010D`, `0105`, `0142` OK; `012F` N/D |
| E4 | JSON sintético | Pulsar `t` | JSON con `deviceId=esp32-u4-01` y HMAC válida |
| E5 | Publicación MQTT | Pulsar `x` | `# MQTT: publicado seq=... en u4/telemetry/esp32-u4-01` |
| E6 | Reconexión WiFi | Apagar y encender el router | El ESP32 reintenta y vuelve a publicar |
| E7 | Reconexión OBD | Desconectar el ELM327 y volver a conectarlo | El enlace se reinicia sin bloquear el firmware |
| E8 | PID no soportado | Revisar `fuel` | `0` en el JSON y `capabilities.fuel=false`; la app muestra `N/D` |

Evidencias: captura del monitor serie y log `evidencias/obd/`.

## 3. Pruebas de AWS

| ID | Prueba | Procedimiento | Resultado esperado |
|---|---|---|---|
| A1 | Tabla | `aws dynamodb describe-table --table-name u4_telemetry` | `ACTIVE`, claves `deviceId`/`ts` |
| A2 | Thing | IoT Core -> Objetos | Thing `esp32-u4-01` con certificado activo |
| A3 | Política | IoT Core -> Políticas | `U4-ESP32-Policy` con `client/esp32-u4-01` y `u4/*` |
| A4 | Regla | IoT Core -> Reglas | `u4_telemetry_a_dynamodb` habilitada |
| A5 | Mensaje MQTT | Suscribirse a `u4/telemetry/#` | Llega el JSON del ESP32 |
| A6 | Item DynamoDB | `aws dynamodb scan --table-name u4_telemetry` | Item con `deviceId=esp32-u4-01` y `ts` |
| A7 | API health | `GET /api/health` | 200, `cloud: ok`, `db: ok`; `mqtt: ok` si el dato es fresco |
| A8 | API status sin token | `GET /api/vehicle/status` | 401 |
| A9 | API status con JWT | `GET /api/vehicle/status` | 200 con los 11 campos y `source: dynamodb` |
| A10 | Historial | `GET /api/vehicle/history?limit=3` | 200, ordenado por `ts` |
| A11 | Login | `POST /api/login` | 200 con JWT |
| A12 | Registro | `POST /api/register` | 201 y usuario en `u4_users` |
| A13 | Throttle | Repetir login/registro rápido | 429 al superar el límite |

Evidencias: capturas de consola, respuestas HTTP y logs de CloudWatch en
`evidencias/aws/`.

## 4. Pruebas de la app Android

| ID | Prueba | Procedimiento | Resultado esperado |
|---|---|---|---|
| D1 | Instalación | Instalar el APK | Convive con la app de la Unidad 3 (`com.example.u4`) |
| D2 | Registro | Crear usuario desde la app | Usuario en `u4_users` |
| D3 | Login | Iniciar sesión | Token guardado y pantalla de monitoreo |
| D4 | Monitoreo | Ver datos del vehículo | RPM, velocidad, temperatura y voltaje actualizados |
| D5 | N/D | PID no soportado | Muestra `N/D`, no `0` |
| D6 | Alerta sonora | Temperatura > 90 °C o combustible < 20 % | Sonido + aviso visual + vibración |
| D7 | Alerta visual | Mirar la pantalla | Banner rojo con el umbral superado |
| D8 | Botón de prueba | Pulsar “Probar alerta” | Notificación, sonido y vibración |
| D9 | Sin conexión | Apagar WiFi o AWS | La app muestra el último dato y marca `offline` |
| D10 | Historial | Abrir historial | Lista los últimos registros |

Evidencias: capturas de pantalla en `evidencias/android/`.

### 4.1 Resultado de las alertas (4D) y datos reales (4E)

| ID | Resultado |
|---|---|
| D4 | Con el auto encendido: 1077–1227 RPM, 0 km/h, 45→64 °C, 13.9–14.1 V, `EN VIVO` |
| D5 | Combustible `N/D` en monitoreo (el PID no está soportado) |
| D6 | Temperatura 95 °C y combustible 15 % disparan sonido (`U4Alert: sonido de alerta reproducido`) y vibración |
| D7 | Banner “ALERTA DEL VEHÍCULO” con el detalle y botón **Cerrar** |
| D8 | Notificación “Prueba de alerta U4” visible como *heads-up* |
| D9 | Con el auto apagado y el dato de más de 60 s: `SIN CONEXIÓN`, última actualización real y valores retenidos |
| D10 | Historial con 18 muestras y gráfico de temperatura |

Capturas: `20261201_4d_alerta_temp.png`, `..._4d_alerta_combustible.png`,
`..._4d_alerta_prueba.png`, `..._4d_notificacion.png`,
`20261201_4e_monitoreo_vivo.png`, `..._4e_historial_vivo.png` y
`..._4e_monitoreo_offline.png`.

## 5. Pruebas de seguridad

| ID | Prueba | Resultado esperado |
|---|---|---|
| S1 | Repositorio sin secretos | `git ls-files` no incluye `secrets.h`, `.env`, `*.pem` ni `*.key` |
| S2 | `.gitignore` | Ignora credenciales, certificados y `local.properties` |
| S3 | JWT inválido | 401 con firma alterada o token vencido |
| S4 | HMAC inválida | El validador rechaza el JSON |
| S5 | Replay | `seq` repetido o `ts` viejo se rechaza en el validador |
| S6 | Política IoT | Un clientId no autorizado no puede conectar |

## 6. Evidencia para el informe

Para cada prueba se guarda:

- Fecha y hora.
- Comando o acción.
- Salida completa o captura.
- Resultado (`OK` / `FALLA`) y causa si falla.

Los logs de compilación y tests se guardan con el prefijo de la fecha, por
ejemplo `evidencias/esp32/20261201_pio_stage3.log`.
