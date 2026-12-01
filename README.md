# EVA3 Unidad 4 — Telemetría OBD-II en AWS IoT

Entregable de la Unidad 4: ESP32 que lee datos OBD-II reales de un ELM327 y los
publica en AWS IoT Core; una regla los guarda en DynamoDB y una API serverless
los sirve a la app Android, que además alerta al conductor (sonido + pantalla).

> Este repositorio es una copia de trabajo de la entrega. La carpeta de la
> Unidad 3 se conserva aparte como referencia y no se modifica.

## Estructura

```
codigo/
  android/          app Kotlin (Jetpack Compose)
  esp32/            firmware PlatformIO + certificados (no versionados)
  aws/              scripts de infraestructura + Lambda de la API
    lambda/api/     handler + dynamodb_repo.py (paquete autocontenido)
  tools/            validador del JSON de telemetría + modelos
docs/               documentación técnica
evidencias/         capturas y logs de las pruebas
informe/            informe final (informe/referencia/ no se versiona)
video/              material del video
PROGRESO.md         bitácora por etapas con evidencia
```

## Requisitos

- Python 3.11+ con `boto3` (scripts AWS) y `cryptography` (certificados).
- PlatformIO (`pio`) para el firmware.
- JDK 17 + Android SDK para la app.
- Credenciales temporales de AWS Academy en `~/.aws/credentials`.

## Puesta en marcha

```powershell
# 1. Secretos del firmware: copiar la plantilla y completar
Copy-Item codigo\esp32\src\secrets.example.h codigo\esp32\src\secrets.h

# 2. Certificados del thing (crea thing, política y certificado)
python codigo\aws\setup_esp32_thing.py --ecc

# 3. Infraestructura
python codigo\aws\setup_iot_rule.py     # regla IoT -> DynamoDB
python codigo\aws\deploy_api.py         # Lambda + API Gateway

# 4. Firmware
cd codigo\esp32
pio run -e stage3 -t upload --upload-port COM8

# 5. App
cd ..\android
.\gradlew.bat :app:assembleDebug
```

## Verificación sin hardware

```powershell
# Contrato del JSON (autotest + archivo)
python codigo\tools\validate_telemetry.py --selftest

# Lambda y contrato de la API, con repositorio falso
python codigo\aws\test_api_lambda.py
```

## Configuración

| Dato | Dónde | Valor |
|---|---|---|
| Cuenta AWS | `codigo/aws/*.py` | `<ID_CUENTA>` |
| Endpoint IoT Core | `codigo/esp32/src/config.h` | `<ENDPOINT_IOT>` |
| WiFi | `codigo/esp32/src/secrets.h` (ignorado) | `<WIFI_SSID>` |
| Clave HMAC | `codigo/esp32/src/secrets.h` (ignorado) | no se versiona |
| Secreto JWT | variable de entorno / `codigo/.env` (ignorado) | no se versiona |

## Seguridad

- `secrets.h`, `.env`, `local.properties`, `*.pem`, `*.key` y `certs/` están
  ignorados por Git.
- No se versionan certificados ni claves: se regeneran con los scripts.
- El repositorio no tiene remoto; nada se publica fuera del equipo.
