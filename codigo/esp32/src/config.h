#pragma once

// Identidad y tiempos del dispositivo.
#define DEVICE_ID "esp32-eva3-01"
#define FIRMWARE_VERSION "1.2.0"
#define STAGE1_VERSION "1.3.0-etapa1"
#define STAGE2_VERSION "1.4.0-etapa2"
#define STAGE3_VERSION "1.5.1-etapa3"

// Frecuencias de operación.
#define PUBLISH_INTERVAL_MS 10000UL
#define WIFI_RETRY_MS 5000UL
#define WIFI_CONNECT_TIMEOUT_MS 15000UL
#define MQTT_RETRY_MS 5000UL
#define SERIAL_BAUD 115200

// Topics MQTT locales y en AWS IoT Core.
#define TOPIC_TELEMETRY "eva3/telemetry/" DEVICE_ID
#define TOPIC_COMMANDS "eva3/commands/" DEVICE_ID
#define TOPIC_ACKS "eva3/acks/" DEVICE_ID
#define TOPIC_STATUS "eva3/status/" DEVICE_ID

// --- Etapa 3: AWS IoT Core (MQTT sobre TLS 8883, certificado X.509) ---
#define AWS_IOT_HOST "a352w1wx03ksiu-ats.iot.us-east-1.amazonaws.com"
#define AWS_IOT_PORT 8883
// El clientId debe estar permitido por la politica IoT del certificado.
// El clientId coincide con el deviceId y con el thing de AWS IoT.
#define AWS_IOT_CLIENT_ID DEVICE_ID
#define AWS_IOT_KEEPALIVE_S 30
#define AWS_IOT_SOCKET_TIMEOUT_S 10
// El Bluetooth clasico comparte radio con el WiFi (coexistencia): durante el
// escaneo del ELM327 el handshake TLS se ralentiza y 15 s no alcanzan.
#define AWS_IOT_HANDSHAKE_TIMEOUT_S 40
// El JSON ronda los 400 bytes; 1 KB deja margen para topic y cabeceras.
#define MQTT_BUFFER_SIZE 1024
#define AWS_IOT_BACKOFF_MIN_MS 3000UL
#define AWS_IOT_BACKOFF_MAX_MS 30000UL

// --- Etapa 1: enlace Bluetooth Classic con el ELM327 ---
// Nombre que anuncia el adaptador (referencia; el codigo acepta OBD*/ELM*).
#define OBD_BT_DEVICE_NAME "OBDII"
// Este clon puede dejar de anunciar el nombre y cambiar de MAC entre
// encendidos, asi que NO se fija una MAC. Se identifica por nombre o por
// COD 0x001F00 (modulo serie generico), que si se mantiene.
#define OBD_BT_MAC ""
// COD que anuncio el ELM327 del proyecto (sin clase de dispositivo principal).
#define OBD_BT_COD 0x001F00UL
// Nombre local con el que el ESP32 se presenta en el aire.
#define OBD_BT_LOCAL_NAME "ESP32-EVA3"
// Este clon solo abre el canal SPP sin autenticacion: no se usan PIN.

// Tiempos del protocolo OBD-II (en milisegundos).
#define OBD_CMD_TIMEOUT_MS 1200
#define OBD_SEARCH_TIMEOUT_MS 10000
#define OBD_INIT_TIMEOUT_MS 3000
#define OBD_QUERY_GAP_MS 100UL
#define OBD_RECONNECT_MIN_MS 3000UL
#define OBD_RECONNECT_MAX_MS 30000UL
// Si una metrica no se refresca en este tiempo, pasa a N/D. Evita mostrar
// el ultimo valor como si fuera actual cuando se apaga el motor.
#define OBD_STALE_MS 4000UL
// Si el motor no responde durante este tiempo, se reinicia el enlace
// Bluetooth (por si el stack quedo "colgado" con la conexion marcada viva).
#define OBD_LINK_LOST_MS 60000UL
