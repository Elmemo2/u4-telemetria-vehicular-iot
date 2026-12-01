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

## Placeholders (solo para compilar)

Si existen `root-ca.pem`, `device.crt.pem` y `device.key.pem` con
`CN=PLACEHOLDER-NO-USAR-*` y un archivo `PLACEHOLDER_CERTS_NO_USAR.txt`, son
certificados de relleno: **el firmware compila pero no conecta a AWS**. Nunca
deben grabarse en un dispositivo que deba publicar; se reemplazan por los
reales antes de la prueba con el vehículo.

## Reglas

- No commitear `*.pem`, `*.key` ni `*.crt` (ya están ignorados).
- No compartir la clave privada del thing.
- Si se filtra, desactivar el certificado en AWS IoT Core y generar otro.
