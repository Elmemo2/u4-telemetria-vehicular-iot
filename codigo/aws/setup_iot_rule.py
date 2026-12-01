"""Crea la regla de AWS IoT que guarda cada telemetria en DynamoDB (Etapa 4).

Flujo:

    ESP32 --MQTT/TLS--> AWS IoT Core --regla--> DynamoDB (eva3_telemetry)

La regla copia el JSON tal como lo publica el ESP32. El item resultante tiene
exactamente las claves que espera raspberry-api/dynamodb_repo.py:
`deviceId` (HASH), `ts` (RANGE) y los campos numericos del contrato.

Uso:
    raspberry-api\\venv\\Scripts\\python.exe aws\\setup_iot_rule.py
    raspberry-api\\venv\\Scripts\\python.exe aws\\setup_iot_rule.py --role-arn <arn>

Credenciales: las de AWS Academy (AWS_ACCESS_KEY_ID, AWS_SECRET_ACCESS_KEY y
AWS_SESSION_TOKEN) o el archivo ~/.aws/credentials.
"""

import argparse
import json
import sys
from typing import Optional

try:
    import boto3
    from botocore.exceptions import BotoCoreError, ClientError, NoCredentialsError
except ImportError:
    raise SystemExit(
        "Falta boto3. Usa el Python de raspberry-api/venv o instala boto3."
    )

REGION = "us-east-1"
TABLE_NAME = "eva3_telemetry"
RULE_NAME = "eva3_telemetry_a_dynamodb"
TOPIC_PATTERN = "eva3/telemetry/+"
ROLE_NAME = "EVA3-IoT-DynamoDB-Role"

# SELECT explicito: solo se guarda lo que el contrato define, y asi un campo
# nuevo en el JSON no entra a DynamoDB sin actualizar la regla a proposito.
SQL = (
    "SELECT deviceId, ts, seq, rpm, speed, temperature, voltage, fuel, "
    "vehicleStatus, engineStatus, capabilities, hmac "
    "FROM 'eva3/telemetry/+'"
)

TRUST_POLICY = {
    "Version": "2012-10-17",
    "Statement": [
        {
            "Effect": "Allow",
            "Principal": {"Service": "iot.amazonaws.com"},
            "Action": "sts:AssumeRole",
        }
    ],
}


def role_policy(table_arn: str) -> dict:
    return {
        "Version": "2012-10-17",
        "Statement": [
            {
                "Effect": "Allow",
                "Action": "dynamodb:PutItem",
                "Resource": table_arn,
            }
        ],
    }


def trust_allows_iot(role: dict) -> bool:
    """True si el rol puede ser asumido por iot.amazonaws.com."""
    documento = role.get("AssumeRolePolicyDocument", {})
    if isinstance(documento, str):
        documento = json.loads(documento)
    for statement in documento.get("Statement", []):
        principal = statement.get("Principal", {})
        servicios = principal.get("Service", [])
        if isinstance(servicios, str):
            servicios = [servicios]
        if "iot.amazonaws.com" in servicios:
            return True
    return False


def pick_role(iam, table_arn: str, forced_arn: Optional[str]) -> str:
    if forced_arn:
        print(f"  rol indicado: {forced_arn}")
        return forced_arn

    # AWS Academy crea LabRole con permisos amplios; si confia en IoT se usa.
    try:
        lab = iam.get_role(RoleName="LabRole")["Role"]
        if trust_allows_iot(lab):
            print("  rol: LabRole (ya confia en iot.amazonaws.com)")
            return lab["Arn"]
        print("  LabRole no confia en iot.amazonaws.com; se crea un rol propio")
    except ClientError as error:
        if error.response["Error"]["Code"] != "NoSuchEntity":
            raise
        print("  no existe LabRole; se crea un rol propio")

    try:
        role = iam.get_role(RoleName=ROLE_NAME)["Role"]
        print(f"  rol existente: {ROLE_NAME}")
    except ClientError as error:
        if error.response["Error"]["Code"] != "NoSuchEntity":
            raise
        role = iam.create_role(
            RoleName=ROLE_NAME,
            AssumeRolePolicyDocument=json.dumps(TRUST_POLICY),
            Description="Permite a la regla de IoT escribir telemetria en DynamoDB",
        )["Role"]
        print(f"  rol creado: {ROLE_NAME}")

    iam.put_role_policy(
        RoleName=ROLE_NAME,
        PolicyName="EVA3-IoT-DynamoDB-PutItem",
        PolicyDocument=json.dumps(role_policy(table_arn)),
    )
    print("  politica del rol actualizada (dynamodb:PutItem)")
    return role["Arn"]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--table", default=TABLE_NAME)
    parser.add_argument("--rule", default=RULE_NAME)
    parser.add_argument("--topic", default=TOPIC_PATTERN)
    parser.add_argument(
        "--role-arn",
        default=None,
        help="ARN del rol que usa la regla (por defecto LabRole o uno propio)",
    )
    args = parser.parse_args()

    iot = boto3.client("iot", region_name=REGION)
    iam = boto3.client("iam")
    dynamodb = boto3.client("dynamodb", region_name=REGION)

    try:
        descripcion = dynamodb.describe_table(TableName=args.table)["Table"]
        table_arn = descripcion["TableArn"]
        claves = [
            (k["AttributeName"], k["KeyType"]) for k in descripcion["KeySchema"]
        ]
        print(f"Tabla {args.table}: {claves}")
    except NoCredentialsError:
        print("No se pudieron usar las credenciales de AWS.")
        print("Carga AWS_ACCESS_KEY_ID, AWS_SECRET_ACCESS_KEY y AWS_SESSION_TOKEN")
        print("desde AWS Academy -> AWS Details -> AWS CLI.")
        return 1
    except ClientError as error:
        print(f"No se pudo describir la tabla {args.table}: {error}")
        return 1

    if set(claves) != {("deviceId", "HASH"), ("ts", "RANGE")}:
        print("La tabla no tiene las claves esperadas (deviceId, ts).")
        print("Ajusta la regla antes de continuar.")
        return 1

    try:
        print("Rol de la regla:")
        role_arn = pick_role(iam, table_arn, args.role_arn)
        print(f"  ARN: {role_arn}")

        accion = {
            "dynamoDBv2": {
                "roleArn": role_arn,
                "putItem": {"tableName": args.table},
            }
        }

        existente = None
        for regla in iot.list_topic_rules().get("rules", []):
            if regla["ruleName"] == args.rule:
                existente = regla
                break

        if existente is None:
            iot.create_topic_rule(
                ruleName=args.rule,
                topicRulePayload={
                    "sql": SQL,
                    "actions": [accion],
                    "ruleDisabled": False,
                    "awsIotSqlVersion": "2016-03-23",
                },
            )
            print(f"Regla creada: {args.rule}")
        else:
            iot.replace_topic_rule(
                ruleName=args.rule,
                topicRulePayload={
                    "sql": SQL,
                    "actions": [accion],
                    "ruleDisabled": False,
                    "awsIotSqlVersion": "2016-03-23",
                },
            )
            print(f"Regla actualizada: {args.rule}")

        print(f"  SQL: {SQL}")
        print(f"  Topico: {args.topic}")
        print(f"  Destino: DynamoDB {args.table}")
    except NoCredentialsError:
        print("No se pudieron usar las credenciales de AWS.")
        print("Carga AWS_ACCESS_KEY_ID, AWS_SECRET_ACCESS_KEY y AWS_SESSION_TOKEN")
        print("desde AWS Academy -> AWS Details -> AWS CLI.")
        return 1
    except (ClientError, BotoCoreError) as error:
        print(f"Error de AWS: {error}")
        return 1

    print("\nListo. Cada mensaje publicado en eva3/telemetry/<deviceId>")
    print(f"se guarda en la tabla {args.table}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
