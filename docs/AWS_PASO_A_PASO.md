# AWS paso a paso — DynamoDB e IoT Core (EVA3)

> **Para quién es esta guía:** para que tú crees y expliques la parte de AWS.
> El código de la Raspberry, el ESP32 y Android lo automatiza el agente.
> Tiempo estimado: 25–35 minutos.

## Antes de empezar

- Región: **us-east-1 (Norte de Virginia)**. Verifícala arriba a la derecha en la consola.
- Cuenta del laboratorio: `<ID_CUENTA>` (se ve como `7126-4317-8940`).
- **No crees usuarios ni roles IAM.** AWS Academy ya te da credenciales temporales.
- Certificado y Thing existentes: `RASPBERRYpi`.
- Endpoint IoT: `<ENDPOINT_IOT>`.

### Lo que vas a crear

| Recurso | Nombre | Para qué |
|---|---|---|
| Tabla DynamoDB | `eva3_telemetry` | Guardar la telemetría del ESP32 |
| Política IoT | `EVA3-Pi-Policy` | Permitir que la Raspberry publique/reciba en `eva3/#` |

---

## 1. DynamoDB: entiende el modelo antes de crear la tabla

DynamoDB es una base **NoSQL** de tipo clave-valor/documento. No tiene tablas
relacionales ni `JOIN`; se consulta por claves.

Nuestra tabla guarda lecturas de telemetría:

| Atributo | Tipo | Rol |
|---|---|---|
| `deviceId` | String | **Partition key**: agrupa todos los datos de un dispositivo |
| `ts` | Number | **Sort key**: epoch en milisegundos; ordena por tiempo |
| `seq` | Number | Número de secuencia del ESP32 (anti-replay) |
| `rpm`, `speed`, `temperature`, `voltage`, `fuel` | Number | Métricas simuladas |
| `vehicleStatus`, `engineStatus` | String | Estado del vehículo |
| `hmacValid` | Boolean | Si la firma HMAC era válida |
| `origin` | String | Origen del dato (`esp32`) |

**¿Por qué esta clave?** Con `deviceId = esp32-eva3-01` y `ts` ordenado, podemos
pedir “la última lectura” o “el historial de los últimos 50 datos” sin recorrer
toda la tabla. Es el patrón típico de series de tiempo.

**¿Por qué no RDS para la telemetría?** RDS es relacional y va bien para usuarios
y login; DynamoDB escala mejor para muchas escrituras por segundo y esquema
flexible. Por eso EVA3 mantiene usuarios en RDS y telemetría en DynamoDB.

### 1.1 Crear la tabla en la consola

1. Busca **DynamoDB** en la barra superior.
2. Menú izquierdo → **Tablas** → **Crear tabla**.
3. Completa:
   - **Nombre de la tabla:** `eva3_telemetry`
   - **Clave de partición:** `deviceId` — tipo **String**
   - Marca **Agregar clave de ordenación**: `ts` — tipo **Number**
   - **Configuración de la tabla:** **Configuración predeterminada** (o
     **Capacidad bajo demanda / On-demand**).
   - Cifrado: déjalo por defecto.
4. **Crear tabla** y espera a que el estado sea **Activa**.

> Si el laboratorio no permite “On-demand”, elige **Capacidad aprovisionada**
> con 5 RCU y 5 WCU. Es suficiente para la demo.

### 1.2 Insertar un ítem de prueba

1. Abre la tabla `eva3_telemetry`.
2. Pestaña **Explorar elementos** → **Crear elemento**.
3. En la vista de formulario agrega:

| Atributo | Tipo | Valor |
|---|---|---|
| `deviceId` | String | `esp32-eva3-01` |
| `ts` | Number | el epoch actual en ms (ver abajo) |
| `seq` | Number | `1` |
| `rpm` | Number | `1850` |
| `speed` | Number | `62` |
| `temperature` | Number | `87` |
| `voltage` | Number | `13.8` |
| `fuel` | Number | `72` |
| `vehicleStatus` | String | `CONNECTED` |
| `engineStatus` | String | `NORMAL` |
| `hmacValid` | Boolean | `true` |
| `origin` | String | `esp32` |

Para obtener el epoch en ms, en **CloudShell** ejecuta:

```bash
date +%s%3N
```

Copia ese número en `ts`. Guarda el ítem.

### 1.3 Consultar el ítem

1. En **Explorar elementos**, elige **Consultar**.
2. Partition key: `esp32-eva3-01`.
3. Sort key: `ts` → **Mayor que** → `0`.
4. Deberías ver el ítem insertado.

Esto es exactamente lo que hará la API Flask para mostrar el último dato y el
historial.

### 1.4 ¿Qué mostrar en el video?

- La tabla con estado **Activa**.
- La pestaña **Elementos** con el ítem de prueba.
- Una consulta por `deviceId` ordenada por `ts`.
- Explicar: “partition key agrupa por dispositivo, sort key ordena por tiempo”.

---

## 2. IoT Core: política de mínimo privilegio

El certificado X.509 autentica el dispositivo, pero **no autoriza nada por sí
solo**. La política IoT define qué puede hacer: conectarse con un `clientId`,
publicar en ciertos topics y suscribirse a otros.

Nuestra política permite solo:

- Conectarse como `eva3-pi-gateway` o `eva3-pi-api` (clientes de la Raspberry).
- Publicar y recibir en `eva3/*`.
- Suscribirse a `eva3/*`.

No permite administrar IoT, ni tocar otros topics, ni usar otro clientId.

### 2.1 Crear la política

1. Busca **IoT Core**.
2. Menú izquierdo → **Seguridad** → **Políticas** → **Crear política**.
3. **Nombre:** `EVA3-Pi-Policy`.
4. En **Documento de política**, cambia a la pestaña **JSON** y pega:

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": "iot:Connect",
      "Resource": "arn:aws:iot:us-east-1:<ID_CUENTA>:client/eva3-pi-*"
    },
    {
      "Effect": "Allow",
      "Action": [
        "iot:Publish",
        "iot:Receive"
      ],
      "Resource": "arn:aws:iot:us-east-1:<ID_CUENTA>:topic/eva3/*"
    },
    {
      "Effect": "Allow",
      "Action": "iot:Subscribe",
      "Resource": "arn:aws:iot:us-east-1:<ID_CUENTA>:topicfilter/eva3/*"
    }
  ]
}
```

5. **Crear**.

### 2.2 Adjuntarla al certificado

1. IoT Core → **Seguridad** → **Certificados**.
2. Busca el certificado asociado al Thing `RASPBERRYpi`. Si no lo ves, abre
   **Administrar** → **Objetos** → `RASPBERRYpi` → **Certificados**.
3. Haz clic en el certificado → pestaña **Políticas** → **Adjuntar política**.
4. Selecciona `EVA3-Pi-Policy` → **Adjuntar**.

### 2.3 Quitar la política antigua (mínimo privilegio)

En el mismo certificado, pestaña **Políticas**:

1. Selecciona la política antigua que solo permitía `sdk/test/*`.
2. **Desadjuntar**.

Así el certificado queda solo con `EVA3-Pi-Policy`.

> **No borres el certificado.** La Raspberry ya tiene el `.pem` y el `.key`; si
> lo borras, hay que generar otro y volver a copiarlo a la VM.

### 2.4 Verificar (opcional, en CloudShell)

```bash
CERT_ARN=$(aws iot list-thing-principals \
  --thing-name RASPBERRYpi \
  --query 'principals[0]' --output text --region us-east-1)

echo "$CERT_ARN"

aws iot list-attached-policies \
  --target "$CERT_ARN" \
  --region us-east-1
```

Debe aparecer `EVA3-Pi-Policy`.

### 2.5 ¿Qué mostrar en el video?

- La política `EVA3-Pi-Policy` abierta en JSON.
- El certificado con la política adjunta.
- Explicar: “el certificado autentica; la política autoriza solo `eva3/#` y el
  clientId `eva3-pi-gateway`”.

---

## 3. Probar MQTT

### 3.1 Prueba desde la consola (no usa el certificado de la Pi)

1. IoT Core → **Probar** → **Cliente de pruebas MQTT**.
2. En **Suscribirse a un tema**, escribe `eva3/#` → **Suscribirse**.
3. En **Publicar en un tema**, escribe `eva3/test`, payload `{"ok":true}` →
   **Publicar**.
4. Debes ver el mensaje en la lista de suscripciones.

Esto demuestra que el broker y los topics funcionan. La política del certificado
se prueba en el paso 3.2.

### 3.2 Prueba desde la Raspberry (la hará el agente)

Cuando termines la política, avísame. Yo ejecutaré desde la VM:

```bash
mosquitto_sub \
  --cafile ~/eva3/certs/AmazonRootCA1.pem \
  --cert ~/eva3/certs/RASPBERRYpi.cert.pem \
  --key ~/eva3/certs/RASPBERRYpi.private.key \
  -h <ENDPOINT_IOT> \
  -p 8883 -i eva3-pi-gateway -t 'eva3/#' -v
```

y publicaré desde la consola AWS en `eva3/test`. Si llega el mensaje, el
certificado y la política están bien.

### 3.3 Prueba negativa (para la rúbrica)

Desde la VM, intenta conectarte con otro clientId:

```bash
mosquitto_pub \
  --cafile ~/eva3/certs/AmazonRootCA1.pem \
  --cert ~/eva3/certs/RASPBERRYpi.cert.pem \
  --key ~/eva3/certs/RASPBERRYpi.private.key \
  -h <ENDPOINT_IOT> \
  -p 8883 -i cliente-no-autorizado -t 'eva3/test' -m 'x'
```

Debe fallar o desconectarse: la política solo permite los clientes `eva3-pi-*`.
Eso demuestra mínimo privilegio.

---

## 4. Credenciales para que la Raspberry escriba en DynamoDB

> Esto es **aparte** del certificado. El certificado sirve para MQTT; DynamoDB
> usa credenciales IAM temporales (SigV4).

1. En AWS Academy, abre **AWS Details** → **AWS CLI** → **Show**.
2. Copia `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY` y `AWS_SESSION_TOKEN`.
3. En la VM, ejecuta el script que dejé en `~/eva3/scripts/aws_credentials.sh`:
   te pedirá las tres valores y escribirá `~/.aws/credentials` con permisos `600`.
4. Verifica:

```bash
python3 - <<'PY'
import boto3
print(boto3.client("sts").get_caller_identity())
PY
```

5. Las credenciales caducan al cerrar el laboratorio. Al inicio de cada sesión,
   vuelve a ejecutar el script. El gateway tiene buffer SQLite para no perder
   datos mientras las refrescas.

---

## 5. Guion corto para el video

> “Para la base de datos usé DynamoDB, una base NoSQL. La tabla se llama
> `eva3_telemetry` y usa `deviceId` como partition key y `ts` como sort key.
> Esa combinación me permite consultar la última lectura y el historial de un
> dispositivo sin escanear toda la tabla. La telemetría llega desde el ESP32 por
> MQTT local, la Raspberry la publica en AWS IoT Core por TLS y la escribe en
> DynamoDB con boto3. Los usuarios siguen en RDS porque son datos relacionales.
> En IoT Core creé la política `EVA3-Pi-Policy`, que solo permite el clientId
> `eva3-pi-gateway` y los topics `eva3/#`. El certificado autentica el
> dispositivo y la política limita lo que puede hacer.”

Preguntas que te pueden hacer:

- **¿Por qué DynamoDB y no RDS?** Porque la telemetría es una serie de tiempo con
  muchas escrituras y esquema flexible; RDS se queda para usuarios.
- **¿Qué pasa si se cae AWS?** El gateway guarda en SQLite y reintenta; la API
  responde con caché y marca `degraded`.
- **¿Cómo evitas que un dispositivo lea datos de otro?** La ACL local y la
  política IoT limitan los topics; además se valida `deviceId` y HMAC.
- **¿Cómo proteges las credenciales?** No se commitean, están en `.env` y
  `~/.aws/credentials` con permisos `600`, y caducan.

---

## 6. Solución de problemas

| Síntoma | Causa probable | Solución |
|---|---|---|
| `AccessDeniedException` en DynamoDB | Credenciales expiradas o región incorrecta | Refresca AWS Academy y usa `us-east-1` |
| `Not authorized` al conectar MQTT | Política no adjunta, clientId o topic incorrecto | Revisa la política y el `-i eva3-pi-gateway` |
| No aparece el certificado | Está en otro Thing | IoT Core → Objetos → `RASPBERRYpi` → Certificados |
| La tabla no aparece | Región equivocada | Cambia a `us-east-1` |
| `ResourceAlreadyExistsException` | La tabla o política ya existe | Continúa; no la crees de nuevo |
| Error al crear tabla On-demand | Restricción del laboratorio | Usa capacidad aprovisionada 5/5 |

---

## 7. Checklist

Marca cada paso cuando lo termines:

- [x] Tabla `eva3_telemetry` creada y **Activa**.
- [x] Ítem de prueba insertado y consultado por `deviceId` + `ts` (telemetría real).
- [x] Política `EVA3-Pi-Policy` creada con el JSON.
- [x] Política adjuntada al certificado de `RASPBERRYpi`.
- [x] Política antigua `RASPBERRYpi-Policy` eliminada (ya no estaba en uso).
- [ ] Mensaje de prueba recibido en el cliente MQTT de la consola (opcional).
- [x] Prueba desde la Raspberry: TLS 8883 y mensaje de ida y vuelta.
- [x] Credenciales cargadas en la VM y escritura real en DynamoDB.

Cuando termines, avísame con lo que viste en cada paso. Yo verifico y sigo con
el gateway, la API y Android.
