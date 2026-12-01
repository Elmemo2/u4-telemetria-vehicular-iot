#!/usr/bin/env bash
# Crea la tabla DynamoDB de telemetría de EVA3.
# Requiere credenciales de AWS Academy en el entorno (AWS_ACCESS_KEY_ID,
# AWS_SECRET_ACCESS_KEY, AWS_SESSION_TOKEN) y AWS CLI v2.
set -euo pipefail

REGION="${AWS_REGION:-us-east-1}"
TABLE="${EVA3_TABLE:-eva3_telemetry}"

echo "Región: ${REGION}"
echo "Tabla:  ${TABLE}"

if aws dynamodb describe-table --table-name "${TABLE}" --region "${REGION}" >/dev/null 2>&1; then
  echo "La tabla ${TABLE} ya existe."
  exit 0
fi

# PAY_PER_REQUEST es lo ideal para el laboratorio. Si la cuenta no lo permite,
# usar --billing-mode PROVISIONED con 5 RCU/WCU.
if ! aws dynamodb create-table \
  --table-name "${TABLE}" \
  --attribute-definitions \
    AttributeName=deviceId,AttributeType=S \
    AttributeName=ts,AttributeType=N \
  --key-schema \
    AttributeName=deviceId,KeyType=HASH \
    AttributeName=ts,KeyType=RANGE \
  --billing-mode PAY_PER_REQUEST \
  --region "${REGION}"; then
  echo "PAY_PER_REQUEST falló; reintentando con capacidad provisionada 5/5..."
  aws dynamodb create-table \
    --table-name "${TABLE}" \
    --attribute-definitions \
      AttributeName=deviceId,AttributeType=S \
      AttributeName=ts,AttributeType=N \
    --key-schema \
      AttributeName=deviceId,KeyType=HASH \
      AttributeName=ts,KeyType=RANGE \
    --provisioned-throughput ReadCapacityUnits=5,WriteCapacityUnits=5 \
    --region "${REGION}"
fi

aws dynamodb wait table-exists --table-name "${TABLE}" --region "${REGION}"
echo "Tabla ${TABLE} creada y activa."
