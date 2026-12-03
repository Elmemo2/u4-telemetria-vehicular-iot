# AWS IoT Core, DynamoDB y Lambda — U4

Flujo de la Unidad 4:

```
ESP32 (OBD-II) --MQTT/TLS 8883--> AWS IoT Core
                                      |
                                      | regla SQL
                                      v
                              DynamoDB u4_telemetry
                                      |
                                      | Lambda u4-api + API Gateway
                                      v
                                app Android
```

## Nombres de los recursos

| Recurso | Nombre |
|---|---|
| Tabla de telemetría | `u4_telemetry` |
| Claves | `deviceId` (String, HASH), `ts` (Number, RANGE) |
| Regla IoT | `u4_telemetry_a_dynamodb` |
| SQL de la regla | `FROM 'u4/telemetry/+'` |
| Thing | `esp32-u4-01` |
| Política IoT | `U4-ESP32-Policy` |
| Lambda | `u4-api` |
| API Gateway | HTTP API `u4-api` |
| Tabla de usuarios (4C-1) | `u4_users` |

## Requisitos

- Credenciales temporales de AWS Academy en el entorno o en
  `~/.aws/credentials`.
- Python con `boto3` y `cryptography`.
- Región `us-east-1`.

## 1. Tabla de telemetría

```powershell
python codigo\aws\setup_aws.py
# o, con AWS CLI:
bash codigo\aws\create_table.sh
```

El script crea `u4_telemetry` con `deviceId` como partition key y `ts` como
sort key. Si `PAY_PER_REQUEST` no está permitido, reintenta con capacidad
provisionada 5/5.

## 2. Thing, política y certificado del ESP32

```powershell
python codigo\aws\setup_esp32_thing.py --ecc
```

El script:

1. Obtiene la cuenta con `sts:GetCallerIdentity`.
2. Lee la plantilla `codigo/aws/iot-policy.json` y sustituye
   `<ID_CUENTA>` y `<CLIENT_ID>` por la cuenta real y `esp32-u4-01`.
3. Crea o actualiza la política `U4-ESP32-Policy`.
4. Crea el thing `esp32-u4-01`.
5. Emite un certificado ECC P-256 y lo deja en `codigo/esp32/certs/`.

La política resultante permite:

- `iot:Connect` solo al clientId `esp32-u4-01`.
- `iot:Publish` / `iot:Receive` en `u4/*`.
- `iot:Subscribe` en `u4/*`.

> La plantilla no se versiona con la cuenta real: el marcador `<ID_CUENTA>` se
> sustituye en ejecución.

## 3. Regla IoT -> DynamoDB

```powershell
python codigo\aws\setup_iot_rule.py
```

La regla `u4_telemetry_a_dynamodb` guarda cada mensaje de `u4/telemetry/+` como
un item de `u4_telemetry`. El `SELECT` es explícito para que un campo nuevo no
entre a DynamoDB sin actualizar la regla a propósito:

```sql
SELECT deviceId, ts, seq, rpm, speed, temperature, voltage, fuel,
       vehicleStatus, engineStatus, capabilities, hmac
FROM 'u4/telemetry/+'
```

El script usa `LabRole` si confía en `iot.amazonaws.com`; si no, crea el rol
`U4-IoT-DynamoDB-Role` con `dynamodb:PutItem` sobre la tabla.

## 4. Lambda y API Gateway

```powershell
$env:JWT_SECRET_KEY = "<secreto-largo-aleatorio>"
python codigo\aws\deploy_api.py
```

`deploy_api.py` empaqueta `lambda_function.py` y `dynamodb_repo.py`, crea o
actualiza la función `u4-api` y la HTTP API `u4-api` con:

| Método | Ruta |
|---|---|
| GET | `/api/health` |
| GET | `/api/vehicle/status` |
| GET | `/api/vehicle/history?limit=50` |

Las rutas de vehículo exigen `Authorization: Bearer <JWT>`. El JWT se valida
con HS256 usando `JWT_SECRET_KEY`, que se guarda como variable de entorno de la
Lambda y nunca se imprime.

En 4C-1 se agregan:

| Método | Ruta |
|---|---|
| POST | `/api/login` |
| POST | `/api/register` |

con la tabla `u4_users` y throttle en API Gateway.

## 5. Verificación local

```powershell
python codigo\aws\test_api_lambda.py
python codigo\tools\validate_telemetry.py --selftest
```

`test_api_lambda.py` inyecta un repositorio falso y comprueba health, 401 sin
token, status, history, token expirado y firma alterada. No toca AWS.

## 6. Verificación con AWS

Con el ESP32 publicando en `u4/telemetry/esp32-u4-01`:

```powershell
aws dynamodb scan --table-name u4_telemetry --max-items 5 --region us-east-1
```

La consola de AWS IoT Core permite suscribirse a `u4/telemetry/#` para ver los
mensajes sin crear un cliente adicional. Si el mensaje aparece en MQTT pero no
en DynamoDB, revisar la regla y el rol; si aparece en DynamoDB pero la API
devuelve `mqtt: down`, el dato es viejo o el `DEVICE_ID` no coincide.

## Seguridad

- No se versionan `secrets.h`, `.env`, certificados ni claves.
- `iot-policy.json` usa marcadores; la cuenta real solo existe en ejecución.
- Los recursos de la Unidad 3 se conservan hasta cerrar la verificación de U4;
  su eliminación se hace al final y solo con autorización.
