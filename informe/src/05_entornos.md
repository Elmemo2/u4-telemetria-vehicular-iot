# VI. Análisis de entornos posibles

## VI.1 Identificación de entornos

La solución no se diseñó para un vehículo en particular, sino para cualquier vehículo de combustión que exponga OBD-II. Esa generalidad permite imaginar varios contextos de implementación; se seleccionaron tres por su volumen de mercado, su afinidad con las capacidades del prototipo y la disponibilidad de datos para evaluar su factibilidad.

### VI.1.1 Entorno A: flotas de distribución urbana y última milla

Las empresas de reparto urbano operan vehículos livianos y medianos con recorridos cortos, muchas detenciones y conductores que cambian de turno. Su problema central es la visibilidad: no saben con precisión qué vehículo está disponible, cuánto combustible consume, quién conduce ni cuándo corresponde el mantenimiento. La solución encaja porque el vehículo permanece en zonas con cobertura y vuelve a una base donde puede sincronizar; la telemetría cada 10 s es suficiente para construir indicadores de uso y detectar anomalías. El volumen es alto: una flota mediana reúne entre 50 y 500 vehículos, y cada uno genera 8 640 mensajes diarios.

### VI.1.2 Entorno B: talleres de diagnóstico automotriz multimarca

Los talleres reciben vehículos de distintos fabricantes y necesitan leer códigos de falla, comparar el comportamiento antes y después de una reparación y respaldar el trabajo realizado. La solución aporta un registro objetivo de la prueba en ruta: el técnico deja el dispositivo conectado, realiza una prueba de manejo y luego revisa el historial con temperatura, régimen y tensión. El volumen de datos es bajo, pero el valor está en la trazabilidad y en la evidencia para el cliente. La inversión por vehículo es mínima porque el dispositivo es compartido y se instala en minutos.

### VI.1.3 Entorno C: seguros basados en uso y gestión de vehículos particulares

Las aseguradoras y los administradores de flotas pequeñas necesitan medir el uso real del vehículo para ajustar primas, incentivar la conducción eficiente o detectar siniestros. La solución entrega datos objetivos de uso, pero este entorno es el más exigente en privacidad, consentimiento y seguridad: el dato pertenece a una persona y su tratamiento está regulado. La factibilidad técnica es alta; la factibilidad económica depende de que la reducción de siniestralidad o el ajuste de prima superen el costo del dispositivo y de la conectividad.

### VI.1.4 Entorno complementario: maquinaria agrícola e industrial

Un cuarto contexto posible es la maquinaria con motor de combustión —tractores, grúas horquilla, generadores— que también expone diagnósticos, aunque con protocolos propietarios en algunos casos. Se menciona como extensión natural, pero no se evalúa en detalle porque requiere adaptadores específicos y conectividad en zonas rurales.

## VI.2 Evaluación de factibilidad

### VI.2.1 Factibilidad técnica

La Tabla 13 compara los tres entornos según las condiciones que el prototipo necesita: conectividad, alimentación, instalación, volumen de datos e integración con sistemas existentes.

@caption Tabla 13. Factibilidad técnica por entorno.

| Dimensión | A. Flotas urbanas | B. Talleres | C. Seguros y particulares |
|---|---|---|---|
| Conectividad | Alta: base con WiFi y cobertura urbana | Alta: WiFi del taller | Mixta: WiFi doméstico o LTE-M |
| Alimentación | 12 V permanente con protección | 12 V durante la prueba | 12 V permanente |
| Instalación | 1 hora por vehículo | 5 minutos, equipo compartido | 1 hora, técnico certificado |
| Volumen por vehículo | 8 640 mensajes/día | < 1 000 mensajes por prueba | 8 640 mensajes/día |
| Integración | Sistema de gestión de flota | Software de taller | Plataforma de la aseguradora |
| Escalamiento | Alto, por lotes | Medio, por sucursal | Alto, con requisitos de privacidad |
| Factibilidad | Alta | Alta | Alta con condiciones |

Los tres entornos son técnicamente viables con el prototipo actual, con dos ajustes: en el entorno C conviene reemplazar el WiFi por LTE-M para no depender de la red del usuario, y en el entorno A se requiere una relación explícita entre conductor, vehículo y organización que hoy no existe en el modelo de datos. En el entorno B no se requiere cambio alguno: el dispositivo se instala, se prueba y se retira.

### VI.2.2 Factibilidad económica

La estimación considera precios referenciales de 2026 en Chile y un horizonte de tres años. El costo de capital por vehículo incluye el ESP32 con fuente y gabinete (USD 20), el adaptador ELM327 (USD 12) y una hora de instalación (USD 25), lo que suma aproximadamente USD 57. No incluye el teléfono, porque se reutiliza el del conductor o una tablet del taller. El costo operativo mensual considera los servicios de AWS (USD 0,7 por vehículo con la telemetría actual), la conectividad —despreciable con WiFi, entre USD 3 y USD 5 con LTE-M— y el soporte (USD 2 a USD 4).

@caption Tabla 14. Estimación de costos por escenario de despliegue.

| Escenario | Vehículos | Inversión inicial | Costo operativo mensual | Costo por vehículo al mes |
|---|---|---|---|---|
| Piloto | 5 | USD 285 | USD 35–50 | USD 7–10 |
| Flota mediana | 50 | USD 2 850 | USD 300–450 | USD 6–9 |
| Flota grande | 500 | USD 28 500 | USD 3 000–4 500 | USD 6–9 |

La inversión se justifica de distinto modo en cada entorno. En una flota, evitar una sola detención no programada o un evento de combustible sustraído puede recuperar el costo anual de varios vehículos; el retorno típico se produce entre el sexto y el decimoctavo mes, dependiendo del valor del vehículo y del uso. En un taller, el dispositivo se amortiza con pocas pruebas de ruta mensuales, porque reemplaza horas de diagnóstico y entrega evidencia al cliente. En seguros, el retorno depende del ajuste de prima o de la reducción de siniestros, y requiere un piloto con una cartera suficiente para medir el efecto.

El análisis económico debe considerar además el costo de no hacer nada: sin telemetría, la detección de fallas depende del conductor, el mantenimiento es reactivo y no existe evidencia objetiva ante un reclamo. Ese costo es difícil de cuantificar, pero suele ser mayor que el del dispositivo.

## VI.3 Cumplimiento de estándares OT

La tecnología operacional (OT) agrupa los sistemas que monitorean y controlan procesos físicos. Aunque este proyecto no controla el motor, sí observa un activo físico y se integra con una red industrial, por lo que corresponde evaluarlo con los estándares de seguridad y arquitectura que se aplican en ese ámbito. La Tabla 15 resume las normas consideradas y su aplicación concreta.

@caption Tabla 15. Estándares aplicados y evidencia en el proyecto.

| Estándar | Alcance | Aplicación en el proyecto |
|---|---|---|
| SAE J1979 / ISO 15031-5 | Modos y PIDs de diagnóstico OBD-II | Consultas 0100, 0105, 010C, 010D, 012F y 0142 |
| ISO 15765-4 | Diagnóstico sobre CAN | Protocolo negociado: CAN 11 bit, 500 kbps |
| ISO 11898-2 | Capa física CAN de alta velocidad | Bus del vehículo, sin intervención física |
| IEEE 802.11 b/g/n | Red local inalámbrica | Enlace ESP32–punto de acceso en 2,4 GHz |
| Bluetooth Core 4.2 | Enlace de corto alcance | Perfil SPP con el ELM327 |
| MQTT 3.1.1 (OASIS) | Mensajería publicación/suscripción | Tópicos `u4/telemetry`, `u4/status`, `u4/commands` |
| TLS 1.2 / RFC 5246 y 8446 | Canal cifrado | Puerto 8883 con certificado X.509 |
| RFC 5280 / RFC 7519 | Certificados y tokens | Certificado ECC P-256 y JWT HS256 |
| ISA/IEC 62443 | Seguridad de sistemas de control | Zonas, conductos y nivel de seguridad objetivo |
| NIST CSF 2.0 | Gestión del riesgo de ciberseguridad | Identificar, proteger, detectar, responder y recuperar |
| ISO/IEC 27001:2022 | Sistema de gestión de seguridad | Control de accesos, criptografía y registros |
| ISO/SAE 21434 y UN R155 | Ciberseguridad automotriz | Análisis de amenazas y actualizaciones firmadas |
| ETSI EN 303 645 | Seguridad en IoT de consumo | Sin contraseñas por defecto ni puertos abiertos |
| Ley 19.628 y Ley 21.719 | Protección de datos personales en Chile | Consentimiento, minimización y finalidad |

El modelo Purdue permite ordenar la arquitectura en niveles. El nivel 0 corresponde a los sensores y actuadores del vehículo; el nivel 1, al ELM327 y al ESP32, que adquieren y publican; el nivel 2, a la red local y al punto de acceso; el nivel 3, a AWS IoT Core y la regla que escribe en DynamoDB; el nivel 4, a la API y la lógica de negocio en Lambda; y el nivel 5, a la aplicación y a los usuarios. Esta separación es relevante porque el único conducto entre el vehículo y la nube es una sesión TLS saliente: no se abren puertos entrantes ni se expone la red del vehículo a Internet.

En términos de ISA/IEC 62443, el vehículo constituye una zona con nivel de seguridad objetivo 2 —protección contra ataques intencionales con recursos modestos—, la nube una zona de mayor criticidad y el enlace TLS el conducto que las une. Los controles implementados cubren los requisitos fundamentales de identificación y autenticación, uso de criptografía, integridad, registro de eventos y limitación de recursos. La evaluación formal de conformidad queda fuera del alcance académico, pero la arquitectura está alineada con esos principios.

## VI.4 Impacto de limitaciones y restricciones

@caption Tabla 16. Limitaciones por entorno, impacto y mitigación.

| Entorno | Limitación | Impacto | Mitigación |
|---|---|---|---|
| A. Flotas | Dependencia del WiFi de la base | Vehículos sin datos fuera de la base | LTE-M y almacenamiento local con sincronización |
| A. Flotas | Cobertura de PIDs variable por modelo | Métricas incompletas en algunas unidades | Catálogo por modelo y `capabilities` explícito |
| A. Flotas | Instalación manual y retiro del equipo | Riesgo de pérdida o manipulación | Gabinete precintado y registro de instalación |
| B. Talleres | Prueba de corta duración | Pocas muestras por servicio | Frecuencia de muestreo configurable |
| B. Talleres | Equipo compartido entre vehículos | Confusión de identidad del vehículo | Asociación temporal del `deviceId` al vehículo |
| B. Talleres | Protocolos propietarios en algunos modelos | Lectura parcial o nula | Adaptadores específicos y base de conocimiento |
| C. Seguros | Datos personales y consentimiento | Riesgo legal y reputacional | Consentimiento explícito, minimización y borrado |
| C. Seguros | Seguridad del dispositivo en manos del usuario | Manipulación o suplantación | Elemento seguro, firmware firmado y detección de anomalías |
| C. Seguros | Conectividad doméstica intermitente | Series incompletas | LTE-M y buffer con reintento |

A estas limitaciones se suman otras transversales. La frecuencia de 10 s es adecuada para monitoreo, pero insuficiente para analizar eventos de alta dinámica, como frenadas bruscas. El teléfono como actuador exige que la aplicación esté instalada, con permiso de notificaciones y, en algunos fabricantes, excluida de la optimización de batería. El token JWT de 12 h obliga a un nuevo inicio de sesión diario, decisión deliberada de seguridad que podría suavizarse con un token de refresco. Y la infraestructura vive en una sola región, de modo que una falla regional interrumpe el servicio hasta que se restablezca.

## VI.5 Pruebas y validación

La validación de cada entorno requiere un piloto con objetivos, métricas y criterios de aceptación explícitos. La Tabla 17 propone el diseño para los tres entornos.

@caption Tabla 17. Plan de validación por entorno.

| Entorno | Objetivo del piloto | Duración y muestra | Indicadores | Criterio de aceptación |
|---|---|---|---|---|
| A. Flotas | Medir disponibilidad y utilidad operativa | 8 semanas, 10 vehículos | Disponibilidad, latencia, completitud, alertas por vehículo | ≥ 98 % de disponibilidad y ≥ 95 % de mensajes recibidos |
| B. Talleres | Evaluar la utilidad diagnóstica | 4 semanas, 30 pruebas | Tiempo de diagnóstico, satisfacción del técnico | Reducción ≥ 30 % del tiempo y valoración ≥ 4/5 |
| C. Seguros | Verificar calidad del dato y aceptación | 12 semanas, 50 vehículos | Consentimiento, completitud, siniestros detectados | ≥ 90 % de aceptación y ≥ 95 % de completitud |

Las pruebas se ejecutarían en tres fases. La primera es de laboratorio: se repiten las pruebas L, E y A del prototipo para confirmar que la versión instalada funciona. La segunda es de campo controlado: los vehículos operan en condiciones reales durante dos semanas, con revisión diaria de la telemetría y comparación contra el registro manual del conductor. La tercera es de operación: se mide el comportamiento sin intervención y se registran incidencias, tiempos de respuesta y satisfacción de los usuarios.

Los indicadores se calculan a partir de la propia telemetría: la disponibilidad es la proporción de intervalos de 10 s con al menos un mensaje; la latencia, la diferencia entre la marca de tiempo del dato y su recepción en la API; la completitud, la proporción de mensajes con las cuatro magnitudes válidas. Un piloto que no alcance los criterios no invalida la arquitectura, pero obliga a revisar la conectividad y la instalación antes de escalar.

El video demostrativo explicativo, con una duración máxima de 10 minutos, está disponible en [Completar enlace del video]. En él se muestran el prototipo en funcionamiento, las pruebas de validación y sus resultados; el archivo también se entrega en la carpeta `video/` junto con el repositorio.

## VI.6 Recomendaciones

Para el entorno de flotas se recomienda priorizar la conectividad celular, incorporar GPS para geocercas y rutas, y desarrollar una vista de supervisor con indicadores por vehículo y por conductor. También conviene automatizar el aprovisionamiento de dispositivos para que la instalación de un lote no dependa de configuraciones manuales.

Para el taller se sugiere una interfaz de tablet con modo de prueba guiado, plantillas por marca y exportación del informe en PDF para el cliente. El equipo compartido debe asociarse temporalmente al vehículo mediante un código de orden de trabajo, de modo que el historial no mezcle unidades.

Para seguros y particulares se recomienda un consentimiento explícito y revocable, minimización de datos —no almacenar ubicación si no es necesaria— y un período de retención definido. La seguridad debe reforzarse con un elemento seguro, firmware firmado y actualizaciones OTA verificadas.

De forma transversal, se recomienda implementar notificaciones push en lugar de sondeo, actualización OTA, un tablero de observabilidad con alarmas sobre la tasa de mensajes y la latencia, y un plan de respuesta ante incidentes que incluya la revocación de certificados y tokens. También conviene revisar la legislación de protección de datos vigente en Chile antes de comercializar la solución, en particular la Ley 21.719, y definir por contrato la propiedad y el uso de los datos del vehículo.
