# Certificados del ESP32

Esta carpeta **no se versiona** (ver `.gitignore`); solo se guarda este README.

## Qué archivos espera el firmware

`aws_iot.cpp` incrusta los certificados en el binario con
`board_build.embed_txtfiles` y los referencia por el nombre del archivo, así que
los nombres son fijos:

| Archivo | Uso |
|---|---|
| `root-ca.pem` | CA raíz de AWS IoT Core (Amazon Root CA 1) |
| `device.crt.pem` | Certificado del thing del ESP32 |
| `device.key.pem` | Clave privada del thing (ECC P-256) |

> El símbolo del linker se deriva del nombre: `certs/device.crt.pem` produce
> `_binary_certs_device_crt_pem_start`. Si cambias un nombre, hay que ajustar los
> `extern ... asm(...)` en `src/aws_iot.cpp`.

## Certificados reales (U4)

Se generan con el script de AWS, que crea el thing, la política y el
certificado, y descarga las tres piezas:

```powershell
python codigo\aws\setup_esp32_thing.py --ecc
```

Luego se copian aquí como `root-ca.pem`, `device.crt.pem` y `device.key.pem`.
La CA raíz se descarga una vez desde
`https://www.amazontrust.com/repository/AmazonRootCA1.pem`.

## Certificado instalado

En la copia local ya están los certificados reales de U4:

| Archivo | Contenido |
|---|---|
| `root-ca.pem` | Amazon Root CA 1 (`CN=Amazon Root CA 1`) |
| `device.crt.pem` | certificado ECC P-256 del thing `esp32-u4-01` |
| `device.key.pem` | clave privada del certificado (ignorada por Git) |

El certificado se emitió con `setup_esp32_thing.py --ecc --force` y quedó
adjunto al thing `esp32-u4-01` y a la política `U4-ESP32-Policy`.

## Reglas

- No commitear `*.pem`, `*.key` ni `*.crt` (ya están ignorados).
- No compartir la clave privada del thing.
- Si se filtra, desactivar el certificado en AWS IoT Core y generar otro.
