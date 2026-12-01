#pragma once

// Copiar a secrets.h y completar con los datos reales.
// secrets.h está ignorado por Git.
// El ESP32 solo soporta WiFi 2.4 GHz: un SSID de 5 GHz da WL_NO_SSID_AVAIL.

#define WIFI_SSID "CAMBIAR_SSID"
#define WIFI_PASSWORD "CAMBIAR_PASSWORD"

#define MQTT_HOST "10.0.0.10"
#define MQTT_PORT 1883
#define MQTT_USER "eva3-esp32"
#define MQTT_PASSWORD "CAMBIAR_PASSWORD_MQTT"

// Misma clave que EVA3_HMAC_KEY en el gateway.
#define EVA3_HMAC_KEY "CAMBIAR_CLAVE_HMAC_LARGA"
