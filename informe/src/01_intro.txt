# I. Introducción

La telemetría vehicular se ha consolidado como una de las aplicaciones más concretas del Internet de las Cosas (IoT), porque combina un activo de alto valor —el vehículo— con datos que ya existen a bordo y que pueden obtenerse sin intervenir mecánicamente el motor. Desde la generalización del estándar OBD-II (SAE J1979 e ISO 15765-4), cualquier vehículo de combustión posterior a la década de 2000 expone, a través del conector de diagnóstico, un conjunto de magnitudes medidas por sus propios sensores: régimen del motor, velocidad, temperatura del refrigerante y tensión de la batería, entre otras. Esa información, leída de forma periódica y transmitida a un servicio en la nube, permite construir indicadores de uso, mantenimiento preventivo y seguridad que no requieren instrumentar el vehículo con hardware adicional.

El trabajo desarrollado en las unidades anteriores construyó un prototipo funcional que leía datos OBD-II con un ESP32 y un adaptador ELM327, pero mantenía una arquitectura con un punto único de falla: una Raspberry Pi actuaba como pasarela, escribía en DynamoDB, republicaba en AWS IoT Core y además exponía una API Flask que consumía la aplicación Android. Esa dependencia obligaba a mantener un equipo encendido permanentemente, no incorporaba autenticación de usuarios ni alertas, y no definía qué hacer cuando la telemetría dejaba de llegar. La retroalimentación de la Unidad 3 apuntó precisamente a esos aspectos: simplificar la arquitectura, corregir el comportamiento de la aplicación frente a datos no soportados y consolidar la seguridad de la comunicación.

La Unidad 4 abordó esas correcciones y evaluó la factibilidad de llevar la solución a un contexto industrial. Se eliminó la Raspberry del camino de los datos: el ESP32 publica directamente en AWS IoT Core mediante MQTT sobre TLS y una regla del servicio escribe en DynamoDB; una función Lambda expone una API HTTP que consume la aplicación Android. Sobre esa base se agregaron registro e inicio de sesión con contraseñas protegidas, tokens JWT, limitación de solicitudes, alertas multimodales en el teléfono y un tratamiento explícito del estado «sin conexión». El prototipo se validó primero en laboratorio y luego con el vehículo real —un Daihatsu Terios 2007—, con el motor encendido y circulando en ralentí.

Este informe documenta el proceso y evalúa su factibilidad implementativa. El capítulo II presenta los objetivos. El capítulo III describe la selección del microcontrolador, la integración de sensores y actuadores, el esquema de conexión y las pruebas de hardware. El capítulo IV aborda las antenas inalámbricas: selección, integración, programación y seguridad. El capítulo V detalla la aplicación móvil: requisitos, diseño, integración con el hardware, pruebas y escalabilidad. El capítulo VI analiza tres entornos posibles de implementación, su factibilidad técnica y económica, el cumplimiento de estándares de tecnología operacional (OT), las limitaciones y las recomendaciones. Finalmente se presentan las conclusiones y las referencias, junto con un anexo que sistematiza las correcciones aplicadas respecto de la Unidad 3.

# II. Objetivos

## II.1 Objetivo general

Determinar la factibilidad implementativa de una solución IoT de telemetría vehicular basada en un microcontrolador ESP32, un adaptador ELM327 y servicios gestionados de AWS, que integra sensores y actuadores, antenas inalámbricas y una aplicación móvil, para su adopción en entornos de la industria automotriz.

## II.2 Objetivos específicos

1. Seleccionar y justificar el microcontrolador a partir de los requisitos técnicos del proyecto, comparando alternativas disponibles en el mercado.
2. Integrar la lectura de las magnitudes del vehículo a través del puerto OBD-II y definir los actuadores que materializan la respuesta del sistema.
3. Documentar el esquema de conexión eléctrica y de comunicaciones, identificando cada componente y su función.
4. Seleccionar, integrar y programar las antenas Bluetooth Classic y WiFi, resguardando la confidencialidad e integridad de la comunicación.
5. Desarrollar y validar una aplicación móvil Android que permita autenticarse, monitorear el vehículo, consultar su historial y recibir alertas.
6. Analizar al menos tres entornos posibles de implementación, evaluando su factibilidad técnica y económica, el cumplimiento de estándares OT, las limitaciones y las recomendaciones de mejora.

## II.3 Alcance

El alcance del prototipo comprende un vehículo de prueba, un dispositivo ESP32 con su adaptador OBD-II, la infraestructura serverless en AWS y una aplicación Android. Quedan fuera del alcance la instalación permanente en flotas, la homologación regulatoria del dispositivo, la integración con sistemas de gestión de flotas de terceros y el desarrollo de una versión iOS. Estas materias se abordan como parte del análisis de factibilidad y de las recomendaciones del capítulo VI.
