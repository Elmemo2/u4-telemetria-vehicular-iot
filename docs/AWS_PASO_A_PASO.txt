# AWS paso a paso — U4

Guía de la infraestructura de la Unidad 4. Los nombres de los recursos son los
de U4; la cuenta y el endpoint se muestran como marcadores para no publicar
datos reales.

## 1. Antes de empezar

| Dato | Valor U4 |
|---|---|
| Región | `us-east-1` |
| Tabla | `u4_telemetry` |
| Regla | `u4_telemetry_a_dynamodb` |
| Thing | `esp32-u4-01` |
| Política | `U4-ESP32-Policy` |
| Lambda / API | `u4-api` |
| Tabla de usuarios | `u4_users` (4C-1) |
| Cuenta | `<ID_CUENTA>` |
| Endpoint IoT | `<ENDPOINT_IOT>` |

Las credenciales de AWS Academy se cargan en el entorno o en
`~/.aws/credentials`. No se guardan en el repositorio.

## 2. Tabla DynamoDB

```powershell
python codigo\aws\setup_aws.py
```

Resultado esperado:

- Tabla `u4_telemetry` activa.
- Partition key `deviceId` (String).
- Sort key `ts` (Number).
- Facturación `PAY_PER_REQUEST` o 5/5 si la cuenta no la permite.

La tabla guarda un item por mensaje. No se migran los datos de la Unidad 3.

## 3. Thing, política y certificado

```powershell
python codigo\aws\setup_esp32_thing.py --ecc
```

El script usa `sts:GetCallerIdentity` para obtener `<ID_CUENTA>`, lee
`codigo/aws/iot-policy.json` y sustituye `<ID_CUENTA>` y `<CLIENT_ID>`.

La política `U4-ESP32-Policy` queda con mínimo privilegio:

```json
{
  "Effect": "Allow",
  "Action": "iot:Connect",
  "Resource": "arn:aws:iot:us-east-1:<ID_CUENTA>:client/esp32-u4-01"
}
```

y permisos de publicación/recepción/suscripción solo en `u4/*`.

El certificado se guarda en `codigo/esp32/certs/` como `device.crt.pem` y
`device.key.pem`. La CA raíz es `AmazonRootCA1.pem`, guardada como
`root-ca.pem`.

## 4. Regla IoT -> DynamoDB

```powershell
python codigo\aws\setup_iot_rule.py
```

La regla `u4_telemetry_a_dynamodb` usa:

```sql
SELECT deviceId, ts, seq, rpm, speed, temperature, voltage, fuel,
       vehicleStatus, engineStatus, capabilities, hmac
FROM 'u4/telemetry/+'
```

y la acción `dynamodbv2.putItem` sobre `u4_telemetry`. El rol es `LabRole` si
confía en `iot.amazonaws.com`; si no, `U4-IoT-DynamoDB-Role`.

Verificación en la consola:

1. IoT Core -> Reglas -> `u4_telemetry_a_dynamodb`.
2. Estado: habilitada.
3. Dinamización: `u4/telemetry/+`.
4. Destino: tabla `u4_telemetry`.

## 5. Lambda y API Gateway

```powershell
python codigo\aws\setup_users.py
$env:JWT_SECRET_KEY = "<secreto-largo-aleatorio>"
python codigo\aws\deploy_api.py
```

`setup_users.py` crea la tabla `u4_users`. El secreto JWT debe ser el mismo en
cada despliegue; si se cambia, los tokens anteriores dejan de valer. Si
`JWT_SECRET_KEY` no está en el entorno ni en `codigo/.env`, `deploy_api.py`
conserva el valor que ya tenga la función en lugar de borrarlo. El script
empaqueta `lambda_function.py`, `dynamodb_repo.py` y `users_repo.py`; crea o
actualiza la función `u4-api` y la HTTP API `u4-api` con las rutas:

- `GET /api/health`
- `POST /api/register`
- `POST /api/login`
- `GET /api/vehicle/status`
- `GET /api/vehicle/history`
- `OPTIONS` para CORS

La URL base resultante (`https://rkamr9kuq5.execute-api.us-east-1.amazonaws.com/`)
es la que usa la app Android por defecto. También se puede cambiar desde la
pantalla de ajustes de la app.

## 6. Usuarios (4C-1)

La tabla `u4_users` se crea con `setup_users.py`:

- Partition key `rut` (String): RUT normalizado, sin puntos ni guion y con DV.
- Atributos `nombre`, `password_hash`, `salt`, `iterations` y `created_at`.
- La contraseña se guarda con PBKDF2-HMAC-SHA256, sal aleatoria de 16 bytes y
  600 000 iteraciones; nunca en claro.

Rutas:

- `POST /api/register`: valida nombre, RUT y contraseña; responde 201 y el
  usuario público, o 409 si el RUT ya existe.
- `POST /api/login`: responde 200 con `token` y `access_token` (JWT HS256 de
  12 h) o 401 si las credenciales son incorrectas.

El secreto JWT se lee de `JWT_SECRET_KEY` en la Lambda; nunca se escribe en el
código. El throttling de API Gateway limita login a 2 req/s (burst 5) y
registro a 1 req/s (burst 3); al superarlo responde 429.

## 7. Prueba punta a punta

1. Grabar el firmware con el certificado real.
2. Encender el vehículo y esperar el escaneo OBD.
3. Publicar desde el monitor serie con `x` o esperar el envío automático.
4. En IoT Core, suscribirse a `u4/telemetry/#` y ver el JSON.
5. En DynamoDB, comprobar el item en `u4_telemetry`.
6. Llamar `/api/health` y `/api/vehicle/status` con el JWT.
7. Abrir la app, iniciar sesión y ver el monitoreo.

`/api/vehicle/status` marca `offline: true` cuando el último dato tiene más de
60 s; la app muestra `SIN CONEXIÓN` y conserva las últimas lecturas. La
telemetría en vivo se publica cada 10 s, así que 60 s equivalen a seis envíos
perdidos.

## 8. Problemas frecuentes

| Síntoma | Causa probable |
|---|---|
| `Not authorized` al conectar | Política no adjunta, clientId o topic incorrecto |
| El mensaje llega a MQTT pero no a DynamoDB | Regla deshabilitada o rol sin `dynamodb:PutItem` |
| `/api/health` devuelve `mqtt: down` | Último dato viejo o `DEVICE_ID` distinto |
| 401 en la app | JWT vencido o `JWT_SECRET_KEY` distinto |
| No aparece el certificado | Se generó en otro thing o no se copió a `certs/` |
| El ELM327 no aparece | Vehículo apagado, adaptador sin alimentación o Bluetooth ocupado |

## 9. Limpieza

Los recursos de la Unidad 3 se conservan hasta validar U4. Antes de eliminarlos
se exporta una copia local de su tabla. La eliminación se hace solo con
autorización y después de comprobar que U4 funciona con datos reales.
