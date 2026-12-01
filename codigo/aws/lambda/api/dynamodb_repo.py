"""Repositorio DynamoDB de telemetría de U4."""
import time
from datetime import datetime, timezone
from decimal import Decimal
from typing import Any, Dict, List, Optional

import boto3
from boto3.dynamodb.conditions import Key

# La telemetria llega cada 10 s; 60 s sin datos se considera estacion.
STALE_AFTER_MS = 60_000


def _normalize(value: Any) -> Any:
    if isinstance(value, Decimal):
        if value == value.to_integral_value():
            return int(value)
        return float(value)
    return value


def normalize_item(item: Dict[str, Any]) -> Dict[str, Any]:
    return {key: _normalize(value) for key, value in item.items()}


def to_dynamo_value(value: Any) -> Any:
    """DynamoDB rechaza float nativo; hay que usar Decimal."""
    if isinstance(value, float):
        return Decimal(str(value))
    if isinstance(value, dict):
        return {key: to_dynamo_value(item) for key, item in value.items()}
    if isinstance(value, list):
        return [to_dynamo_value(item) for item in value]
    return value


def to_api_status(
    item: Dict[str, Any],
    now_ms: Optional[int] = None,
    stale_after_ms: int = STALE_AFTER_MS,
) -> Dict[str, Any]:
    data = normalize_item(item)
    ts = int(data.get("ts", 0) or 0)
    ahora = int(time.time() * 1000) if now_ms is None else int(now_ms)
    vencido = bool(ts) and (ahora - ts) > stale_after_ms
    return {
        "vehicleStatus": data.get("vehicleStatus", "CONNECTED"),
        "rpm": data.get("rpm", 0),
        "speed": data.get("speed", 0),
        "temperature": data.get("temperature", 0),
        "voltage": data.get("voltage", 0.0),
        "fuel": data.get("fuel", 0),
        "engineStatus": data.get("engineStatus", "NORMAL"),
        "capabilities": data.get("capabilities", {}),
        "timestamp": ts,
        "source": "dynamodb",
        "offline": vencido,
    }


def to_api_history(item: Dict[str, Any]) -> Dict[str, Any]:
    data = normalize_item(item)
    ts = int(data.get("ts", 0))
    created_at = datetime.fromtimestamp(ts / 1000.0, tz=timezone.utc).isoformat()
    return {
        "id": ts,
        "rpm": data.get("rpm", 0),
        "speed": data.get("speed", 0),
        "temperature": data.get("temperature", 0),
        "voltage": data.get("voltage", 0.0),
        "fuel": data.get("fuel", 0),
        "vehicle_status": data.get("vehicleStatus", "CONNECTED"),
        "engine_status": data.get("engineStatus", "NORMAL"),
        "created_at": created_at,
    }


class DynamoTelemetryRepo:
    def __init__(
        self,
        table_name: str,
        region: str,
        resource: Optional[Any] = None,
    ):
        self.table_name = table_name
        self.region = region
        self._resource = resource
        self._table = None

    @property
    def table(self):
        if self._table is None:
            resource = self._resource or boto3.resource(
                "dynamodb", region_name=self.region
            )
            self._table = resource.Table(self.table_name)
        return self._table

    def put(self, item: Dict[str, Any]) -> None:
        self.table.put_item(Item=to_dynamo_value(item))

    def latest(self, device_id: str) -> Optional[Dict[str, Any]]:
        response = self.table.query(
            KeyConditionExpression=Key("deviceId").eq(device_id),
            ScanIndexForward=False,
            Limit=1,
        )
        items = response.get("Items", [])
        return normalize_item(items[0]) if items else None

    def history(self, device_id: str, limit: int = 50) -> List[Dict[str, Any]]:
        response = self.table.query(
            KeyConditionExpression=Key("deviceId").eq(device_id),
            ScanIndexForward=False,
            Limit=max(1, min(limit, 200)),
        )
        return [normalize_item(item) for item in response.get("Items", [])]
