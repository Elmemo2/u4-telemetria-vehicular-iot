# Progreso — Unidad 4

Bitácora del entregable de la Unidad 4. La carpeta `codigo APK y extras` de la
Unidad 3 se conserva intacta como referencia y no forma parte de este
repositorio.

- **Repositorio:** `UNIDAD 4/Entregables`, rama `main`, sin remoto.
- **Alcance:** firmware ESP32 + AWS + API + app Android + documentación.
- **Estado:** M1, M2 y M3 cerrados; M4 (recursos AWS nuevos y pruebas reales)
  pendiente.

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
| Usuarios | `u4_users` (se implementa en 4C-1) |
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

## 5. Pendiente para M4

1. Crear los recursos AWS nuevos: tabla `u4_telemetry`, thing
   `esp32-u4-01`, política `U4-ESP32-Policy`, certificado, regla
   `u4_telemetry_a_dynamodb`, Lambda/API `u4-api`.
2. Reemplazar los certificados de relleno por los reales y verificar
   `ESP32 -> IoT Core -> regla -> u4_telemetry` con un mensaje sintético.
3. 4C-1: tabla `u4_users`, rutas `/api/login` y `/api/register`, hash
   compatible, JWT en variable de entorno y throttle en API Gateway.
4. Cambiar la URL base de la app y probar registro, login, status e historial.
5. Alertas sonora y visual en `AlertManager` y pantalla de monitoreo.
6. Pruebas con el vehículo real y evidencia con nombres U4.
7. Exportar una copia local de la tabla de la Unidad 3 antes de eliminarla. La
   eliminación de recursos antiguos se hace solo con autorización y después de
   validar U4.

## 6. Evidencias

```
evidencias/
├─ android/20261201_gradle_assembleDebug_u4.log
├─ aws/20261201_test_api_lambda_u4.log
├─ aws/20261201_policy_template_u4.log
└─ esp32/
   ├─ 20261201_pio_stage3_u4.log
   └─ 20261201_validate_telemetry_selftest_u4.log
```

## 7. Commits M3

- `d8da9c8` firmware y validador.
- `ddcab8a` infraestructura AWS y Lambda.
- `c11cab3` app Android.
- El commit de documentación incluye este archivo.
