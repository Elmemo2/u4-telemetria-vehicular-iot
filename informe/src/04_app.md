# V. Aplicación Móvil e IoT

## V.1 Requisitos de la aplicación

La aplicación se desarrolló en Kotlin con Jetpack Compose, siguiendo el patrón Modelo-Vista-ViewModel (MVVM) y una arquitectura en capas: presentación, dominio y datos. Consume la API HTTP a través de Retrofit y OkHttp, serializa con Gson, conserva la sesión en `SharedPreferences` y mantiene una caché local en SQLite para mostrar la última telemetría cuando no hay conexión.

@caption Tabla 8. Requisitos funcionales y no funcionales de la aplicación.

| ID | Tipo | Requisito | Criterio de aceptación |
|---|---|---|---|
| RF-01 | Funcional | Registrar un usuario con RUT, nombre y contraseña | El usuario queda en `u4_users` con contraseña derivada |
| RF-02 | Funcional | Iniciar sesión y conservar la sesión | JWT almacenado y pantalla de monitoreo disponible |
| RF-03 | Funcional | Mostrar telemetría en vivo | RPM, velocidad, temperatura y voltaje actualizados |
| RF-04 | Funcional | Distinguir un PID no soportado | Combustible muestra «N/D», no cero |
| RF-05 | Funcional | Consultar el historial | Lista y gráfico de las últimas muestras |
| RF-06 | Funcional | Alertar por umbral | Sonido, vibración, notificación y banner |
| RF-07 | Funcional | Informar la pérdida de conexión | Estado «SIN CONEXIÓN» con la última lectura |
| RF-08 | Funcional | Configurar la URL de la API | El cambio se aplica sin recompilar |
| RF-09 | Funcional | Diagnosticar el enlace USB serie | Pantalla con tramas del protocolo heredado |
| RNF-01 | No funcional | Proteger credenciales y sesión | PBKDF2, JWT y HTTPS en todo el recorrido |
| RNF-02 | No funcional | Responder con fluidez | Refresco ≤ 10 s y arranque < 3 s |
| RNF-03 | No funcional | Operar sin servidor propio | Backend serverless con reintentos |
| RNF-04 | No funcional | Ser usable y accesible | Material 3, español, etiquetas de accesibilidad |
| RNF-05 | No funcional | Cubrir equipos disponibles | Android 9 (API 28) o superior |
| RNF-06 | No funcional | Tolerar cortes de red | Caché local y reintento manual |
| RNF-07 | No funcional | Facilitar el mantenimiento | Capas separadas y ViewModels testeables |
| RNF-08 | No funcional | Resguardar la privacidad | Sin datos personales en registros de depuración |

## V.2 Diseño de la aplicación

La aplicación tiene una única actividad y navegación declarativa con Navigation Compose. El contenedor de dependencias (`AppContainer`) construye los repositorios, que a su vez encapsulan Retrofit y la base local. Los ViewModels exponen un estado inmutable que las pantallas observan, de modo que la interfaz no conoce los detalles de red ni de almacenamiento.

@caption Tabla 9. Pantallas de la aplicación y su función.

| Pantalla | Función | Elementos principales |
|---|---|---|
| Acceso | Autenticar al usuario | RUT, contraseña, estado de la API, enlace a registro |
| Registro | Crear una cuenta | Nombre, RUT, contraseña y confirmación |
| Monitoreo | Mostrar el estado del vehículo | Tarjetas de métricas, estado de conexión, banner de alerta, modo demostración |
| Historial | Explorar la telemetría | Gráfico de temperatura y listado de muestras |
| Configuración | Ajustar la conexión | URL base, cierre de sesión |
| Serie USB | Diagnosticar el enlace local | Tramas recibidas y comandos de prueba |

La Figura 2 muestra las pantallas de acceso y de monitoreo. En la primera se observa el indicador de salud de la API, que informa si el servicio responde y si la base de datos está disponible; en la segunda, el estado «EN VIVO», el origen del dato (`dynamodb`), las cuatro métricas y el bloque «Actuador del teléfono», que concentra el modo demostración y el botón de prueba de alerta.

@@grid2 informe/img/login.png | informe/img/monitoreo.png | Figura 2. Pantallas de acceso (a) y de monitoreo con telemetría real (b).

La Figura 3 presenta la alerta y el historial. La alerta combina el aviso emergente del sistema con un banner rojo dentro de la aplicación, que permanece visible hasta que el usuario lo cierra. El historial grafica la evolución de la temperatura y lista cada muestra con su marca de tiempo y su estado.

@@grid2 informe/img/alerta.png | informe/img/historial.png | Figura 3. Alerta por temperatura (a) e historial de telemetría con 18 muestras (b).

Las decisiones de diseño priorizaron la lectura rápida en un contexto de conducción: tipografía grande para las métricas, contraste alto, color verde para el estado normal y rojo para la alerta, y un único gesto para volver al monitoreo. Los componentes respetan un área táctil mínima de 48 dp y declaran descripciones de accesibilidad para los lectores de pantalla.

## V.3 Integración de hardware

La aplicación se comunica con el hardware por dos caminos. El camino principal es indirecto: la app consulta la API, esta lee DynamoDB y DynamoDB recibe lo que el ESP32 publicó en AWS IoT Core. El camino secundario es directo y local, mediante USB OTG y el protocolo serie que el firmware expone para diagnóstico. La Figura 4 muestra ambos recorridos.

![Figura 4. Arquitectura de integración: aplicación, API, servicios de AWS y dispositivo.](informe/img/arquitectura.png)

El camino principal usa HTTPS con un token JWT en la cabecera `Authorization`. El interceptor de OkHttp añade el token a cada solicitud y, si la API responde 401, borra la sesión y devuelve al usuario a la pantalla de acceso. La Tabla 10 describe los endpoints utilizados.

@caption Tabla 10. Endpoints de la API consumidos por la aplicación.

| Método y ruta | Autenticación | Función | Respuesta |
|---|---|---|---|
| `GET /api/health` | No | Estado del servicio y de la base | 200 con `cloud`, `db` y `mqtt` |
| `POST /api/register` | No | Crear usuario | 201, 400 o 409 |
| `POST /api/login` | No | Obtener el JWT | 200 con token y datos del usuario |
| `GET /api/vehicle/status` | JWT | Última telemetría | 200 con once campos y `source` |
| `GET /api/vehicle/history` | JWT | Últimas muestras | 200 con la lista ordenada por `ts` |

La pantalla de monitoreo consulta el estado cada 10 s mientras está visible y se detiene cuando la aplicación pasa a segundo plano, para no consumir batería ni cuota de API. El historial se solicita al abrir la pantalla, con un límite de 50 muestras. La respuesta de estado incluye el campo `offline`, que el backend calcula comparando la marca de tiempo del dato con la hora actual: si la diferencia supera los 60 s, la aplicación muestra «SIN CONEXIÓN» y conserva las últimas lecturas en lugar de vaciar las tarjetas.

El camino local se conserva de la etapa anterior: la pantalla «Serie USB» abre el puerto con la biblioteca `usb-serial-for-android` y muestra las tramas que el ESP32 emite por USB. Se utiliza para verificar el enlace cuando no hay red y para depurar el protocolo, pero no es necesario para la operación normal.

## V.4 Pruebas y validación

Las pruebas de la aplicación cubrieron instalación, autenticación, monitoreo, alertas, historial y comportamiento sin conexión. La Tabla 11 resume los resultados.

@caption Tabla 11. Pruebas de la aplicación móvil y resultados obtenidos.

| ID | Prueba | Resultado |
|---|---|---|
| D1 | Instalación del APK | Instalado como `com.example.u4`, convive con la versión anterior |
| D2 | Registro desde la app | Usuario creado; el duplicado responde 409 |
| D3 | Inicio de sesión | Token almacenado y acceso al monitoreo |
| D4 | Monitoreo con datos reales | 1077–1227 rpm, 0 km/h, 45→64 °C, 13,9–14,1 V, «EN VIVO» |
| D5 | PID no soportado | Combustible «N/D» en monitoreo e historial |
| D6 | Alerta por temperatura | 95 °C dispara sonido, vibración y notificación |
| D7 | Alerta visual | Banner «ALERTA DEL VEHÍCULO» con el umbral y botón «Cerrar» |
| D8 | Botón de prueba | Notificación emergente «Prueba de alerta U4» |
| D9 | Pérdida de conexión | «SIN CONEXIÓN» con la última actualización y valores retenidos |
| D10 | Historial | 18 muestras y gráfico de temperatura |

La prueba de extremo a extremo se realizó con el vehículo encendido y la aplicación en un emulador Android con acceso a la API desplegada. El registro y el inicio de sesión se validaron primero contra la API y luego desde la interfaz; el monitoreo mostró telemetría real con origen `dynamodb`, y el historial recuperó las muestras publicadas por el ESP32. En una segunda sesión se apagó el motor y se esperó más de 60 s: la aplicación cambió a «SIN CONEXIÓN» y mantuvo la última lectura, que era el comportamiento esperado.

Durante las pruebas se detectaron y corrigieron tres defectos. El backend marcaba `offline` como falso para cualquier dato almacenado, de modo que la aplicación seguía en «EN VIVO» con información antigua; se incorporó el umbral de 60 s. La pantalla mostraba la hora del sondeo en lugar de la hora del dato; se comenzó a usar `timestamp` de la respuesta. Y el script de despliegue borraba el secreto JWT cuando no encontraba el archivo de entorno; ahora conserva el valor existente en la función.

En el plano de seguridad se verificó que el repositorio no contiene certificados, claves ni archivos de entorno; que un JWT alterado o vencido responde 401; que el validador rechaza una HMAC incorrecta y un mensaje repetido; y que la política IoT impide la conexión de un `clientId` no autorizado. El limitador de API Gateway respondió 429 en las pruebas de ráfaga sobre login y registro.

## V.5 Escalabilidad

La arquitectura actual sirve a un vehículo y a un usuario, pero los componentes elegidos permiten crecer sin rediseño. La Tabla 12 resume las funcionalidades que se incorporarían para una implementación industrial, su beneficio y el esfuerzo estimado.

@caption Tabla 12. Funcionalidades de escalabilidad y su prioridad.

| Funcionalidad | Beneficio | Esfuerzo | Dependencia |
|---|---|---|---|
| Relación usuario–vehículo y multiempresa | Varios vehículos y cuentas por organización | Medio | Cambio de modelo en DynamoDB |
| Notificaciones push (FCM) | Alertas sin sondeo constante | Bajo | Servicio de mensajería |
| Actualización OTA del firmware | Correcciones sin retirar el equipo | Medio | Almacenamiento y firma |
| GPS y geocercas | Ubicación, rutas y control de zonas | Medio | Módulo GNSS |
| Conectividad celular LTE-M | Operación fuera de cobertura WiFi | Medio | SIM y módem |
| Analítica y tableros de flota | Indicadores de uso y mantenimiento | Alto | Almacén de datos |
| Detección de fallas y mantenimiento predictivo | Menos detenciones no programadas | Alto | Historial y modelos |
| API para terceros | Integración con ERP y sistemas de flota | Medio | Gestión de credenciales |

El crecimiento horizontal está respaldado por los servicios gestionados: DynamoDB admite particiones por `deviceId`, Lambda escala por invocación y API Gateway aplica cuotas por ruta. El límite práctico no es la infraestructura, sino la calidad de la conectividad en el vehículo y la cobertura de PIDs del modelo. Para una flota conviene sustituir el WiFi por LTE-M y añadir almacenamiento en el dispositivo para operar en zonas sin cobertura, de modo que los mensajes se sincronicen cuando se recupere la red.

## V.6 Repositorio y video demostrativo

El código fuente de la aplicación Android, junto con el firmware del ESP32, los scripts de infraestructura y esta documentación, se publica en un repositorio público de GitHub: https://github.com/Elmemo2/u4-telemetria-vehicular-iot

El repositorio no incluye el APK ni los certificados. El APK se regenera con Gradle y los certificados se crean con `setup_esp32_thing.py`; de este modo no se exponen claves privadas ni el archivo `secrets.h`. El video demostrativo se entrega en la carpeta `video/` del repositorio y su enlace público queda como [Completar enlace del video].
