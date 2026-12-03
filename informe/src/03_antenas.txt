# IV. Empleo de Antenas Inalámbricas

## IV.1 Selección de antenas

El sistema utiliza dos enlaces inalámbricos con funciones distintas. El primero, de corto alcance, conecta el ESP32 con el ELM327 dentro del habitáculo y debe transportar comandos AT y respuestas de texto con baja latencia. El segundo, de mayor alcance, conecta el ESP32 con AWS IoT Core a través de la red WiFi del recinto y debe sostener una sesión TLS con un volumen de datos bajo pero constante.

@caption Tabla 6. Comparación de tecnologías inalámbricas evaluadas.

| Tecnología | Alcance típico | Velocidad | Consumo | Topología | Idoneidad para el proyecto |
|---|---|---|---|---|---|
| Bluetooth Classic 2.1+EDR | 10–100 m | 1–3 Mbps | Medio | Punto a punto (SPP) | Seleccionada para el enlace con el ELM327 |
| Bluetooth Low Energy | 10–50 m | ~1 Mbps | Muy bajo | Punto a punto o estrella | Descartada: el ELM327 no expone GATT |
| WiFi 802.11 b/g/n 2,4 GHz | 30–100 m | 11–72 Mbps | Alto | Infraestructura | Seleccionada para el enlace con AWS |
| LoRa | 2–15 km | 0,3–50 kbps | Muy bajo | Estrella | Descartada: requiere gateway y no hay infraestructura |
| LTE-M / NB-IoT | Cobertura celular | 0,1–0,4 Mbps | Medio | Celular | Descartada por costo de SIM; recomendada para flotas |

La selección del Bluetooth Classic no es una preferencia técnica, sino una restricción del adaptador: el ELM327 implementa el perfil de puerto serie (SPP) y no expone un servicio GATT, de modo que un enlace BLE no podría transportar los comandos AT. La alternativa habría sido reemplazar el adaptador por un modelo BLE, lo que implicaría cambiar también el firmware y el conjunto de comandos, sin beneficio funcional para el proyecto.

Para el enlace con la nube se eligió WiFi en la banda de 2,4 GHz. La banda de 5 GHz ofrece mayor ancho de banda, pero reduce el alcance y la penetración en interiores, y el volumen de telemetría —un mensaje de aproximadamente 400 bytes cada 10 s— no requiere capacidad adicional. La antena impresa del módulo ESP32-WROOM-32 evita conectores externos y permite alojar el equipo en una caja de material no metálico, con un alcance medido suficiente para cubrir el habitáculo y el recinto de prueba.

La limitación principal es la coexistencia: ambos enlaces comparten el transceptor de 2,4 GHz, por lo que el escaneo Bluetooth reduce temporalmente el rendimiento del WiFi. El firmware lo mitiga ordenando las operaciones —primero el enlace OBD, después la sesión MQTT— y ampliando el tiempo de espera del handshake TLS a 40 s.

## IV.2 Integración con el microcontrolador

La integración física se resuelve con el módulo ESP32-WROOM-32 montado sobre una placa de desarrollo. El módulo incluye la antena impresa, el oscilador y la memoria flash; la placa aporta el regulador de 3,3 V, el puerto USB y el botón de carga. No se utilizó antena externa ni conector U.FL: la ganancia de la antena integrada es suficiente para las distancias involucradas y evita una perforación en el encapsulado.

El procedimiento de integración fue el siguiente:

1. Verificar que la placa de desarrollo entregue 3,3 V estables y que el puerto USB soporte la corriente de transmisión del módulo.
2. Compilar el firmware con PlatformIO y flashearlo por USB; el proyecto usa la partición `huge_app` porque la imagen con WiFi y mbedTLS supera la partición por defecto.
3. Sincronizar la hora por NTP antes de habilitar la publicación, ya que el contrato exige una marca de tiempo epoch.
4. Iniciar el Bluetooth Classic en modo maestro, con el nombre local `ESP32-U4`, y buscar el adaptador por nombre (`OBD*`, `ELM*`) o por clase de dispositivo `0x001F00`, sin fijar la dirección MAC, porque el clon puede cambiarla entre encendidos.
5. Abrir el canal SPP y ejecutar la secuencia de inicialización del ELM327; este clon abre el canal sin autenticación, por lo que no se usan PIN.
6. Conectar el WiFi en modo estación, abrir la sesión MQTT sobre TLS en el puerto 8883 con el certificado del dispositivo y publicar el estado `online` como mensaje retenido.

El adaptador y el ESP32 quedan a menos de un metro de distancia dentro del vehículo, por lo que el enlace Bluetooth opera con una intensidad de señal alta y sin pérdidas apreciables. La ubicación del ESP32 debe evitar el metal del tablero y mantener la antena separada del chasis, recomendación que se verificó durante la prueba de campo.

## IV.3 Configuración y programación

El firmware organiza el trabajo en dos tareas: una consulta el bus OBD y construye la telemetría, y la otra mantiene la conexión con AWS. El ciclo de publicación se ejecuta cada 10 s y solo si la hora está sincronizada. Antes de publicar se construye la cadena canónica, se calcula la HMAC y se serializa el JSON.

```cpp
sequenceNumber++;
sequencePrefs.putUInt("seq", sequenceNumber);
const Telemetry telemetry = readSensors(sequenceNumber);
const uint64_t ts = nowEpochMs();
const String canonical = buildCanonicalPayload(telemetry, ts);
const String hmac = computeHmacHex(canonical);
const String payload = buildTelemetryJson(telemetry, ts, hmac);

flushBuffer();
const bool published = mqttClient.publish(TOPIC_TELEMETRY, payload.c_str());
if (!published) {
  telemetryBuffer.push(payload);   // se reintenta en el próximo ciclo
}
```

La cadena canónica tiene el formato `deviceId|ts|seq|rpm|speed|temperature|voltage|fuel` y se firma con HMAC-SHA256 usando mbedTLS. La Figura 1 de la sección III.4 muestra el recorrido completo de los datos.

La conexión MQTT utiliza PubSubClient con un buffer de 1024 bytes, keepalive de 30 s y tiempo de espera de socket de 10 s. Si la conexión se cae, el firmware reintenta con retroceso exponencial entre 3 s y 30 s, y conserva hasta ocho mensajes en un buffer circular para publicarlos cuando la sesión se restablece. El estado `online` se publica como mensaje retenido en `u4/status/esp32-u4-01`, de modo que un suscriptor que se conecte después recibe inmediatamente la última disponibilidad conocida.

En el lado de AWS, la regla `u4_telemetry_a_dynamodb` filtra el tópico `u4/telemetry/+` y escribe un ítem por mensaje en la tabla `u4_telemetry`, cuya clave es `deviceId` (cadena) y `ts` (número). La regla usa una lista explícita de campos: un atributo nuevo no llega a la tabla salvo que se actualice la regla de forma deliberada, lo que protege el esquema ante cambios accidentales del firmware.

## IV.4 Consideraciones de seguridad

La seguridad se abordó en cuatro planos: identidad del dispositivo, integridad del dato, autenticación del usuario y protección de secretos. La Tabla 7 resume las amenazas consideradas y el control implementado.

@caption Tabla 7. Amenazas, controles implementados y mejoras sugeridas.

| Amenaza | Control implementado | Mejora sugerida |
|---|---|---|
| Suplantación del dispositivo | Certificado X.509 ECC P-256 y política IoT que restringe el `clientId` | Rotación periódica y aprovisionamiento por lote |
| Escucha del tráfico | TLS en el puerto 8883 con la CA raíz de Amazon | TLS 1.3 y cifrado del firmware en reposo |
| Alteración del mensaje | HMAC-SHA256 sobre la cadena canónica | Firma asimétrica con clave en elemento seguro |
| Repetición de mensajes | Número de secuencia persistente y validación de antigüedad | Ventana deslizante y registro de secuencias por dispositivo |
| Acceso no autorizado a la API | JWT HS256 de 12 h y validación de firma y expiración | Refresh tokens y revocación por usuario |
| Fuerza bruta sobre contraseñas | PBKDF2-HMAC-SHA256 con 600 000 iteraciones y sal de 16 B | Segundo factor y detección de intentos por IP |
| Abuso de endpoints | Limitación de 2 req/s en login y 1 req/s en registro | WAF y cuotas por usuario |
| Exposición de secretos | `.gitignore`, variables de entorno y certificados fuera del repositorio | Gestor de secretos administrado |

La política `U4-ESP32-Policy` aplica el principio de mínimo privilegio: autoriza al `clientId` `esp32-u4-01` a conectarse, a publicar en `u4/telemetry/esp32-u4-01` y en `u4/status/esp32-u4-01`, y a suscribirse a los tópicos de comandos y acuses. Un dispositivo con otro identificador no puede conectarse, aunque posea un certificado válido de la misma cuenta.

El secreto de firma de los JWT no reside en el código ni en el repositorio: se inyecta como variable de entorno de la función Lambda y el script de despliegue conserva el valor existente si no se proporciona uno nuevo. La clave privada del certificado del ESP32 vive únicamente en el dispositivo y en el archivo local `secrets.h`, excluido del control de versiones.

Como mejora, se recomienda incorporar un elemento seguro (por ejemplo, ATECC608) para almacenar la clave privada, firmar el firmware y habilitar actualizaciones OTA verificadas; añadir *certificate pinning* en la aplicación; y evaluar AWS IoT Device Defender para detectar desviaciones de comportamiento, como un volumen de mensajes anómalo o conexiones desde ubicaciones inesperadas.
