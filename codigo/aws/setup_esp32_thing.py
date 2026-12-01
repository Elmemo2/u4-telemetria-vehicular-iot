#!/usr/bin/env python3
"""Crea el thing y el certificado X.509 del ESP32 en AWS IoT Core.

Genera una politica de minimo privilegio para el dispositivo, crea el thing
`esp32-eva3-01`, emite un certificado y guarda los PEM en esp32/certs/.
La clave privada solo se puede descargar una vez: este script la escribe
directamente en disco.

Requisitos:
    - Credenciales temporales de AWS Academy en el entorno:
      AWS_ACCESS_KEY_ID, AWS_SECRET_ACCESS_KEY, AWS_SESSION_TOKEN
    - boto3 (viene en raspberry-api/venv)

Uso:
    raspberry-api\\venv\\Scripts\\python.exe aws\\setup_esp32_thing.py
    raspberry-api\\venv\\Scripts\\python.exe aws\\setup_esp32_thing.py --ecc --force

--ecc genera una clave ECC P-256 en lugar de RSA 2048. Es la opcion recomendada
para el ESP32: con Bluetooth Classic activo quedan ~55 KB de heap y el handshake
RSA no cabe (MBEDTLS_ERR_SSL_ALLOC_FAILED).

Despues de ejecutarlo, recompila y sube el entorno stage3.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

try:
    import boto3
    from botocore.exceptions import BotoCoreError, ClientError, NoCredentialsError
except ImportError:
    raise SystemExit(
        "Falta boto3. Usa el Python de raspberry-api/venv o instala boto3."
    )

try:
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import ec
    from cryptography.x509.oid import NameOID

    HAS_CRYPTOGRAPHY = True
except ImportError:
    HAS_CRYPTOGRAPHY = False

REGION = "us-east-1"
THING_NAME = "esp32-eva3-01"
POLICY_NAME = "EVA3-ESP32-Policy"

EXTRAS_DIR = Path(__file__).resolve().parents[1]
CERTS_DIR = EXTRAS_DIR / "esp32" / "certs"
CERT_FILE = CERTS_DIR / "device.crt.pem"
KEY_FILE = CERTS_DIR / "device.key.pem"
PUB_FILE = CERTS_DIR / "device.public.key"


def build_policy(account: str) -> dict:
    base = f"arn:aws:iot:{REGION}:{account}"
    return {
        "Version": "2012-10-17",
        "Statement": [
            {
                "Effect": "Allow",
                "Action": "iot:Connect",
                "Resource": f"{base}:client/{THING_NAME}",
            },
            {
                "Effect": "Allow",
                "Action": ["iot:Publish", "iot:Receive"],
                "Resource": f"{base}:topic/eva3/*",
            },
            {
                "Effect": "Allow",
                "Action": "iot:Subscribe",
                "Resource": f"{base}:topicfilter/eva3/*",
            },
        ],
    }


def ensure_policy(iot, account: str) -> None:
    document = build_policy(account)
    try:
        iot.create_policy(policyName=POLICY_NAME, policyDocument=json.dumps(document))
        print(f"  politica creada: {POLICY_NAME}")
        return
    except ClientError as error:
        code = error.response["Error"]["Code"]
        if code != "ResourceAlreadyExistsException":
            raise

    # Si ya existe, se actualiza a la version nueva para no quedar con permisos
    # viejos si el thing cambio de nombre.
    current = iot.get_policy(policyName=POLICY_NAME)
    if json.loads(current["policyDocument"]) == document:
        print(f"  politica ya existente y correcta: {POLICY_NAME}")
        return

    version = iot.create_policy_version(
        policyName=POLICY_NAME,
        policyDocument=json.dumps(document),
        setAsDefault=True,
    )
    print(f"  politica actualizada: {POLICY_NAME} v{version['policyVersionId']}")


def ensure_thing(iot) -> None:
    try:
        iot.create_thing(thingName=THING_NAME)
        print(f"  thing creado: {THING_NAME}")
    except ClientError as error:
        if error.response["Error"]["Code"] != "ResourceAlreadyExistsException":
            raise
        print(f"  thing ya existente: {THING_NAME}")


def main() -> int:
    parser = argparse.ArgumentParser(description="Crea el thing ESP32 en AWS IoT")
    parser.add_argument(
        "--force",
        action="store_true",
        help="emite un certificado nuevo aunque ya existan los archivos locales",
    )
    parser.add_argument(
        "--ecc",
        action="store_true",
        help="certificado ECC P-256 (menos RAM de handshake en el ESP32)",
    )
    args = parser.parse_args()

    if args.ecc and not HAS_CRYPTOGRAPHY:
        raise SystemExit("--ecc necesita el paquete 'cryptography' en este Python.")

    if CERT_FILE.exists() and KEY_FILE.exists() and not args.force:
        if "PENDIENTE" not in CERT_FILE.read_text(encoding="utf-8", errors="replace"):
            print(f"Ya existen {CERT_FILE.name} y {KEY_FILE.name}.")
            print("Usa --force solo si quieres revocar el uso del certificado actual.")
            return 0

    session = boto3.session.Session(region_name=REGION)
    try:
        identity = session.client("sts").get_caller_identity()
    except (NoCredentialsError, BotoCoreError, ClientError) as error:
        print(f"No se pudieron usar las credenciales de AWS: {error}")
        print("Copia AWS_ACCESS_KEY_ID, AWS_SECRET_ACCESS_KEY y AWS_SESSION_TOKEN")
        print("desde AWS Academy -> AWS Details -> AWS CLI.")
        return 1

    account = identity["Account"]
    print(f"Cuenta {account}, region {REGION}")

    iot = session.client("iot")
    ensure_policy(iot, account)
    ensure_thing(iot)

    print("  emitiendo certificado...")
    if args.ecc:
        # ECC P-256: la clave y la firma usan mucha menos RAM que RSA-2048, que
        # es justo el limite del ESP32 cuando Bluetooth Classic esta activo.
        key = ec.generate_private_key(ec.SECP256R1())
        csr = (
            x509.CertificateSigningRequestBuilder()
            .subject_name(
                x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, THING_NAME)])
            )
            .sign(key, hashes.SHA256())
        )
        created = iot.create_certificate_from_csr(
            certificateSigningRequest=csr.public_bytes(
                serialization.Encoding.PEM
            ).decode("ascii"),
            setAsActive=True,
        )
        certificate_pem = created["certificatePem"]
        private_key_pem = key.private_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PrivateFormat.PKCS8,
            encryption_algorithm=serialization.NoEncryption(),
        ).decode("ascii")
        public_key_pem = key.public_key().public_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PublicFormat.SubjectPublicKeyInfo,
        ).decode("ascii")
        print("  tipo: ECC P-256")
    else:
        created = iot.create_keys_and_certificate(setAsActive=True)
        certificate_pem = created["certificatePem"]
        private_key_pem = created["keyPair"]["PrivateKey"]
        public_key_pem = created["keyPair"]["PublicKey"]
        print("  tipo: RSA 2048")

    certificate_arn = created["certificateArn"]

    CERTS_DIR.mkdir(parents=True, exist_ok=True)
    CERT_FILE.write_text(certificate_pem, encoding="utf-8")
    KEY_FILE.write_text(private_key_pem, encoding="utf-8")
    PUB_FILE.write_text(public_key_pem, encoding="utf-8")

    iot.attach_policy(policyName=POLICY_NAME, target=certificate_arn)
    iot.attach_thing_principal(thingName=THING_NAME, principal=certificate_arn)

    print()
    print("Listo.")
    print(f"  certificado : {CERT_FILE}")
    print(f"  clave       : {KEY_FILE}")
    print(f"  ARN         : {certificate_arn}")
    print()
    print("Siguiente paso:")
    print("  pio run -e stage3 -t upload --upload-port COM8")
    print("Los archivos estan ignorados por Git; no los compartas.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
