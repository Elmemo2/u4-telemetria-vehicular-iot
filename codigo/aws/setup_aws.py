#!/usr/bin/env python3
"""Crea la tabla DynamoDB y la política IoT de EVA3 usando boto3.

Uso:
    python aws/setup_aws.py [--test-write]

Requiere credenciales de AWS Academy en el entorno:
    AWS_ACCESS_KEY_ID, AWS_SECRET_ACCESS_KEY, AWS_SESSION_TOKEN
"""
import argparse
import json
import os
import sys
from pathlib import Path

import boto3
from botocore.exceptions import ClientError

REGION = os.environ.get("AWS_REGION", "us-east-1")
TABLE = os.environ.get("EVA3_TABLE", "eva3_telemetry")
THING = os.environ.get("EVA3_THING", "RASPBERRYpi")
POLICY = os.environ.get("EVA3_POLICY", "EVA3-Pi-Policy")
POLICY_FILE = Path(__file__).with_name("iot-policy.json")


def ensure_table(dynamodb):
    try:
        dynamodb.describe_table(TableName=TABLE)
        print(f"[ok] tabla {TABLE} ya existe")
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
            print(f"[!!] PAY_PER_REQUEST falló: {create_error}; usando capacidad 5/5")
            kwargs.pop("BillingMode")
            kwargs["ProvisionedThroughput"] = {
                "ReadCapacityUnits": 5,
                "WriteCapacityUnits": 5,
            }
            dynamodb.create_table(**kwargs)
        dynamodb.get_waiter("table_exists").wait(TableName=TABLE)
        print(f"[ok] tabla {TABLE} activa")


def ensure_policy(iot):
    document = POLICY_FILE.read_text(encoding="utf-8")
    try:
        iot.create_policy(policyName=POLICY, policyDocument=document)
        print(f"[ok] política {POLICY} creada")
        return
    except ClientError as error:
        if error.response["Error"]["Code"] != "ResourceAlreadyExistsException":
            raise

    print(f"[..] política {POLICY} ya existe; creando nueva versión")
    versions = iot.list_policy_versions(policyName=POLICY)["policyVersions"]
    if len(versions) >= 5:
        oldest = sorted(versions, key=lambda v: v["createDate"])[0]
        if not oldest["isDefaultVersion"]:
            iot.delete_policy_version(
                policyName=POLICY, policyVersionId=oldest["policyVersionId"]
            )
    iot.create_policy_version(
        policyName=POLICY,
        policyDocument=document,
        setAsDefault=True,
    )
    print(f"[ok] política {POLICY} actualizada")


def attach_to_thing(iot):
    principals = iot.list_thing_principals(thingName=THING)["principals"]
    if not principals:
        print(f"[!!] el Thing {THING} no tiene certificados; crea uno en AWS IoT Core")
        return None
    arn = principals[0]
    iot.attach_policy(policyName=POLICY, target=arn)
    print(f"[ok] política {POLICY} adjuntada a {arn}")
    attached = iot.list_attached_policies(target=arn)["policies"]
    print("[i] políticas adjuntas: " + ", ".join(p["policyName"] for p in attached))
    return arn


def test_write(dynamodb):
    item = {"deviceId": "eva3-selftest", "ts": 1, "seq": 0, "origin": "setup"}
    table = dynamodb.Table(TABLE)
    table.put_item(Item=item)
    got = table.get_item(Key={"deviceId": item["deviceId"], "ts": item["ts"]})["Item"]
    table.delete_item(Key={"deviceId": item["deviceId"], "ts": item["ts"]})
    assert got["deviceId"] == item["deviceId"]
    print("[ok] escritura/lectura/borrado en DynamoDB verificado")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--test-write", action="store_true")
    args = parser.parse_args()

    session = boto3.Session(region_name=REGION)
    identity = session.client("sts").get_caller_identity()
    print(f"[i] cuenta {identity['Account']} / {identity['Arn']}")

    dynamodb = session.client("dynamodb")
    iot = session.client("iot")

    ensure_table(dynamodb)
    ensure_policy(iot)
    attach_to_thing(iot)
    if args.test_write:
        test_write(dynamodb)

    print("\nListo. Tabla:", TABLE, "| Política:", POLICY, "| Thing:", THING)


if __name__ == "__main__":
    try:
        main()
    except Exception as error:  # noqa: BLE001
        print(f"ERROR: {error}", file=sys.stderr)
        raise
