# Conclusiones

El trabajo permitió comprobar que es posible construir una solución de telemetría vehicular completa con componentes de bajo costo y servicios gestionados, y que esa solución es factible de implementar en entornos industriales concretos. La arquitectura final elimina la pasarela que en la Unidad 3 constituía un punto único de falla: el ESP32 publica directamente en AWS IoT Core, una regla escribe en DynamoDB y una API serverless entrega los datos a la aplicación móvil. La reducción de componentes intermedios simplifica la operación, disminuye el costo y mejora la disponibilidad.

Respecto de la selección del microcontrolador, el ESP32 se justificó por una restricción difícil de sustituir: el adaptador ELM327 utiliza el perfil SPP de Bluetooth Classic, que las plataformas solo BLE no pueden establecer. A ello se suman la memoria suficiente para TLS, el doble núcleo para separar la adquisición de la red y un ecosistema maduro. La comparación con Arduino, ESP8266 y Raspberry Pi Pico W mostró que las alternativas fallan en al menos uno de los requisitos, no por una diferencia de rendimiento sino por una incompatibilidad funcional.

La integración de sensores y actuadores cumplió los objetivos. Las magnitudes del vehículo se obtienen sin instalar hardware sobre el motor, reutilizando los sensores originales a través de OBD-II, y el contrato de datos distingue de forma explícita una magnitud no soportada de una medición igual a cero. El teléfono actúa como actuador multimodal —sonido, vibración, notificación y aviso visual—, lo que evita intervenir la electrónica del vehículo y mantiene su garantía. Las pruebas con el motor encendido confirmaron lecturas estables y coherentes: régimen entre 1077 y 1227 rpm, temperatura en ascenso de 45 °C a 64 °C y tensión entre 13,9 V y 14,1 V.

En el plano inalámbrico, la combinación de Bluetooth Classic para el enlace local y WiFi en 2,4 GHz para la nube resultó adecuada para el prototipo. La convivencia de ambas radios obligó a ajustar los tiempos del handshake TLS, un detalle que solo aparece al integrar las dos tecnologías en el mismo dispositivo y que quedó documentado en el firmware. La seguridad se resolvió con certificados X.509, TLS, HMAC sobre la cadena canónica, contraseñas derivadas con PBKDF2, tokens JWT y limitación de solicitudes; los secretos se mantuvieron fuera del repositorio y en variables de entorno.

La aplicación móvil demostró ser algo más que un visor. La incorporación de registro e inicio de sesión, el manejo del estado sin conexión y las alertas convirtieron el prototipo en una herramienta operativa. Las pruebas D1 a D10 cubrieron los flujos completos, y los defectos detectados —el estado `offline` que nunca se activaba, la hora del sondeo mostrada como hora del dato y el secreto JWT que se perdía al desplegar— se corrigieron y se volvieron a probar. Esos hallazgos son, probablemente, el aprendizaje más valioso del proceso: la diferencia entre un sistema que funciona en condiciones ideales y uno que se comporta de forma predecible cuando algo falla.

El análisis de entornos mostró que la solución es técnicamente viable en flotas urbanas, talleres y seguros basados en uso, con énfasis distintos. En flotas el valor está en la visibilidad y el mantenimiento; en talleres, en la trazabilidad de la prueba; en seguros, en la calidad del dato y en el consentimiento. La evaluación económica, con una inversión inicial cercana a USD 57 por vehículo y un costo operativo de USD 6 a 9 mensuales, indica que el retorno se alcanza si el sistema evita uno o dos eventos al año por unidad. La conectividad es el factor que más afecta la factibilidad: el WiFi es suficiente para un piloto, pero una flota requiere LTE-M.

El proyecto también evidenció sus límites. La cobertura de PIDs depende del fabricante y no del diseño; la frecuencia de 10 s sirve para monitoreo, no para analizar dinámica vehicular; el teléfono como actuador exige permisos y disciplina del usuario; y la instalación en una sola región deja el servicio expuesto a una falla regional. Estas limitaciones no invalidan la propuesta, pero definen el orden en que conviene mejorarla: primero la conectividad y el almacenamiento local, luego la seguridad del dispositivo con un elemento seguro y actualizaciones firmadas, y después la analítica y la integración con sistemas de flota.

Como trabajo futuro se propone implementar notificaciones push, actualización OTA, geocercas con GPS, un tablero de flota y un plan formal de respuesta a incidentes. También corresponde profundizar el cumplimiento de ISO/IEC 62443 y de la Ley 21.719 antes de comercializar la solución, y validar el comportamiento en una flota real durante un período que permita medir disponibilidad, latencia y ahorro.

En síntesis, la Unidad 4 no solo corrigió el prototipo heredado: demostró que una solución académica, construida con hardware accesible y servicios en la nube, puede sostener un análisis de factibilidad serio y servir de base para una implementación industrial.

# Referencias bibliográficas

Amazon Web Services. (2025). *Amazon DynamoDB developer guide*. https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/

Amazon Web Services. (2025). *AWS IoT Core developer guide*. https://docs.aws.amazon.com/iot/latest/developerguide/

Amazon Web Services. (2025). *AWS Lambda developer guide*. https://docs.aws.amazon.com/lambda/latest/dg/

Android Developers. (2025). *Jetpack Compose*. https://developer.android.com/jetpack/compose

Biblioteca del Congreso Nacional de Chile. (2024). *Ley 21.719 regula la protección y el tratamiento de los datos personales*. https://www.bcn.cl/leychile

Bluetooth SIG. (2014). *Bluetooth Core Specification version 4.2*. https://www.bluetooth.com/specifications/specs/core-specification-4-2/

ELM Electronics. (s. f.). *ELM327 OBD to RS232 interpreter* [Datasheet].

Espressif Systems. (2024). *ESP32 series datasheet* (v4.6). https://www.espressif.com/sites/default/files/documentation/esp32_datasheet_en.pdf

ETSI. (2020). *Cyber security for consumer Internet of Things: Baseline requirements* (ETSI EN 303 645 V2.1.1).

IEEE. (2021). *IEEE standard for information technology—Telecommunications and information exchange between systems—Local and metropolitan area networks—Specific requirements—Part 11: Wireless LAN MAC and PHY specifications* (IEEE Std 802.11-2020).

International Organization for Standardization. (2016). *Road vehicles—Controller area network (CAN)—Part 2: High-speed medium access unit* (ISO 11898-2:2016).

International Organization for Standardization. (2016). *Road vehicles—Diagnostic communication over Controller Area Network (DoCAN)—Part 4: Requirements for emissions-related systems* (ISO 15765-4:2016).

International Organization for Standardization. (2018). *Security for industrial automation and control systems—Part 3-3: System security requirements and security levels* (IEC 62443-3-3:2013).

International Organization for Standardization. (2019). *Security for industrial automation and control systems—Part 4-2: Technical security requirements for IACS components* (IEC 62443-4-2:2019).

International Organization for Standardization. (2021). *Road vehicles—Cybersecurity engineering* (ISO/SAE 21434:2021).

International Organization for Standardization. (2022). *Information security, cybersecurity and privacy protection—Information security management systems—Requirements* (ISO/IEC 27001:2022).

Internet Engineering Task Force. (2015). *JSON Web Token (JWT)* (RFC 7519). https://www.rfc-editor.org/rfc/rfc7519

Internet Engineering Task Force. (2017). *PKCS #5: Password-based cryptography specification version 2.1* (RFC 8018). https://www.rfc-editor.org/rfc/rfc8018

Internet Engineering Task Force. (2018). *The Transport Layer Security (TLS) protocol version 1.3* (RFC 8446). https://www.rfc-editor.org/rfc/rfc8446

National Institute of Standards and Technology. (2020). *IoT device cybersecurity capability core baseline* (NISTIR 8259A). https://doi.org/10.6028/NIST.IR.8259A

National Institute of Standards and Technology. (2024). *The NIST Cybersecurity Framework (CSF) 2.0* (NIST CSWP 29). https://doi.org/10.6028/NIST.CSWP.29

OASIS. (2014). *MQTT version 3.1.1*. http://docs.oasis-open.org/mqtt/mqtt/v3.1.1/os/mqtt-v3.1.1-os.html

PlatformIO. (2025). *PlatformIO documentation*. https://docs.platformio.org/

SAE International. (2017). *E/E diagnostic test modes* (SAE J1979).

Square. (2025). *Retrofit*. https://square.github.io/retrofit/

UNECE. (2021). *Uniform provisions concerning the approval of vehicles with regards to cyber security and cyber security management system* (UN Regulation No. 155).

# Anexo A. Correcciones aplicadas respecto de la Unidad 3

La retroalimentación de la Unidad 3 señaló problemas de arquitectura, de comportamiento frente a datos no soportados y de seguridad. La Tabla A1 sistematiza cada problema, la corrección implementada y la evidencia que la respalda.

@caption Tabla A1. Problemas detectados, correcciones y evidencia.

| Ámbito | Problema en la Unidad 3 | Corrección en la Unidad 4 | Evidencia |
|---|---|---|---|
| Arquitectura | La Raspberry era pasarela, almacén y API; un solo equipo detenía el flujo | Regla IoT a DynamoDB y API en Lambda; sin servidor propio | `docs/AWS_PASO_A_PASO.md` |
| Firmware | Al apagar el motor se conservaba el último valor como si fuera actual | Vencimiento de 4 s por métrica y reinicio del enlace a los 60 s | Pruebas E3 y E7 |
| Firmware | El PID no soportado se publicaba como cero | Campo `capabilities` y valor `false` para combustible | Prueba E8 |
| App | El historial mostraba cero en lugar de «N/D» | El historial respeta `capabilities` | Pruebas D5 y D10 |
| App | No existían usuarios ni sesión; se usaba un token compartido | Registro, login, PBKDF2 y JWT de 12 h | Pruebas D2 y D3 |
| App | La URL apuntaba a una API Flask en una máquina virtual | URL de API Gateway configurable desde la aplicación | Prueba D3 |
| App | Solo visualizaba datos; no advertía condiciones anómalas | Alertas con sonido, vibración, notificación y banner | Pruebas D6, D7 y D8 |
| App | Mantenía «EN VIVO» con datos antiguos | Estado `offline` a los 60 s y última lectura retenida | Prueba D9 |
| Seguridad | Secretos y certificados convivían con el código | `.gitignore`, variables de entorno y certificados fuera del repositorio | Pruebas S1 y S2 |
| Seguridad | No había límite de intentos de acceso | Limitación de 2 req/s en login y 1 req/s en registro | Prueba A13 |
| Operación | El despliegue dependía de pasos manuales | Scripts idempotentes que conservan el secreto existente | `codigo/aws/deploy_api.py` |
| Distribución | La aplicación nueva reemplazaba a la anterior | `applicationId com.example.u4` para convivir con la versión previa | Prueba D1 |

Todas las correcciones fueron verificadas con evidencia reproducible: registros de compilación, capturas del monitor serie, respuestas HTTP y capturas de pantalla del emulador. El detalle de cada prueba se encuentra en `docs/PRUEBAS.md`, y la bitácora del proceso en `PROGRESO.md`.
