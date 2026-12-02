# PROGRESO — Unidad 4 (TI3042)

**Proyecto:** sistema de monitoreo vehicular IoT con ESP32, ELM327, AWS y app
Android.

> Este documento es la **bitácora académica por etapas**. Registra qué se
> buscaba en cada etapa, qué se hizo, qué resultó y con qué evidencia se
> demuestra. El detalle técnico de los hitos de migración a U4 está en
> [`docs/BITACORA_TECNICA.md`](docs/BITACORA_TECNICA.md) y las etapas base
> completas en [`docs/ETAPAS_BASE.md`](docs/ETAPAS_BASE.md).

---

## 0. Ficha académica

| Ítem | Valor |
|---|---|
| Asignatura | Aplicaciones móviles para IoT |
| Unidad | 4 — Unidad integradora |
| Aprendizaje esperado | 4.1 Desarrolla en distintos entornos de trabajo para implementar soluciones tecnológicas en el ámbito del hardware y software, incorporando los estándares para las necesidades de la industria |
| Entregable sumativo | Informe de factibilidad implementativa + video demostrativo |
| Equipo | _(completar: integrantes)_ |
| Sección | _(completar)_ |
| Docente | _(completar)_ |
| Fecha | Diciembre de 2026 |

### 0.1 Criterios de evaluación

| Criterio | Qué debe demostrar el trabajo |
|---|---|
| 4.1.1 | Usa microcontrolador, integrando sensores y actuadores |
| 4.1.2 | Emplea antenas inalámbricas (Bluetooth o WiFi), integrándolas al microcontrolador |
| 4.1.3 | Analiza entornos posibles de implementación IoT según estándares de la industria OT |
| 4.1.4 | Desarrolla una aplicación móvil IoT considerando distintos componentes de hardware |

### 0.2 Documentos de trabajo

| Documento | Para qué sirve |
|---|---|
| `PROGRESO.md` | Este documento: seguimiento académico por etapas |
| `docs/ETAPAS_BASE.md` | Registro histórico completo de las etapas 0 a 4 |
| `docs/BITACORA_TECNICA.md` | Detalle técnico de M1 a 4E, evidencias y commits |
| `docs/PRUEBAS.md` | Matriz de pruebas y resultados |
| `docs/AWS_PASO_A_PASO.md` | Reproducción de la infraestructura AWS |
| `informe/referencia/` | Guía, plantilla y rúbrica del profesor |
| `informe/` | Informe final en DOCX y PDF |
| `video/` | Video demostrativo (pendiente) |

---

## 1. Estado general por etapas

| Etapa | Objetivo | Estado |
|---|---|---|
| 0 | Reconocer el sistema heredado y decidir la arquitectura | Cerrada |
| 1 | Conectar el ESP32 con el ELM327 por Bluetooth | Cerrada |
| 2 | Construir el JSON real desde OBD-II y su contrato | Cerrada |
| 3 | Publicar el JSON en AWS IoT Core | Cerrada |
| 4 | Backend serverless: regla IoT, Lambda y API | Cerrada |
| 5 | Migrar a U4, usuarios, login y app contra la API | Cerrada |
| 6 | Alertas sonora, visual y de notificación | Cerrada |
| 7 | Prueba con el vehículo real y robustez offline | Cerrada |
| 8 | Informe de factibilidad, video y cierre | **En curso** (informe listo) |

La implementación y las pruebas técnicas están terminadas y el informe está
generado. Lo que falta es el **video** y la decisión sobre los recursos de la
Unidad 3.

---

## 2. Relación con la guía y el informe

### 2.1 Pasos de la guía

| Paso de la guía | Etapa | Estado |
|---|---|---|
| 1. Corrección del prototipo de hardware | 1, 2 y 7 | Hecho |
| 2. Corrección de la aplicación móvil | 5, 6 y 7 | Hecho |
| 3. Revisión de la plantilla de informe | 8 | Plantilla, guía y rúbrica revisadas |
| 4. Documentación del hardware | 8 | Redactada |
| 5. Documentación de antenas inalámbricas | 8 | Redactada |
| 6. Análisis del entorno IoT | 8 | Desarrollado |
| 7. Documentación de la app móvil | 8 | Redactada |
| 8. Elaboración y verificación del informe | 8 | Informe generado y revisado |

### 2.2 Secciones del informe

| Sección | Estado | Material de origen |
|---|---|---|
| I. Introducción | Redactada | Etapas 0 a 7 |
| II. Objetivos | Redactado | Ficha académica y alcance |
| III. Microcontrolador, sensores y actuadores | Redactado | Etapas 1, 2, 5 y 7 |
| IV. Antenas inalámbricas | Redactado | Etapas 1, 3 y 5 |
| V. Aplicación móvil e IoT | Redactado | Etapas 5, 6 y 7 |
| VI. Análisis de entornos posibles | Redactado | Tres entornos y factibilidad |
| Conclusiones | Redactadas | Cierre del informe |
| Referencias | Redactadas | APA |

---

## 3. ETAPA 0 — Reconocimiento y planificación

**Estado:** cerrada el 30-11-2026.

**Objetivo:** entender cómo funcionaba la solución de la Unidad 3, detectar sus
límites y decidir la arquitectura de la Unidad 4.

**Hallazgos principales**

- La app leía una API Flask en una VM; el gateway Python escribía en DynamoDB y
  republicaba en IoT Core.
- No existía regla IoT Core → DynamoDB.
- El contrato JSON ya estaba definido, pero la app no mostraba los PIDs no
  soportados.
- El ELM327 entrega RPM, velocidad, refrigerante y voltaje; el combustible no
  está soportado por el vehículo.

**Decisiones**

- Sacar la Raspberry del camino de los datos: ESP32 → IoT Core → regla →
  DynamoDB; Lambda + API Gateway para la app.
- Mantener el contrato JSON y la cadena canónica de la HMAC.
- Usar el teléfono como actuador (sonido, vibración y aviso visual).

**Evidencia:** `docs/ETAPAS_BASE.md`, sección ETAPA 0.

---

## 4. ETAPA 1 — ESP32 ↔ ELM327 por Bluetooth Classic

**Estado:** cerrada el 30-11-2026.

**Objetivo:** que el ESP32 leyera datos reales del vehículo a través del
ELM327, sin depender de la Raspberry.

**Resultado en el vehículo** (Daihatsu Terios 2007, ELM327 Mini v1.5):

| Dato | Resultado |
|---|---|
| Bluetooth Classic | Conectado por MAC, sin autenticación |
| Adaptador | `ELM327 v1.5` |
| Protocolo | `ISO 15765-4 CAN (11 bit, 500 kbps)` |
| RPM (`010C`) | Sí: 700–730 rpm en ralentí, 4197 rpm al acelerar |
| Velocidad (`010D`) | Sí: 0 km/h detenido |
| Refrigerante (`0105`) | Sí: 83–85 °C |
| Combustible (`012F`) | No soportado: queda `N/D` |
| Voltaje (`0142`) | Sí: 12.6 V con contacto, 13.6–14.0 V con motor |

**Problemas corregidos**

- Métricas congeladas al apagar el motor: ahora cada una vence a los 4 s y pasa
  a `N/D`.
- Pérdida total del Bluetooth al desenchufar el ELM327: se reemplazó el
  `discover()` bloqueado por un inquiry directo de ESP-IDF y se reconecta sin
  reiniciar.
- Intentos de PIN innecesarios: este clon abre SPP sin autenticación.

**Evidencia:** `docs/ETAPAS_BASE.md`, sección ETAPA 1; capturas del monitor
serie en `evidencias/esp32/`.

---

## 5. ETAPA 2 — JSON real desde OBD-II

**Estado:** cerrada el 30-11-2026.

**Objetivo:** convertir las lecturas OBD-II en el JSON del contrato, con HMAC y
metadatos de capacidades.

**Resultado**

- Contrato v2 aditivo: se agregó `capabilities` para distinguir un PID no
  soportado (`N/D`) de un cero real.
- HMAC-SHA256 con la misma cadena canónica de la Unidad 3.
- Validador Python `codigo/tools/validate_telemetry.py` acepta el JSON y rechaza
  alteraciones.
- La app compila y muestra `N/D` en combustible.

**Criterios de aceptación:** todos cumplidos (JSON, `capabilities`, HMAC,
validador, compilación y prueba real).

**Deuda detectada:** el historial de la app todavía no muestra `N/D` para PIDs no
soportados; se arrastra a la etapa 5.

**Evidencia:** `docs/ETAPAS_BASE.md`, sección ETAPA 2;
`evidencias/esp32/20261201_validate_telemetry_selftest_u4.log`.

---

## 6. ETAPA 3 — Publicación en AWS IoT Core

**Estado:** cerrada el 30-11-2026.

**Objetivo:** publicar el JSON en AWS IoT Core por MQTT sobre TLS 8883 con
certificado X.509.

**Resultado**

- Firmware con WiFi + TLS en la partición `huge_app`.
- Certificado ECC P-256 del thing, endpoint y tópico correctos.
- JSON sintético y JSON real recibidos por un suscriptor independiente.
- Lectura real de referencia: `rpm=875`, `temperature=77`, `voltage=13.9`,
  `capabilities.fuel=false`, `seq=872`.
- Reconexión automática tras cortar el WiFi, sin reiniciar el ESP32.
- Heap con OBD + MQTT: 70 044 B antes del handshake y 26 636 B después.

**Evidencia:** `docs/ETAPAS_BASE.md`, sección ETAPA 3;
`evidencias/esp32/20261201_m4b_monitor_x.log`.

---

## 7. ETAPA 4 — Backend serverless en AWS

**Estado:** cerrada el 30-11-2026 (base). La migración a U4 se completó en la
etapa 5.

**Objetivo:** quitar la Raspberry del camino de los datos.

```
ESP32 --MQTT/TLS 8883--> AWS IoT Core --regla SQL--> DynamoDB
                                                          ^
                                   App Android <-- API Gateway + Lambda
```

**Resultado**

- Regla `eva3_telemetry_a_dynamodb` con `SELECT` explícito del contrato.
- Función `eva3-api` (Python 3.12, 256 MB, timeout 10 s).
- HTTP API con `/api/health`, `/api/vehicle/status`, `/api/vehicle/history` y
  CORS.
- Pruebas: health 200, status sin token 401, status con JWT 200, history 200.

**Pendientes que pasaron a U4**

- Prueba con lectura OBD real de punta a punta.
- Login/registro en AWS (la app solo tenía Flask).
- Cambiar la URL base de la app al API Gateway.

**Evidencia:** `docs/ETAPAS_BASE.md`, sección ETAPA 4.

---

## 8. ETAPA 5 — Migración a U4, usuarios y app contra la API

**Estado:** cerrada el 01-12-2026.

**Objetivo:** convertir el prototipo `eva3` en el entregable U4, con recursos
nuevos, usuarios propios y la app apuntando a API Gateway.

### 8.1 Preparación del entregable

- Estructura `codigo/{android,esp32,aws,tools}`, `docs`, `evidencias`,
  `informe` y `video`.
- Copia limpia desde la Unidad 3, sin builds, credenciales ni secretos.
- Renombrado completo a U4: `esp32-u4-01`, `u4_telemetry`, `u4-api`,
  `U4-ESP32-Policy`, `u4/telemetry/+`.
- `applicationId com.example.u4`; namespace y paquete Kotlin `com.example.eva2`
  se mantienen para no romper el código.
- Firmware `1.6.0-u4`, topic `u4/telemetry/esp32-u4-01`, NVS `u4seq`.

### 8.2 Recursos AWS nuevos

| Recurso | Valor |
|---|---|
| Tabla | `u4_telemetry` (`deviceId` S, `ts` N) |
| Thing | `esp32-u4-01` |
| Política | `U4-ESP32-Policy` |
| Certificado | ECC P-256 real, en `codigo/esp32/certs/` (no versionado) |
| Regla | `u4_telemetry_a_dynamodb`, `FROM 'u4/telemetry/+'` |
| Endpoint | `a352w1wx03ksiu-ats.iot.us-east-1.amazonaws.com` |

### 8.3 Publicación U4

- Prueba sintética con HMAC válido y `seq=1`.
- Prueba real del ESP32 por MQTT, recibida en DynamoDB.
- Tabla limpiada después de cada verificación.

### 8.4 Lambda y API U4

- Función `u4-api` y HTTP API `rkamr9kuq5`.
- Rutas: `GET /api/health`, `POST /api/register`, `POST /api/login`,
  `GET /api/vehicle/status`, `GET /api/vehicle/history`.
- Pruebas: health, status y history con JWT; 401 sin token.

### 8.5 Usuarios, login y seguridad

- Tabla `u4_users`, clave `rut` normalizado.
- Contraseña con PBKDF2-HMAC-SHA256, sal de 16 B y 600 000 iteraciones.
- JWT HS256 de 12 h, `iss=u4-api`, `sub=rut`.
- Throttling: login 2 req/s (burst 5), registro 1 req/s (burst 3).
- Pruebas: registro 201, duplicado 409, RUT inválido 400, contraseña corta 400,
  login 200, login malo 401, token alterado 401 y ráfaga con 429.

### 8.6 App contra la API

- `SessionStore.DEFAULT_BASE_URL` apunta a
  `https://rkamr9kuq5.execute-api.us-east-1.amazonaws.com/`.
- Registro y login desde la app, JWT guardado y pantalla de monitoreo.
- Monitoreo con dato sintético: `EN VIVO`, `source=dynamodb`, 1850 RPM,
  62 km/h, 87 °C y 13.8 V.
- El AVD de prueba no resolvía DNS; se usó un proxy CONNECT local en el host
  (`10.0.2.2:8888`) sin modificar la app ni instalar una CA. El proxy se retiró
  al terminar.

**Evidencia:** `evidencias/aws/20261201_4c1_*`,
`evidencias/aws/20261201_4c2_*` y `evidencias/android/20261201_4c2_*`.

---

## 9. ETAPA 6 — Alertas sonora y visual

**Estado:** cerrada el 01-12-2026.

**Objetivo:** que el teléfono actúe como actuador cuando el vehículo supera un
umbral.

**Implementación**

- Canal `u4_alerts` con importancia HIGH, sonido del sistema y patrón de
  vibración `[0, 500, 200, 500]`.
- Sonido explícito con `RingtoneManager`.
- Vibración de 500 ms.
- Notificación *heads-up* con el detalle del umbral.
- Banner rojo dentro de la app con botón **Cerrar**.
- Umbrales: temperatura > 90 °C y combustible < 20 %.
- Antirrebote de 60 s; el modo demo usa `force = true` y fuerza la capacidad
  para probar aunque el PID sea `N/D`.

**Pruebas**

| Prueba | Resultado |
|---|---|
| Temperatura 95 °C | Banner, notificación y sonido |
| Combustible 15 % | Banner, notificación y sonido |
| Botón “Probar alerta” | Banner, notificación y sonido |
| Logcat | 3 × `U4Alert: sonido de alerta reproducido` |
| Canal | Importancia 4, sonido y vibración activos |

**Evidencia:** `evidencias/android/20261201_4d_*`.

---

## 10. ETAPA 7 — Prueba con el vehículo real y robustez offline

**Estado:** cerrada el 01-12-2026.

**Objetivo:** validar el flujo completo con el auto encendido y corregir el
comportamiento cuando la telemetría deja de llegar.

**Resultado con el auto encendido**

| Dato | Resultado |
|---|---|
| Adaptador | `ELM327 v1.5` confirmado por el ESP32 |
| Telemetría | Secuencias 4 a 19, una cada 10 s |
| RPM | 1077–1227 rpm en ralentí |
| Temperatura | 45 → 64 °C |
| Voltaje | 13.9–14.1 V |
| Velocidad | 0 km/h |
| Combustible | `N/D` |
| App | `EN VIVO`, `source=dynamodb`, estado `CONECTADO` |
| Historial | 18 muestras y gráfico de temperatura |

**Problema detectado y corregido**

- El backend marcaba `offline: false` para cualquier dato de DynamoDB, así que
  con el auto apagado la app seguía en `EN VIVO` con datos viejos.
- Ahora `offline` se activa cuando el `ts` tiene más de 60 s
  (`STALE_AFTER_MS`); la telemetría llega cada 10 s.
- La app usa `data.timestamp` como “Última actualización”, no la hora del
  sondeo.
- `deploy_api.py` conserva el `JWT_SECRET_KEY` existente si no encuentra
  `codigo/.env`, para no borrarlo en un despliegue.
- El secreto se regeneró y quedó solo en la variable de entorno de la Lambda.

**Resultado con el auto apagado:** `SIN CONEXIÓN`, última actualización
`04:35:53` y últimas lecturas retenidas.

**Limpieza:** 18 items borrados de `u4_telemetry`, usuario de prueba eliminado,
app sin datos y proxy retirado.

**Evidencia:** `evidencias/android/20261201_4e_*` y
`evidencias/aws/20261201_4e_*`.

---

## 11. ETAPA 8 — Informe, video y cierre

**Estado:** informe terminado; video pendiente.

### 11.1 Informe (máximo 25 páginas)

El informe se redactó en Markdown (`informe/src/`) y se genera en DOCX sobre la
plantilla oficial con `informe/tools/build_informe.py`. El resultado es
`informe/TI3042_U4_Informe.docx` (25 páginas), con portada institucional, índice,
nueve tablas, cuatro figuras, referencias en APA y anexo de correcciones.

| Sección | Estado |
|---|---|
| I. Introducción | Redactada |
| II. Objetivos | Redactado |
| III. Microcontrolador, sensores y actuadores | Redactado, con esquema de conexión |
| IV. Antenas inalámbricas | Redactado |
| V. Aplicación móvil e IoT | Redactado, con capturas y repositorio |
| VI. Análisis de entornos posibles | Redactado con tres entornos y factibilidad |
| Conclusiones | Redactadas |
| Referencias y anexo | APA y Tabla A1 |

**Requisitos formales:** carta, márgenes 2,5 cm, Arial o Calibri 11,
justificado, interlineado sencillo, títulos 14 y subtítulos 12 en negrita.

**Repositorio:** el código se publicó en
https://github.com/Elmemo2/u4-telemetria-vehicular-iot. El informe lo cita en la
sección V.2 (Diseño de la aplicación), como pide la plantilla.

### 11.2 Video (máximo 10 minutos)

La plantilla oficial ubica el enlace en la sección VI.5 (Pruebas y validación) y
fija un máximo de 10 minutos. La rúbrica, en el criterio 4.1.4.19, exige un
«video demostrativo explicativo» para el nivel Destacado.

Guion sugerido:

1. Presentación del problema y del vehículo.
2. Hardware: ESP32, ELM327 y conexión OBD-II.
3. Lectura OBD en vivo y publicación MQTT/TLS.
4. AWS: IoT Core, regla, DynamoDB, Lambda y API.
5. App: registro, login, monitoreo e historial.
6. Alertas: temperatura y combustible.
7. Cierre: limitaciones y mejoras.

El video se entrega en `video/`; el enlace público queda pendiente y el informe
lo marca como «[Completar enlace del video]».

### 11.3 Recursos de la Unidad 3

- Exportar una copia local de `eva3_telemetry` antes de eliminarla.
- La eliminación de los recursos `eva3` se hace solo con autorización y después
  de validar U4.

---

## 12. Trazabilidad de criterios

| Criterio | Dónde se demuestra | Etapa | Sección del informe |
|---|---|---|---|
| 4.1.1 Microcontrolador, sensores y actuadores | Lecturas OBD reales, firmware, alertas en el teléfono | 1, 2, 5, 7 | III |
| 4.1.2 Antenas inalámbricas | Bluetooth Classic con ELM327, WiFi + MQTT/TLS, certificados X.509 | 1, 3, 5 | IV |
| 4.1.3 Entornos IoT y estándares OT | Análisis de entornos y factibilidad | 8 | VI |
| 4.1.4 Aplicación móvil IoT | App Android, registro/login, monitoreo, historial y alertas | 5, 6, 7 | V |

---

## 13. Evidencias

| Carpeta | Contenido |
|---|---|
| `evidencias/aws/` | Tablas, thing, política, regla, Lambda, API, usuarios, pruebas y limpieza |
| `evidencias/esp32/` | Compilación, upload, monitor serie y validador |
| `evidencias/android/` | Emulador, capturas de registro/login/monitoreo, alertas y prueba real |
| `evidencias/obd/` | Capturas del vehículo (si existen) |

El árbol completo está en `docs/BITACORA_TECNICA.md`, sección 14.

---

## 14. Commits

| Commit | Contenido |
|---|---|
| `c8650a7` | Copia inicial del entregable sin secretos |
| `14c0258` | Registro M2 con evidencia de compilación y pruebas |
| `d8da9c8` | Renombra firmware y validador a U4 |
| `ddcab8a` | Renombra infraestructura AWS y Lambda a U4 |
| `c11cab3` | Renombra app Android y cambia `applicationId` a `com.example.u4` |
| `572667b` | Actualiza documentación y evidencia de M3 |
| `25abbf4` | Recursos AWS de M4a y certificado real del ESP32 |
| `3298f2a` | Publicación sintética y build de M4b |
| `1c3ba01` | Publicación real del ESP32 por MQTT |
| `be2fe01` | Lambda y API `u4-api` con endpoints validados |
| `b223d36` | App U4 validada en emulador |
| `1745205` | Registro/login con `u4_users`, JWT y throttling |
| `f6149df` | URL de API Gateway y prueba de registro, login y monitoreo |
| `102788c` | Alertas sonora y visual |
| `a0ff4e3` | Telemetría real y estado offline por antigüedad |

Repositorio local en `UNIDAD 4/Entregables`, rama `main`, sin remoto.

---

## 15. Próximos pasos

1. Revisar la rúbrica y convertir sus indicadores en una lista de verificación.
2. Redactar el informe empezando por III, IV y V, que ya tienen material.
3. Desarrollar el análisis de entornos (VI): al menos 3 contextos, factibilidad
   técnica y económica, estándares OT, limitaciones y recomendaciones.
4. Resolver el link de GitHub que pide la plantilla.
5. Grabar el video de máximo 10 minutos.
6. Exportar la tabla de la Unidad 3 y pedir autorización para eliminar sus
   recursos.
7. Revisar formato, extensión y referencias APA antes de entregar.
