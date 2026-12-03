# III. Uso de Microcontrolador, Integrando Sensores y Actuadores

## III.1 Selección del microcontrolador

### III.1.1 Requisitos técnicos

La selección se realizó a partir de los requisitos que impone el proyecto, no de una preferencia de plataforma. El primero es la convivencia de dos enlaces inalámbricos con tecnologías distintas: el adaptador ELM327 de prueba expone un puerto serie mediante Bluetooth Classic (perfil SPP) y la publicación hacia AWS exige una conexión WiFi con TLS. El segundo es la capacidad de ejecutar simultáneamente el ciclo de consulta OBD-II, la pila TCP/IP y la criptografía de la sesión segura sin bloquearse. A ello se suman requisitos eléctricos y de entorno: alimentación de 3,3 V, tolerancia a la temperatura del habitáculo, tamaño reducido para alojar el equipo dentro del vehículo y un costo unitario compatible con una implementación por flota.

@caption Tabla 1. Requisitos técnicos que debe cumplir el microcontrolador.

| Requisito | Valor o condición | Consecuencia |
|---|---|---|
| Radio Bluetooth Classic | Perfil SPP para el ELM327 | Descarta plataformas solo BLE |
| Radio WiFi | 802.11 b/g/n, 2,4 GHz, TLS 1.2 | Descarta microcontroladores sin pila TLS |
| Memoria | Suficiente para TLS + JSON + buffers serie | Descarta SRAM de 2 KB |
| Procesamiento | Dos tareas concurrentes (OBD y red) | Preferible doble núcleo |
| Alimentación | 3,3 V, consumo < 300 mA en pico | Compatible con USB de 5 V |
| Entorno | 0–60 °C en el habitáculo | Módulo industrial o comercial extendido |
| Costo | < USD 15 por unidad | Viabilidad por flota |
| Herramientas | Compilador y bibliotecas maduras | Plataforma con soporte activo |

### III.1.2 Comparación de alternativas

Se compararon cuatro plataformas de uso habitual en proyectos académicos y profesionales. La Tabla 2 resume los parámetros relevantes.

@caption Tabla 2. Comparación de microcontroladores candidatos.

| Criterio | ESP32-WROOM-32 | Arduino Uno R3 | ESP8266 (NodeMCU) | Raspberry Pi Pico W |
|---|---|---|---|---|
| Núcleo | Xtensa LX6 doble, 240 MHz | ATmega328P, 16 MHz | Tensilica L106, 80 MHz | RP2040 doble Cortex-M0+, 133 MHz |
| SRAM / Flash | 520 KB / 4 MB | 2 KB / 32 KB | 80 KB / 4 MB | 264 KB / 2 MB |
| WiFi | 802.11 b/g/n integrado | No (requiere shield) | 802.11 b/g/n integrado | 802.11n integrado |
| Bluetooth Classic | Sí, 4.2 BR/EDR y BLE | No | No | No en el SDK oficial (solo BLE) |
| TLS nativo | mbedTLS | No | mbedTLS con restricciones | Limitado |
| ADC | 18 canales, 12 bits | 6 canales, 10 bits | 1 canal, 10 bits | 3 canales, 12 bits |
| Consumo en transmisión | ~240 mA | ~50 mA | ~170 mA | ~90 mA |
| Precio referencial | ~USD 8 | ~USD 25 | ~USD 6 | ~USD 6 |
| ¿Cumple? | Sí | No | No | No |

### III.1.3 Justificación

El criterio decisivo es el perfil SPP de Bluetooth Classic. El ELM327 del proyecto es un clon que se presenta como puerto serie y solo acepta ese perfil; las plataformas que únicamente implementan BLE —como el SDK oficial de Raspberry Pi Pico W— no pueden establecer el enlace, y el ESP8266 carece de radio Bluetooth. El Arduino Uno, en cambio, no tiene radio y requeriría dos shields (WiFi y Bluetooth), con un costo y un consumo superiores y con una SRAM de 2 KB insuficiente para la pila TLS.

El ESP32-WROOM-32 cumple todos los requisitos: integra WiFi y Bluetooth Classic en el mismo módulo, dispone de 520 KB de SRAM y 4 MB de flash, incorpora mbedTLS y permite separar el ciclo OBD del ciclo de red en dos núcleos. Su ecosistema —Arduino framework sobre PlatformIO, con PubSubClient y ArduinoJson— está maduro y permitió construir un firmware modular y reproducible. El módulo opera en el rango comercial de temperatura y su antena impresa evita conectores externos, lo que simplifica el encapsulado.

Una limitación relevante es la coexistencia de radios: el Bluetooth Classic y el WiFi comparten el transceptor de 2,4 GHz, de modo que el escaneo del ELM327 degrada temporalmente el handshake TLS. El firmware lo resuelve elevando el tiempo de espera del handshake a 40 s y ejecutando el escaneo antes de abrir la sesión MQTT. La alimentación se resuelve con una fuente USB de 5 V —batería portátil o adaptador de 12 V a 5 V—; el ESP32 nunca se conecta directamente a los 12 V del vehículo, y el ELM327 se alimenta desde el pin 16 del conector OBD-II.

## III.2 Integración de sensores

### III.2.1 Sensores del vehículo a través de OBD-II

En este proyecto los sensores no se instalan sobre el motor: se reutilizan los sensores originales del vehículo, que la unidad de control del motor (ECU) publica en el bus de diagnóstico. El ELM327 actúa como interfaz física y de protocolo entre el conector OBD-II y el ESP32, y este último formula las consultas y decodifica las respuestas. La Tabla 3 detalla las magnitudes utilizadas, su identificador de parámetro (PID), la fórmula de conversión y el soporte observado en el vehículo de prueba.

@caption Tabla 3. Magnitudes OBD-II utilizadas y soporte en el Daihatsu Terios 2007.

| PID | Magnitud | Fórmula de conversión | Unidad | Rango | Soporte |
|---|---|---|---|---|---|
| 010C | Régimen del motor | (A × 256 + B) / 4 | rpm | 0–16 383,75 | Sí |
| 010D | Velocidad del vehículo | A | km/h | 0–255 | Sí |
| 0105 | Temperatura del refrigerante | A − 40 | °C | −40–215 | Sí |
| 0142 | Tensión de la batería | (A × 256 + B) / 1000 | V | 0–65,535 | Sí |
| 012F | Nivel de combustible | A × 100 / 255 | % | 0–100 | No |

El nivel de combustible no está soportado por este vehículo, situación frecuente porque el PID 012F es opcional. El firmware no lo trata como un cero: publica el valor 0 y declara `capabilities.fuel = false`, y la aplicación muestra «N/D». De este modo se distingue una magnitud no disponible de una medición real igual a cero, distinción que la versión anterior del prototipo no hacía.

### III.2.2 Secuencia de lectura y validación de datos

Al iniciar, el firmware sincroniza la hora por NTP —necesaria para que la marca de tiempo sea un epoch válido—, busca el ELM327 por Bluetooth Classic y ejecuta la secuencia de inicialización: `ATZ` para reiniciar el adaptador, `ATE0` para desactivar el eco, `ATI` para identificar la versión y `ATSP0` para seleccionar automáticamente el protocolo. Luego consulta el mapa de PIDs soportados con `0100` y construye la lista de magnitudes disponibles.

Cada ciclo consulta los PIDs activos con una pausa de 100 ms entre comandos y un tiempo de espera de 1,2 s por respuesta. Si una magnitud no se refresca en 4 s, se invalida y pasa a «N/D»; si el motor no responde durante 60 s, se reinicia el enlace Bluetooth con retroceso exponencial entre 3 s y 30 s. Esta política corrige el defecto detectado en la Unidad 3, donde al apagar el motor se conservaba indefinidamente el último valor válido.

Cada lectura se serializa en un JSON que respeta el contrato heredado y se firma con HMAC-SHA256 sobre una cadena canónica que incluye el identificador del dispositivo, la marca de tiempo, el número de secuencia y las cuatro magnitudes. El número de secuencia se persiste en la memoria no volátil del ESP32, de modo que un reinicio no reutiliza valores y el receptor puede rechazar repeticiones.

## III.3 Integración de actuadores

El prototipo no incorpora actuadores cableados al vehículo. La razón es de seguridad y de garantía: intervenir el arnés o los circuitos del motor para accionar un relé o una sirena excede el alcance de una solución de monitoreo y podría afectar el funcionamiento del vehículo. En consecuencia, el actuador del sistema es el teléfono del usuario, que recibe la telemetría y materializa la respuesta ante una condición anómala mediante cuatro canales simultáneos.

@caption Tabla 4. Actuadores implementados en la aplicación móvil.

| Actuador | Tecnología | Disparador | Comportamiento |
|---|---|---|---|
| Altavoz | `RingtoneManager` sobre canal de notificación | Temperatura > 90 °C o combustible < 20 % | Reproduce el tono del sistema |
| Vibrador | `VibrationEffect` de 500 ms | Mismo disparador | Patrón [0, 500, 200, 500] ms |
| Notificación | `NotificationCompat` con importancia alta | Mismo disparador | Aviso emergente (*heads-up*) |
| Aviso visual | Componente Compose en la pantalla de monitoreo | Mismo disparador | Banner rojo con botón «Cerrar» |

La selección del teléfono como actuador se justifica por tres razones. Primero, el teléfono ya forma parte de la solución —es la interfaz de usuario— y no requiere hardware adicional. Segundo, ofrece estímulos redundantes (sonido, vibración y aviso visual) que aumentan la probabilidad de que el conductor perciba la alerta en un contexto de ruido y movimiento. Tercero, mantiene intacta la electrónica del vehículo y, por tanto, su garantía.

Los umbrales se fijaron en 90 °C para la temperatura del refrigerante y 20 % para el nivel de combustible, con un antirrebote de 60 s para evitar repeticiones. El modo demostración permite forzar una lectura y disparar la alerta sin esperar la condición real, lo que facilita la validación en el emulador. Una implementación productiva debería incorporar histéresis configurable por tipo de vehículo y un registro de eventos con acuse de recibo del operador.

## III.4 Esquema de conexión

La Figura 1 presenta el esquema de conexión del sistema. El vehículo aporta alimentación al ELM327 a través del pin 16 del conector OBD-II y masa por los pines 4 y 5; el adaptador se comunica con el ESP32 por Bluetooth Classic, sin conexión física. El ESP32 se alimenta por USB desde una batería portátil o un adaptador de 12 V a 5 V y se conecta a la red WiFi del recinto, desde donde alcanza AWS IoT Core. El teléfono accede a la API por HTTPS.

![Figura 1. Esquema de conexión del sistema: vehículo, ELM327, ESP32, red WiFi, AWS y aplicación móvil.](informe/img/esquema_conexion.png)

El montaje no requiere soldadura ni intervención del arnés: el ELM327 se enchufa en el conector de diagnóstico y el ESP32 se alimenta por USB. El conector OBD-II entrega 12 V permanentes, incluso con el motor detenido, por lo que el adaptador queda energizado mientras esté conectado; en una instalación definitiva conviene alimentar el conjunto desde una fuente conmutada de 12 V a 5 V protegida con fusible y añadir un interruptor o un temporizador para evitar el consumo en reposo.

## III.5 Pruebas y validación

La validación se organizó en cuatro niveles: contrato y compilación, integración del enlace OBD, integración con AWS y prueba de campo con el vehículo. La Tabla 5 resume los resultados de los dos primeros niveles.

@caption Tabla 5. Pruebas de hardware, firmware y contrato de datos.

| ID | Prueba | Resultado obtenido |
|---|---|---|
| L1 | Compilación del firmware (`pio run -e stage3`) | Correcta, sin errores ni advertencias críticas |
| L3 | Validador del contrato JSON y de la HMAC | Acepta el JSON válido y rechaza alteraciones |
| E1 | Conexión WiFi y sincronización NTP | Conectado en 2,4 GHz, hora UTC válida |
| E2 | Búsqueda del ELM327 por Bluetooth | Un dispositivo encontrado por nombre y COD 0x001F00 |
| E3 | Mapa de PIDs soportados | 010C, 010D, 0105 y 0142 disponibles; 012F no soportado |
| E4 | JSON sintético con HMAC | Estructura y firma válidas |
| E5 | Publicación MQTT/TLS | `seq` publicado en `u4/telemetry/esp32-u4-01` |
| E6 | Reconexión tras corte de WiFi | Reintenta con retroceso y vuelve a publicar |
| E7 | Reconexión tras desconectar el ELM327 | Reinicia el enlace sin bloquear el firmware |
| E8 | PID no soportado | Combustible 0 con `capabilities.fuel = false`; la app muestra «N/D» |

La prueba de campo se realizó con el motor encendido. El adaptador se identificó como `ELM327 v1.5` y el protocolo negociado fue `ISO 15765-4 CAN (11 bit, 500 kbps)`. Se recibieron dieciséis muestras consecutivas —secuencias 4 a 19— con un intervalo de 10 s. El régimen se mantuvo entre 1077 y 1227 rpm en ralentí, la temperatura del refrigerante subió de 45 °C a 64 °C, la tensión se mantuvo entre 13,9 V y 14,1 V y la velocidad fue 0 km/h, coherente con el vehículo detenido. El nivel de combustible permaneció en «N/D».

Los resultados confirman que la integración de sensores y actuadores cumple los requisitos: las magnitudes se leen de forma estable, el contrato se respeta, la firma permite detectar alteraciones y el teléfono responde a los umbrales configurados. La principal limitación observada es la cobertura de PIDs del vehículo, que depende del fabricante y no del prototipo.
