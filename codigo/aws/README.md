# AWS IoT Core y DynamoDB — EVA3

Cuenta de laboratorio: `<ID_CUENTA>` (visible como `7126-4317-8940`).
Región: `us-east-1`.
Endpoint IoT: `<ENDPOINT_IOT>`.

## 1. Credenciales

AWS Academy Vocareum entrega credenciales temporales. En el panel del laboratorio:

1. Abrir **AWS Details** → **AWS CLI**.
2. Copiar `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY` y `AWS_SESSION_TOKEN`.
3. Pegarlas en `~/.aws/credentials` de la Raspberry o exportarlas en la sesión.

No crear usuarios IAM ni commitear estas credenciales. Caducan al cerrar el laboratorio.

## 2. Crear la tabla DynamoDB

Desde CloudShell o desde la Raspberry con AWS CLI:

```bash
bash aws/create_table.sh
```

La tabla se llama `eva3_telemetry`:

| Atributo | Tipo | Rol |
|---|---|---|
| `deviceId` | S | Partition key |
| `ts` | N | Sort key (epoch ms) |

## 3. Crear y adjuntar la política IoT

```bash
aws iot create-policy \
  --policy-name EVA3-Pi-Policy \
  --policy-document file://aws/iot-policy.json \
  --region us-east-1

CERT_ARN=$(aws iot list-thing-principals \
  --thing-name RASPBERRYpi \
  --query 'principals[0]' --output text --region us-east-1)

aws iot attach-policy \
  --policy-name EVA3-Pi-Policy \
  --target "${CERT_ARN}" \
  --region us-east-1
```

Si el Thing se llama distinto, listar primero:

```bash
aws iot list-things --region us-east-1
```

## 4. Quitar la política antigua (mínimo privilegio)

La política original solo permitía `sdk/test/*`. Si ya no se usa:

```bash
aws iot list-attached-policies --target "${CERT_ARN}" --region us-east-1
aws iot detach-policy --policy-name <POLITICA_ANTIGUA> --target "${CERT_ARN}" --region us-east-1
```

## 5. Probar publicación y suscripción

En una terminal:

```bash
mosquitto_sub \
  --cafile certs/AmazonRootCA1.pem \
  --cert certs/RASPBERRYpi.cert.pem \
  --key certs/RASPBERRYpi.private.key \
  -h <ENDPOINT_IOT> \
  -p 8883 -i eva3-pi-gateway -t 'eva3/#' -v
```

En otra:

```bash
mosquitto_pub \
  --cafile certs/AmazonRootCA1.pem \
  --cert certs/RASPBERRYpi.cert.pem \
  --key certs/RASPBERRYpi.private.key \
  -h <ENDPOINT_IOT> \
  -p 8883 -i eva3-pi-gateway -t 'eva3/test' -m '{"ok":true}'
```

También se puede usar el cliente MQTT de la consola de AWS IoT Core → **MQTT test client**.

## 6. Verificar DynamoDB

```bash
aws dynamodb scan --table-name eva3_telemetry --max-items 5 --region us-east-1
```

## 7. Certificado propio del ESP32 (Etapa 3)

El ESP32 no reutiliza el certificado de la Raspberry: tiene su propio thing,
política y certificado.

1. En AWS Academy → **AWS Details** → **AWS CLI**, copiar las credenciales
   temporales y cargarlas en la sesión de PowerShell:

   ```powershell
   $env:AWS_ACCESS_KEY_ID="..."
   $env:AWS_SECRET_ACCESS_KEY="..."
   $env:AWS_SESSION_TOKEN="..."
   ```

2. Ejecutar el script (usa el Python del venv, que ya trae boto3):

   ```powershell
   python codigo\aws\setup_esp32_thing.py --ecc --force
   ```

   `--ecc` emite una clave ECC P-256: con Bluetooth Classic activo el ESP32
   tiene ~55 KB de heap y el handshake RSA-2048 no cabe
   (`MBEDTLS_ERR_SSL_ALLOC_FAILED`). `--force` reemplaza el certificado de
   prueba si ya existía.

   Crea la política `EVA3-ESP32-Policy` (conexión solo para `esp32-eva3-01`,
   publicación/suscripción en `eva3/*`), el thing `esp32-eva3-01` y un
   certificado nuevo. Guarda `esp32/certs/device.crt.pem` y
   `esp32/certs/device.key.pem`.

3. Recompilar y subir:

   ```powershell
   pio run -e stage3 -t upload --upload-port COM8
   ```

4. Verificar en **AWS IoT Core → MQTT test client**, suscripción a
   `eva3/telemetry/#`. El ESP32 debe publicar cada 10 s.

## 8. Regla IoT -> DynamoDB (Etapa 4A)

Guarda cada mensaje publicado en `eva3/telemetry/<deviceId>` como un item de la
tabla `eva3_telemetry` (claves `deviceId` + `ts`).

```powershell
python codigo\aws\setup_iot_rule.py
```

- Regla: `eva3_telemetry_a_dynamodb`
- SQL: `SELECT deviceId, ts, seq, rpm, speed, temperature, voltage, fuel,
  vehicleStatus, engineStatus, capabilities, hmac FROM 'eva3/telemetry/+'`
- Rol: `LabRole` si confía en `iot.amazonaws.com`; si no, crea
  `EVA3-IoT-DynamoDB-Role` con `dynamodb:PutItem` sobre la tabla.

El item resultante tiene la misma forma que ya lee `dynamodb_repo.py`, así que
la API y la app no necesitan cambios.

**Desplegado el 30-11-2026:** regla `eva3_telemetry_a_dynamodb` activa con
`LabRole`. Verificado de dos formas: un mensaje de prueba con
`deviceId=eva3-rulecheck` y el JSON sintético del propio ESP32 (comando `x`,
`seq=1363`). En ambos casos el item llegó a DynamoDB con todos los campos,
`capabilities` como `Map` de `BOOL` y el `hmac` intacto; los items de prueba se
borraron después.

## 9. API de lectura en Lambda + API Gateway (Etapa 4B)

```powershell
python codigo\aws\deploy_api.py
```

Crea o actualiza:

- Función Lambda `eva3-api` con el código de `aws/lambda/api/`.
- HTTP API `eva3-api` con las rutas:
  - `GET /api/health`
  - `GET /api/vehicle/status`
  - `GET /api/vehicle/history?limit=50`

Al final imprime la URL base (`https://<id>.execute-api.us-east-1.amazonaws.com/`)
que se configura en la app Android (Ajustes → URL del servidor).

Detalles:

- El código empaqueta `codigo/aws/lambda/api/dynamodb_repo.py`, así que el contrato
  item -> JSON es exactamente el mismo que usa Flask.
- El JWT se valida con HS256 usando `JWT_SECRET_KEY` de la variable de entorno o `codigo/.env`,
  que se copia a la variable de entorno de la función (no se imprime).
- Prueba local sin AWS: `python codigo\aws\test_api_lambda.py`.

**Desplegado el 30-11-2026:** función `eva3-api` (Python 3.12) + HTTP API
`m3llbzhzzi`. URL base:

```
https://m3llbzhzzi.execute-api.us-east-1.amazonaws.com/
```

Verificado: `/api/health` → 200; `/api/vehicle/status` sin token → 401; con JWT
→ 200 con los 11 campos del contrato y `source: dynamodb`; `/api/vehicle/history`
→ 200 con lista ordenada por `ts`.

Ojo: la app todavía hace `POST /api/login` contra Flask. Cambiar su URL base al
API Gateway **antes** de la Etapa 4C deja el login sin backend, porque esas rutas
solo existen en la Lambda a partir de 4C.

## Notas

- Si `PAY_PER_REQUEST` no está permitido, `create_table.sh` reintenta con capacidad provisionada 5/5.
- La Raspberry escribía directo en DynamoDB con `boto3`; desde la Etapa 4 lo
  hace la regla de IoT, sin pasar por la Raspberry.
- Los certificados (`*.pem`, `*.key`) están en `aws/certs/` y están ignorados por Git.
