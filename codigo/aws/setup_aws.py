#!/usr/bin/env python3
"""Crea la tabla DynamoDB de telemetria de U4 usando boto3.

Herramienta de apoyo para el flujo de la Unidad 4. La tabla tambien se puede
crear con `create_table.sh`; la politica y el certificado del ESP32 los crea
`setup_esp32_thing.py`, y la regla IoT la crea `setup_iot_rule.py`.

Uso (desde la raiz del entregable):
    python codigo/aws/setup_aws.py [--test-write]

Requiere credenciales de AWS Academy en el entorno:
    AWS_ACCESS_KEY_ID, AWS_SECRET_ACCESS_KEY, AWS_SESSION_TOKEN
"""
import argparse
import os
import sys

import boto3
from botocore.exceptions import ClientError

REGION = os.environ.get("AWS_REGION", "us-east-1")
TABLE = os.environ.get("U4_TABLE", "u4_telemetry")


def ensure_table(dynamodb):
    try:
        dynamodb.describe_table(TableName=TABLE)
        print(f"[ok] tabla {TABLE} ya existe")
        return
    except ClientError as error:
        if error.response["Error"]["Code"] != "ResourceNotFoundException":
            raise

    print(f"[..] creando tabla {TABLE}")
    kwargs = dict(
        TableName=TABLE,
        AttributeDefinitions=[
            {"AttributeName": "deviceId", "AttributeType": "S"},
            {"AttributeName": "ts", "AttributeType": "N"},
        ],
        KeySchema=[
            {"AttributeName": "deviceId", "KeyType": "HASH"},
            {"AttributeName": "ts", "KeyType": "RANGE"},
        ],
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


def test_write(session):
    item = {"deviceId": "u4-selftest", "ts": 1, "seq": 0, "origin": "setup"}
    table = session.resource("dynamodb").Table(TABLE)
    table.put_item(Item=item)
    got = table.get_item(Key={"deviceId": item["deviceId"], "ts": item["ts"]})["Item"]
    table.delete_item(Key={"deviceId": item["deviceId"], "ts": item["ts"]})
    assert got["deviceId"] == item["deviceId"]
    print("[ok] escritura/lectura/borrado en DynamoDB verificado")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--test-write", action="store_true")
    args = parser.parse_args()

    session = boto3.Session(region_name=REGION)
    identity = session.client("sts").get_caller_identity()
    print(f"[i] cuenta {identity['Account']} / {identity['Arn']}")

    dynamodb = session.client("dynamodb")
    ensure_table(dynamodb)
    if args.test_write:
        test_write(session)

    print("\nListo. Tabla:", TABLE)
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as error:  # noqa: BLE001
        print(f"ERROR: {error}", file=sys.stderr)
        raise
