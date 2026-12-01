#!/usr/bin/env python3
"""Crea la tabla DynamoDB de usuarios de U4 (`u4_users`).

La tabla guarda un item por RUT normalizado:

- `rut` (String, HASH): RUT sin puntos ni guion, con DV en mayuscula.
- `nombre` (String)
- `password_hash` (String): PBKDF2-HMAC-SHA256 en hexadecimal.
- `salt` (String): sal aleatoria en hexadecimal.
- `iterations` (Number)
- `created_at` (Number): epoch en milisegundos.

Uso (desde la raiz del entregable):
    python codigo/aws/setup_users.py
"""
import os
import sys

import boto3
from botocore.exceptions import ClientError

REGION = os.environ.get("AWS_REGION", "us-east-1")
TABLE = os.environ.get("U4_USERS_TABLE", "u4_users")


def ensure_table(dynamodb):
    try:
        dinamodb_table = dynamodb.describe_table(TableName=TABLE)["Table"]
        print(f"[ok] tabla {TABLE} ya existe ({dinamodb_table['TableStatus']})")
        return
    except ClientError as error:
        if error.response["Error"]["Code"] != "ResourceNotFoundException":
            raise

    print(f"[..] creando tabla {TABLE}")
    kwargs = dict(
        TableName=TABLE,
        AttributeDefinitions=[{"AttributeName": "rut", "AttributeType": "S"}],
        KeySchema=[{"AttributeName": "rut", "KeyType": "HASH"}],
        BillingMode="PAY_PER_REQUEST",
    )
    try:
        dynamodb.create_table(**kwargs)
    except ClientError as create_error:
        print(f"[!!] PAY_PER_REQUEST fallo: {create_error}; usando capacidad 5/5")
        kwargs.pop("BillingMode")
        kwargs["ProvisionedThroughput"] = {
            "ReadCapacityUnits": 5,
            "WriteCapacityUnits": 5,
        }
        dynamodb.create_table(**kwargs)

    dynamodb.get_waiter("table_exists").wait(TableName=TABLE)
    print(f"[ok] tabla {TABLE} activa")


def main() -> int:
    session = boto3.Session(region_name=REGION)
    identity = session.client("sts").get_caller_identity()
    print(f"[i] cuenta {identity['Account']} / {identity['Arn']}")

    dynamodb = session.client("dynamodb")
    ensure_table(dynamodb)

    tabla = dynamodb.describe_table(TableName=TABLE)["Table"]
    print(f"[ok] clave: {[(k['AttributeName'], k['KeyType']) for k in tabla['KeySchema']]}")
    print(f"[ok] ARN: {tabla['TableArn']}")
    print("\nListo. Tabla de usuarios:", TABLE)
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as error:  # noqa: BLE001
        print(f"ERROR: {error}", file=sys.stderr)
        raise
