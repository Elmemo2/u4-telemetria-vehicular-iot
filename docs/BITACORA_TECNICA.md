# Bitácora técnica — Unidad 4

> Registro detallado de los hitos M1 a 4E: estructura, copia, renombrado,
> recursos AWS, API, app, alertas y pruebas. El seguimiento académico por
> etapas está en `PROGRESO.md`.

---

## Registro íntegro de la bitácora de hitos

Bitácora del entregable de la Unidad 4. La carpeta `codigo APK y extras` de la
Unidad 3 se conserva intacta como referencia y no forma parte de este
repositorio.

- **Repositorio:** `UNIDAD 4/Entregables`, rama `main`, sin remoto.
- **Alcance:** firmware ESP32 + AWS + API + app Android + documentación.
- **Estado:** M1, M2 y M3 cerrados; M4a (recursos AWS nuevos), M4b (publicación
  real del ESP32), M4c (Lambda y API), M4d (prueba en emulador), 4C-1/4C-2
  (usuarios, registro/login, URL base y prueba desde la app), 4D (alertas
  sonora y visual) y 4E (prueba con el vehículo real y estado offline) cerrados.
  Pendiente: exportar los recursos de U3 con autorización y cerrar
  informe/video.

## 1. Decisiones

| Tema | Decisión |
|---|---|
| Arquitectura | ESP32 -> AWS IoT Core -> regla -> DynamoDB; Lambda + API Gateway para la app |
| Dispositivo | `esp32-u4-01` |
| Topics | `u4/telemetry`, `u4/commands`, `u4/acks`, `u4/status` |
| Tabla de telemetría | `u4_telemetry` (`deviceId` S, `ts` N) |
| Regla | `u4_telemetry_a_dynamodb`, SQL `FROM 'u4/telemetry/+'` |
| Thing / política | `esp32-u4-01` / `U4-ESP32-Policy` |
| Lambda / API | `u4-api` |
| Usuarios | `u4_users` (clave `rut`; PBKDF2-HMAC-SHA256; JWT HS256) |
| HMAC | `U4_HMAC_KEY` con valor nuevo, solo en `secrets.h` local y entorno |
| Android | `applicationId com.example.u4`; namespace y paquete Kotlin `com.example.eva2` |
| Comandos | Cancelados: el actuador es el teléfono (sonido + aviso visual) |
| Recursos de la Unidad 3 | No se renombran ni se borran; se conservan hasta validar U4 |

## 2. M1 — Estructura del entregable

Se aprobó esta estructura:

```
Entregables/
├─ codigo/{android,esp32,aws,tools}
├─ docs/
├─ evidencias/{aws,esp32,android,obd}
├─ informe/{referencia}      (referencia ignorada por Git)
├─ video/
├─ README.md
├─ PROGRESO.md
└─ .gitignore
```

Decisiones asociadas:

- Validador en `codigo/tools/` junto a `models.py`.
- `secrets.h` y certificados se crean localmente y no se versionan.
- `docs/` parte de `AWS_PASO_A_PASO.md` y `PRUEBAS.md`.
- `informe/` y `video/` se crean vacíos; la documentación del profesor va en
  `informe/referencia/`, ignorada por Git.

## 3. M2 — Copia desde la Unidad 3

Se copió solo lo que usa el flujo actual:

- `codigo/android` sin `build/`, `.gradle/`, `.kotlin/`, `.idea/` ni
  `local.properties`.
- `codigo/esp32` sin `secrets.h`, `.pio/` ni certificados.
- `codigo/aws` + `lambda/api/dynamodb_repo.py`.
- `codigo/tools`: `validate_telemetry.py` + `models.py`.
- `docs/AWS_PASO_A_PASO.md` y `docs/PRUEBAS.md`.
- `PROGRESO.md`.

No se copió el código legado de Raspberry/Flask, los scripts de despliegue de
la Unidad 3, el plan de la Unidad 3, el material de video de la Unidad 3, `.git`,
entornos virtuales, builds ni secretos.

### 3.1 Ajustes de rutas

| Archivo | Ajuste |
|---|---|
| `codigo/aws/deploy_api.py` | Empaqueta `codigo/aws/lambda/api/dynamodb_repo.py`; JWT desde entorno o `codigo/.env` |
| `codigo/aws/test_api_lambda.py` | `sys.path` solo con `lambda/api` |
| `codigo/tools/validate_telemetry.py` | `models.py` local y `secrets.h` en `codigo/esp32/src/` |
| READMEs | Rutas nuevas del entregable |

### 3.2 Secretos de la copia

- `secrets.h` local con una clave HMAC nueva de 64 hex, no impresa ni
  versionada.
- Certificados ECC P-256 de relleno con `CN=PLACEHOLDER-NO-USAR-*` y
  `PLACEHOLDER_CERTS_NO_USAR.txt`. Solo permiten compilar; **no se grabó nada**
  en el ESP32 durante M2.
- Documentación saneada: `<ID_CUENTA>`, `<ENDPOINT_IOT>`, `<WIFI_SSID>`.

### 3.3 Verificación M2

| Prueba | Resultado |
|---|---|
| `pio run -e stage3` | SUCCESS 42.91 s; RAM 18.7 % (61 124 B), flash 52.8 % (1 662 213 B) |
| `gradlew clean :app:assembleDebug` | BUILD SUCCESSFUL 21 s; APK debug 68.9 MB |
| `test_api_lambda.py` | 18/18 comprobaciones OK |
| `validate_telemetry.py --selftest` | SELFTEST OK + 3 negativos OK |

Repositorio: `c8650a7` (copia inicial) y `14c0258` (evidencia M2).

## 4. M3 — Renombrado a U4

No se ejecutó ningún comando que cree, modifique o borre recursos en AWS.

### 4.1 Firmware y validador

| Elemento | Valor U4 |
|---|---|
| `DEVICE_ID` | `esp32-u4-01` |
| Topics | `u4/telemetry`, `u4/commands`, `u4/acks`, `u4/status` |
| `OBD_BT_LOCAL_NAME` | `ESP32-U4` |
| `STAGE3_VERSION` | `1.6.0-u4` |
| NVS de secuencia | `u4seq` |
| NVS de buffer | `u4buf` |
| Clave HMAC | `U4_HMAC_KEY` (valor nuevo, local) |
| Validador | `DEVICE_ID`, `U4_HMAC_KEY` y mensajes U4 |

### 4.2 AWS

| Recurso | Nombre U4 |
|---|---|
| Tabla | `u4_telemetry` |
| Regla | `u4_telemetry_a_dynamodb` |
| SQL | `FROM 'u4/telemetry/+'` |
| Thing | `esp32-u4-01` |
| Política | `U4-ESP32-Policy` |
| Lambda / API | `u4-api` |
| Rol IoT | `U4-IoT-DynamoDB-Role` |
| Rol Lambda | `U4-Api-Lambda-Role` |

`iot-policy.json` es ahora una plantilla con `<ID_CUENTA>` y `<CLIENT_ID>`.
`setup_esp32_thing.py` la lee, obtiene la cuenta con `sts:GetCallerIdentity` y
sustituye ambos marcadores antes de crear la política. `setup_aws.py` quedó como
creador de la tabla; la política y el certificado del ESP32 los crea
`setup_esp32_thing.py`.

### 4.3 Android

- Textos visibles: `U4`, títulos y `app_name`.
- `TelemetryCache.device_id` = `esp32-u4-01`.
- Prefs `u4_session`, base `u4_local.db`, canal `u4_alerts`, clase
  `U4Application`.
- `applicationId = "com.example.u4"` para convivir con la app de la Unidad 3.
- `namespace` y paquete Kotlin `com.example.eva2` sin cambios.

### 4.4 Documentación

- `README.md`, `codigo/aws/README.md`, `codigo/esp32/README.md`,
  `docs/AWS_PASO_A_PASO.md` y `docs/PRUEBAS.md` reescritos con nombres U4.
- Las referencias a la entrega anterior dicen explícitamente "Unidad 3".

### 4.5 Verificación M3

| Prueba | Resultado | Evidencia |
|---|---|---|
| `pio run -e stage3` | SUCCESS 43.23 s; RAM 18.7 % (61 124 B), flash 52.8 % (1 662 197 B) | `evidencias/esp32/20261201_pio_stage3_u4.log` |
| `gradlew clean :app:assembleDebug` | BUILD SUCCESSFUL 30 s, 37 tareas | `evidencias/android/20261201_gradle_assembleDebug_u4.log` |
| `test_api_lambda.py` | Todas las comprobaciones OK | `evidencias/aws/20261201_test_api_lambda_u4.log` |
| `validate_telemetry.py --selftest` | SELFTEST OK + 3 negativos | `evidencias/esp32/20261201_validate_telemetry_selftest_u4.log` |
| Plantilla de política | `PLANTILLA OK`, sin marcadores, cliente `esp32-u4-01` | `evidencias/aws/20261201_policy_template_u4.log` |
| `applicationId` | `com.example.u4`, etiqueta `U4` | `aapt dump badging` |

No se pudo probar login ni monitoreo en ejecución: no hay dispositivo ni
emulador conectado (`adb devices` vacío) y la app aún apunta a la URL base
anterior. Esa prueba se hace en M4 después de 4C-1 y del cambio de URL.

### 4.6 Tamaño del APK debug

El APK debug pesa 68 975 500 B (68.9 MB). Contenido principal:

| Componente | Tamaño |
|---|---:|
| `classes.dex` | 40.43 MB |
| `classes13.dex` | 14.31 MB |
| `classes14.dex` | 7.67 MB |
| `resources.arsc` | 1.54 MB |
| `classes2.dex` | 0.51 MB |
| resto de `.dex` y recursos | < 1 MB |

`classes.dex` contiene 17 169 clases, de las cuales 15 914 son de
`androidx.compose`. Los otros dos `.dex` grandes también son Compose,
`androidx.core`, Kotlin, OkHttp/Retrofit y Gson. La causa es que es un build
**debug** con información de depuración y `androidx.compose.ui:ui-tooling`
(debugImplementation). Un build release con R8 reduciría el tamaño; no se
cambió nada todavía.

### 4.7 Nombres anteriores

La búsqueda del nombre anterior (sin distinguir mayúsculas) en archivos de
texto del repositorio queda **sin ocurrencias**. Las referencias históricas a la
entrega anterior se expresan como "Unidad 3".

## 5. M4a — Recursos AWS nuevos (01-12-2026)

Se crearon los recursos U4 sin tocar ningún recurso de la Unidad 3.

| Recurso | Estado | Identificador |
|---|---|---|
| Tabla DynamoDB | ACTIVE | `u4_telemetry` · `arn:aws:dynamodb:us-east-1:712643178940:table/u4_telemetry` |
| Claves de la tabla | OK | `deviceId` (String, HASH), `ts` (Number, RANGE) |
| Thing | creado | `esp32-u4-01` · `arn:aws:iot:us-east-1:712643178940:thing/esp32-u4-01` |
| Política | creada | `U4-ESP32-Policy` |
| Certificado | ACTIVE | `arn:aws:iot:us-east-1:712643178940:cert/0018054d0a4a403a329953c3939b55bcd82a4761e001cec124f0bd5754cd690a` |
| Regla | habilitada | `u4_telemetry_a_dynamodb` · `arn:aws:iot:us-east-1:712643178940:rule/u4_telemetry_a_dynamodb` |
| Rol de la regla | LabRole | `arn:aws:iam::712643178940:role/LabRole` |

### 5.1 Política

`U4-ESP32-Policy` quedó con mínimo privilegio:

- `iot:Connect` -> `client/esp32-u4-01`.
- `iot:Publish` / `iot:Receive` -> `topic/u4/*`.
- `iot:Subscribe` -> `topicfilter/u4/*`.

El certificado está **ACTIVE**, adjunto al thing `esp32-u4-01` y a la política
`U4-ESP32-Policy`.

### 5.2 Regla

```sql
SELECT deviceId, ts, seq, rpm, speed, temperature, voltage, fuel,
       vehicleStatus, engineStatus, capabilities, hmac
FROM 'u4/telemetry/+'
```

`ruleDisabled = false`; acción `dynamodbv2.putItem` sobre `u4_telemetry` con
`LabRole`.

### 5.3 Certificados locales

Se reemplazaron los certificados de relleno:

- `root-ca.pem`: Amazon Root CA 1 real (`CN=Amazon Root CA 1`).
- `device.crt.pem`: certificado ECC P-256 del thing `esp32-u4-01`
  (`CN=esp32-u4-01`, curva `secp256r1`).
- `device.key.pem`: clave privada ECC P-256; coincide con la clave pública del
  certificado.
- Se eliminó `PLACEHOLDER_CERTS_NO_USAR.txt`.
- `certs/` sigue ignorado por Git; no se versionó ninguna clave.

### 5.4 Verificación

| Prueba | Resultado |
|---|---|
| Tabla | ACTIVE, claves correctas |
| Thing | existe y tiene el certificado adjunto |
| Certificado | ACTIVE, adjunto al Thing y a `U4-ESP32-Policy` |
| Política | clientId y topics U4 correctos |
| Regla | habilitada, SQL U4, destino `u4_telemetry`, rol `LabRole` |
| Clave/certificado | ECC P-256, `public numbers match: True` |

Evidencias: `evidencias/aws/20261201_m4a_crear_tabla_u4.log`,
`20261201_m4a_crear_thing_cert_u4.log`, `20261201_m4a_crear_regla_u4.log`,
`20261201_m4a_verificacion.log`, `20261201_m4a_certs_verificacion.log` y
`20261201_m4a_cert_key_match.log`.

## 6. M4b — Publicación sintética y build para el ESP32 (01-12-2026)

El AWS CLI no está instalado en este equipo. La publicación se hizo con
`boto3.client("iot-data").publish(...)`, la misma API `iot-data` que usa el CLI,
contra el topic `u4/telemetry/esp32-u4-01`.

### 6.1 JSON publicado

| Campo | Valor |
|---|---|
| `deviceId` | `esp32-u4-01` (igual al del topic) |
| `ts` | milisegundos actuales al momento de publicar |
| `seq` | `1` |
| `rpm` | `1850` |
| `speed` | `62` |
| `temperature` | `87` |
| `voltage` | `13.8` |
| `fuel` | `0` con `capabilities.fuel = false` |
| `vehicleStatus` | `CONECTADO` |
| `engineStatus` | `NORMAL` |
| `hmac` | HMAC-SHA256 con `U4_HMAC_KEY` local; no se imprime la clave |

La cadena canónica fue
`esp32-u4-01|<ts_ms>|1|1850|62|87|13.8|0`. El JSON se validó localmente con
`validate_telemetry.py` antes de publicar.

### 6.2 Resultado en DynamoDB

- El item apareció en `u4_telemetry` con los **12 campos**: `deviceId`, `ts`,
  `seq`, `rpm`, `speed`, `temperature`, `voltage`, `fuel`, `vehicleStatus`,
  `engineStatus`, `capabilities` y `hmac`.
- `capabilities` se guardó como mapa con `rpm`, `speed`, `temperature`,
  `voltage` en `true` y `fuel` en `false`.
- La comparación payload <-> DynamoDB dio `OK (12 campos)`.
- Se borró el item de prueba y la tabla quedó con **0 items**
  (`TABLA LIMPIA OK`).

### 6.3 Build

| Prueba | Resultado |
|---|---|
| `pio run -e stage3` (clean) | SUCCESS 42.86 s |
| RAM | 18.7 % (61 124 B de 327 680 B) |
| Flash | 52.9 % (1 663 301 B de 3 145 728 B) |
| `firmware.bin` | 1 669 872 B |
| Certificados | `root-ca.pem`, `device.crt.pem` y `device.key.pem` incrustados |

### 6.4 Comando de upload y monitor

Desde PowerShell:

```powershell
cd "C:\Users\ATLAS OS\Desktop\inacap\Cuarto semestre\Aplicaciones para IOT\UNIDAD 4\Entregables\codigo\esp32"
& "$env:USERPROFILE\.platformio\penv\Scripts\pio.exe" run -e stage3 -t upload --upload-port COM8
& "$env:USERPROFILE\.platformio\penv\Scripts\pio.exe" device monitor --port COM8 --baud 115200
```

`COM8` es el CP210x del ESP32 detectado con `pio device list`.

Después de que el monitor muestre WiFi, NTP y MQTT conectados, pulsar `x`. La
salida esperada es:

```text
# Prueba sintetica publicada (no es una lectura del vehiculo)
# canonical: esp32-u4-01|<ts_ms>|<seq>|1850|62|87|13.8|0
JSON {"deviceId":"esp32-u4-01","ts":<ts_ms>,"seq":<seq>,"rpm":1850,"speed":62,"temperature":87,"voltage":13.8,"fuel":0,"vehicleStatus":"CONECTADO","engineStatus":"NORMAL","capabilities":{"rpm":true,"speed":true,"temperature":true,"voltage":true,"fuel":false},"hmac":"<64 hex>"}
# MQTT: publicado seq=<seq> en u4/telemetry/esp32-u4-01
```

`<seq>` será `1` en la primera pulsación si la NVS `u4seq` está vacía y luego
incrementa. Si MQTT aún no está listo, en vez de la última línea aparece
`# MQTT: no conectado (...)`; en ese caso esperar y volver a pulsar `x`.

### 6.5 Prueba real del ESP32 con `x`

El usuario grabó el firmware en `COM8` y pulsó `x` con el monitor serie abierto.
La salida confirmó:

```text
# secuencia persistida: 0
# WiFi conectado, IP 192.168.1.12
# NTP sincronizado: 2026-12-01 03:42:05 UTC (epoch 1796096525)
# MQTT: conectado (TLS X.509, heap 33252 B)
# Prueba sintetica publicada (no es una lectura del vehiculo)
# canonical: esp32-u4-01|1796096527717|1|1850|62|87|13.8|0
JSON {"deviceId":"esp32-u4-01","ts":1796096527717,"seq":1,...}
# MQTT: publicado seq=1 en u4/telemetry/esp32-u4-01
```

El item apareció en `u4_telemetry` y se verificó contra la nube:

| Verificación | Resultado |
|---|---|
| 12 campos presentes | OK |
| `deviceId=esp32-u4-01`, `ts=1796096527717`, `seq=1` | OK |
| `rpm/speed/temperature/voltage/fuel` = `1850/62/87/13.8/0` | OK |
| `vehicleStatus/engineStatus` = `CONECTADO/NORMAL` | OK |
| `capabilities` con `fuel=false` y el resto `true` | OK |
| HMAC guardado vs. HMAC recalculado con `U4_HMAC_KEY` | **coinciden** |

El HMAC del ESP32 (`0f54c8…87c0`) coincide exactamente con el recalculado en
Python, así que la clave local y la grabada en el firmware son la misma.

### 6.6 Limpieza

Al terminar cada verificación se borran los items de prueba de
`u4_telemetry`; la tabla debe quedar solo con datos reales.

- Tras la publicación por `iot-data`: item borrado, tabla en 0.
- Tras la publicación real del ESP32 con `x`: item borrado, tabla en 0
  (`TABLA LIMPIA OK`).

## 7. M4c — Lambda y API Gateway (01-12-2026)

| Recurso | Valor |
|---|---|
| Lambda | `u4-api`, Python 3.12, 256 MB, timeout 10 s |
| Rol de la Lambda | `LabRole` |
| Paquete | 3 732 B (`lambda_function.py` + `dynamodb_repo.py`) |
| API Gateway | HTTP API `u4-api`, id `rkamr9kuq5` |
| URL base | `https://rkamr9kuq5.execute-api.us-east-1.amazonaws.com/` |
| Rutas | `GET /api/health`, `GET /api/vehicle/status`, `GET /api/vehicle/history` y `OPTIONS` |
| JWT | `JWT_SECRET_KEY` en variable de entorno de la Lambda |

El secreto JWT se generó aleatorio, se pasó solo como variable de entorno al
ejecutar `deploy_api.py` y quedó guardado en la configuración de la Lambda. No
se imprimió, no se escribió en el repositorio y no se creó `codigo/.env`.

### 7.1 Pruebas contra la nube

| Prueba | Resultado |
|---|---|
| `GET /api/health` sin datos | 200, `status=degraded`, `cloud=ok`, `db=ok`, `mqtt=down` |
| `GET /api/vehicle/status` sin token | 401, “Falta el token de sesion.” |
| `GET /api/vehicle/status` con token inválido | 401, “Token invalido: token ilegible.” |
| `GET /api/vehicle/status` con JWT y tabla vacía | 200, `source=none`, `offline=true` |
| `GET /api/health` con dato fresco | 200, `status=ok`, `mqtt=ok` |
| `GET /api/vehicle/status` con JWT y datos | 200, `source=dynamodb`, `rpm=1850`, `speed=62`, `temperature=87`, `voltage=13.8`, `capabilities.fuel=false` |
| `GET /api/vehicle/history?limit=3` con JWT | 200, lista con el item más reciente primero |
| Limpieza | item sintético borrado; `u4_telemetry` en 0 items |

Para la prueba con datos se publicó un item sintético por `iot-data`, se
consultó la API y luego se borró. El token de prueba se generó en memoria a
partir del secreto leído de la configuración de la Lambda; ni el secreto ni el
token se guardaron en archivos.

Evidencia: `evidencias/aws/20261201_m4c_deploy_api.log` y
`evidencias/aws/20261201_m4c_pruebas_api.log`.

## 8. M4d — Prueba de la app en emulador (01-12-2026)

| Ítem | Valor |
|---|---|
| AVD | `Medium_Phone` (Android 37.1, x86_64) |
| Emulador | `emulator-5554`, headless, GPU `swiftshader_indirect` |
| APK | `app-debug.apk`, 68 975 500 B |
| Instalación | `adb install -r` → `Success` |
| Paquete | `com.example.u4` (`versionName 1.0`) |
| Etiqueta | `U4` |
| Actividad | `com.example.u4/com.example.eva2.MainActivity` |
| Arranque | `COLD`, `TotalTime 7 481 ms` |
| Logcat | sin `FATAL EXCEPTION` ni errores de la app |

La app abrió en la pantalla de login con el logo U4 y los campos RUT y
contraseña. Captura: `evidencias/android/20261201_m4d_login.png`.

Evidencias: `evidencias/android/20261201_m4d_emulator.log`,
`..._m4d_install_apk.log`, `..._m4d_launch.log` y `..._m4d_logcat.txt`.

## 9. 4C-1 — Usuarios, registro/login y throttling (01-12-2026)

| Recurso | Valor |
|---|---|
| Tabla | `u4_users`, clave `rut` (String), `PAY_PER_REQUEST` |
| Atributos | `nombre`, `password_hash`, `salt`, `iterations`, `created_at` |
| Hash | PBKDF2-HMAC-SHA256, sal de 16 B, 600 000 iteraciones |
| JWT | HS256, 12 h, `iss=u4-api`, `sub=rut` |
| Rutas | `POST /api/register`, `POST /api/login` |
| Throttling | login 2 req/s (burst 5); registro 1 req/s (burst 3) |
| Paquete Lambda | 6 455 B (`lambda_function.py`, `dynamodb_repo.py`, `users_repo.py`) |

El RUT se normaliza sin puntos ni guion y con DV en mayúscula. La contraseña
nunca se guarda ni se devuelve en claro; la respuesta pública solo incluye
`id`, `nombre` y `rut`.

### 9.1 Pruebas locales y contra la nube

| Prueba | Resultado |
|---|---|
| Registro válido | 201, usuario en `u4_users` con hash y sal |
| Registro duplicado | 409, “Este RUT ya está registrado.” |
| RUT inválido | 400 |
| Contraseña corta | 400 |
| Login con contraseña incorrecta | 401 |
| Login válido | 200 con `token` y `access_token` iguales |
| Status con token del login | 200, `source=none` con tabla vacía |
| History con token del login | 200, lista vacía |
| Token alterado | 401, “firma invalida” |
| Throttling | 60 logins simultáneos → 51×401 y **9×429** |
| Limpieza | usuario de prueba borrado; `u4_users` sin el RUT de prueba |

Las pruebas locales usan un repositorio falso y no tocan AWS:
`codigo/aws/test_api_lambda.py`. Las pruebas de nube generan el token con el
login real, lo usan en `Authorization: Bearer` y lo redactan en la evidencia.

Evidencias: `evidencias/aws/20261201_4c1_crear_tabla_usuarios.log`,
`..._4c1_deploy_api.log`, `..._4c1_test_api_lambda.log` y
`..._4c1_pruebas_api.log`.

## 10. 4C-2 — URL base y prueba desde la app (01-12-2026)

| Ítem | Valor |
|---|---|
| URL por defecto | `https://rkamr9kuq5.execute-api.us-east-1.amazonaws.com/` |
| Cambio | `SessionStore.DEFAULT_BASE_URL`, ejemplo de ajustes y mensajes de salud |
| Build | `assembleDebug` → `BUILD SUCCESSFUL` |
| Instalación | `adb install -r` → `Success` |
| Registro desde la app | usuario `201234565` creado en `u4_users` (PBKDF2, sin password en claro) |
| Login desde la app | 200; JWT guardado en `u4_session` y pantalla de monitoreo abierta |
| Monitoreo sin datos | `SIN_CONEXIÓN`, `source=none` |
| Monitoreo con dato sintético | `EN VIVO`, `source=dynamodb`, 1850 RPM, 62 km/h, 87 °C, 13.8 V |
| PID no soportado | combustible `N/D` |
| Limpieza | `u4_telemetry` y `u4_users` en 0 items |

El AVD `Medium_Phone` es una imagen `user` sin root y su resolución DNS no
funcionó. Para la prueba se usó un proxy CONNECT local en el host
(`10.0.2.2:8888`): la app resolvió el nombre a través del host y el túnel
mantuvo TLS de extremo a extremo. No se modificó la app ni se instaló una CA;
el proxy se retiró al terminar y la configuración de red del emulador quedó sin
proxy.

Evidencias: `evidencias/android/20261201_4c2_*.png`, `..._4c2_gradle_assembleDebug.log`,
`..._4c2_install_apk.log`, `..._4c2_proxy.log`, `..._4c2_logcat.txt` y
`evidencias/aws/20261201_4c2_*.log`.

## 11. 4D — Alertas sonora y visual (01-12-2026)

| Ítem | Valor |
|---|---|
| Canal | `u4_alerts`, importancia HIGH, sonido del sistema y patrón `[0, 500, 200, 500]` |
| Sonido | `RingtoneManager` reproduce el tono de notificación por defecto |
| Vibración | 500 ms con `VibrationEffect` |
| Notificación | Título y detalle del umbral; se abre como *heads-up* |
| Aviso visual | Banner rojo dentro de la app con botón **Cerrar** |
| Umbrales | temperatura > 90 °C y combustible < 20 % |
| Antirrebote | una alerta cada 60 s; el modo demo usa `force = true` |
| Modo demo | fuerza `capabilities.temperature` o `fuel` para probar aunque el PID sea `N/D` |
| Build | `assembleDebug` → `BUILD SUCCESSFUL` |
| Instalación | `adb install -r` → `Success` |

### 11.1 Pruebas en el emulador

| Prueba | Resultado |
|---|---|
| Temperatura 95 °C | banner “Umbral superado: temperatura 95 °C”, notificación y sonido |
| Combustible 15 % | banner “Umbral superado: combustible 15 %”, notificación y sonido |
| Botón **Probar alerta** | banner de prueba, notificación “Prueba de alerta U4” y sonido |
| Sonido en logcat | 3 × `U4Alert: sonido de alerta reproducido` |
| Canal en `dumpsys notification` | importancia 4, sonido `notification_sound`, vibración activa |
| Permiso de notificaciones | concedido desde la app |

La vibración no se puede capturar en una imagen; se verificó en el canal de
notificación (`mVibrationEnabled=true`) y en la llamada directa a `Vibrator`.
Después de las pruebas se borró el usuario `201234565`, se limpiaron
`u4_telemetry` y `u4_users` (0 items), se limpió el estado de la app y se retiró
el proxy.

Evidencias: `evidencias/android/20261201_4d_gradle_assembleDebug.log`,
`..._4d_alerta_temp.png`, `..._4d_notificacion.png`,
`..._4d_alerta_combustible.png`, `..._4d_alerta_prueba.png`,
`..._4d_logcat.txt`, `..._4d_proxy.log` y `evidencias/aws/20261201_4d_limpieza.log`.

## 12. 4E — Prueba con el vehículo real y datos antiguos (01-12-2026)

| Ítem | Valor |
|---|---|
| Vehículo | encendido, ELM327 en OBD-II, `ELM327 v1.5` confirmado |
| ESP32 | `COM8`, firmware `1.6.0-u4`, WiFi y MQTT conectados |
| Telemetría | secuencias 4 a 19, una cada 10 s |
| RPM reales | 1077 a 1227 RPM en ralentí |
| Temperatura | subió de 45 °C a 64 °C |
| Voltaje | 13.9 a 14.1 V |
| Velocidad | 0 km/h (auto detenido) |
| Combustible | `N/D` (PID no soportado por el vehículo) |
| App | `EN VIVO`, `source=dynamodb`, estado `CONECTADO` |
| Historial | 18 muestras y gráfico de temperatura |
| Auto apagado | último dato 04:35:53; la app pasa a `SIN CONEXIÓN` |

### 12.1 Corrección del estado offline

La primera versión de `to_api_status` devolvía `offline: false` para cualquier
item de DynamoDB. Con el auto apagado, la app seguía mostrando `EN VIVO` con
datos de varios minutos antes.

- El backend ahora marca `offline` cuando el `ts` tiene más de 60 s
  (`STALE_AFTER_MS`); la telemetría llega cada 10 s.
- La app usa `data.timestamp` como “Última actualización” en vez de la hora del
  sondeo.
- `deploy_api.py` conserva el `JWT_SECRET_KEY` ya configurado cuando no existe
  `codigo/.env`, para no sobrescribirlo con una cadena vacía.
- El secreto se regeneró y quedó solo en la variable de entorno de la Lambda;
  no se imprimió ni se versionó. Los tokens anteriores dejaron de ser válidos.

| Prueba | Resultado |
|---|---|
| `test_api_lambda.py` | todas las comprobaciones pasan, incluida la marca de dato antiguo |
| Historial desde la app | 200 con 18 muestras y gráfico |
| Auto apagado | `offline: true`, banner `SIN CONEXIÓN`, última actualización 04:35:53 |
| Limpieza | 18 items borrados de `u4_telemetry`; usuario de prueba eliminado |

Evidencias: `evidencias/android/20261201_4e_monitoreo_vivo.png`,
`..._4e_monitoreo_vivo2.png`, `..._4e_historial_vivo.png`,
`..._4e_monitoreo_auto_apagado.png`, `..._4e_monitoreo_offline.png`,
`..._4e_gradle_assembleDebug.log`, `..._4e_logcat.txt`, `..._4e_proxy.log` y
`evidencias/aws/20261201_4e_test_api_lambda.log`, `..._4e_deploy_api.log`,
`..._4e_prueba_historial.log`, `..._4e_limpieza.log`.

## 13. Pendiente después de 4E

1. Exportar una copia local de la tabla de la Unidad 3 antes de eliminarla. La
   eliminación de recursos antiguos se hace solo con autorización y después de
   validar U4.
2. Completar informe, video y documentación final.

## 14. Evidencias

```
evidencias/
├─ android/
│  ├─ 20261201_gradle_assembleDebug_u4.log
│  ├─ 20261201_m4d_emulator.log
│  ├─ 20261201_m4d_emulator_err.log
│  ├─ 20261201_m4d_install_apk.log
│  ├─ 20261201_m4d_launch.log
│  ├─ 20261201_m4d_logcat.txt
│  ├─ 20261201_m4d_login.png
│  ├─ 20261201_4c2_gradle_assembleDebug.log
│  ├─ 20261201_4c2_install_apk.log
│  ├─ 20261201_4c2_emulator.log
│  ├─ 20261201_4c2_emulator_err.log
│  ├─ 20261201_4c2_proxy.log
│  ├─ 20261201_4c2_login_con_api.png
│  ├─ 20261201_4c2_register_filled.png
│  ├─ 20261201_4c2_after_register.png
│  ├─ 20261201_4c2_login_filled.png
│  ├─ 20261201_4c2_after_login.png
│  ├─ 20261201_4c2_monitoring.png
│  ├─ 20261201_4c2_monitoring_datos.png
│  ├─ 20261201_4c2_logcat.txt
│  ├─ 20261201_4d_gradle_assembleDebug.log
│  ├─ 20261201_4d_proxy.log
│  ├─ 20261201_4d_alerta_temp.png
│  ├─ 20261201_4d_notificacion.png
│  ├─ 20261201_4d_alerta_combustible.png
│  ├─ 20261201_4d_alerta_prueba.png
│  ├─ 20261201_4d_logcat.txt
│  ├─ 20261201_4e_gradle_assembleDebug.log
│  ├─ 20261201_4e_proxy.log
│  ├─ 20261201_4e_monitoreo_vivo.png
│  ├─ 20261201_4e_monitoreo_vivo2.png
│  ├─ 20261201_4e_historial_vivo.png
│  ├─ 20261201_4e_monitoreo_auto_apagado.png
│  ├─ 20261201_4e_monitoreo_offline.png
│  └─ 20261201_4e_logcat.txt
├─ aws/
│  ├─ 20261201_test_api_lambda_u4.log
│  ├─ 20261201_policy_template_u4.log
│  ├─ 20261201_m4a_crear_tabla_u4.log
│  ├─ 20261201_m4a_crear_thing_cert_u4.log
│  ├─ 20261201_m4a_crear_regla_u4.log
│  ├─ 20261201_m4a_verificacion.log
│  ├─ 20261201_m4a_certs_verificacion.log
│  ├─ 20261201_m4a_cert_key_match.log
│  ├─ 20261201_m4b_publicacion_sintetica.log
│  ├─ 20261201_m4b_tabla_limpia.log
│  ├─ 20261201_m4b_esp32_x_verificacion.log
│  ├─ 20261201_m4c_deploy_api.log
│  ├─ 20261201_m4c_pruebas_api.log
│  ├─ 20261201_4c1_crear_tabla_usuarios.log
│  ├─ 20261201_4c1_deploy_api.log
│  ├─ 20261201_4c1_test_api_lambda.log
│  ├─ 20261201_4c1_pruebas_api.log
│  ├─ 20261201_4c2_usuario_app.log
│  ├─ 20261201_4c2_publicacion_demo.log
│  ├─ 20261201_4c2_limpieza.log
│  ├─ 20261201_4d_limpieza.log
│  ├─ 20261201_4e_test_api_lambda.log
│  ├─ 20261201_4e_deploy_api.log
│  ├─ 20261201_4e_prueba_historial.log
│  └─ 20261201_4e_limpieza.log
└─ esp32/
   ├─ 20261201_pio_stage3_u4.log
   ├─ 20261201_m4b_pio_stage3.log
   ├─ 20261201_m4b_upload.log
   ├─ 20261201_m4b_monitor_x.log
   └─ 20261201_validate_telemetry_selftest_u4.log
```

## 15. Commits

M3:

- `d8da9c8` firmware y validador.
- `ddcab8a` infraestructura AWS y Lambda.
- `c11cab3` app Android.
- `572667b` documentación y evidencia.

M4 y 4C/4D:

- `25abbf4` recursos AWS de M4a y certificado real del ESP32.
- `3298f2a` publicación sintética y build de M4b.
- `1c3ba01` publicación real del ESP32 por MQTT.
- `be2fe01` Lambda y API `u4-api`.
- `b223d36` prueba de la app U4 en emulador.
- `1745205` registro/login con `u4_users`, JWT y throttling.
- `f6149df` URL de API Gateway y prueba de registro, login y monitoreo.
- `102788c` alertas sonora y visual.
- Commit de 4E: prueba con el vehículo real, estado offline por antigüedad y
  conservación del secreto JWT en los despliegues.
