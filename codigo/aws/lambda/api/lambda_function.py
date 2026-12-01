"""API de lectura de EVA3 sobre Lambda + API Gateway HTTP API (Etapa 4B).

Sirve los mismos endpoints que consume la app Android:

    GET /api/health
    GET /api/vehicle/status
    GET /api/vehicle/history?limit=50

Los datos salen de DynamoDB (tabla `eva3_telemetry`), que llena la regla de
AWS IoT. La conversion item -> JSON de la app se reutiliza desde
`dynamodb_repo.py` (se empaqueta junto a este archivo) para no duplicar el
contrato.

Autenticacion: el mismo JWT HS256 que emite el backend Flask. Se valida la
firma y la expiracion con la libreria estandar, sin dependencias extra.
"""

import base64
import hashlib
import hmac
import json
import os
import time
from typing import Any, Dict, Optional, Tuple

import boto3

from dynamodb_repo import DynamoTelemetryRepo, to_api_history, to_api_status

TABLE_NAME = os.environ.get("TABLE_NAME", "eva3_telemetry")
REGION = os.environ.get("AWS_REGION", "us-east-1")
DEVICE_ID = os.environ.get("DEVICE_ID", "esp32-eva3-01")
JWT_SECRET = os.environ.get("JWT_SECRET_KEY", "")
# Si el ultimo dato es mas viejo que esto, el dispositivo se considera caido.
FRESH_WINDOW_S = int(os.environ.get("FRESH_WINDOW_S", "120"))
API_VERSION = "4.0.0"

CORS_HEADERS = {
    "Access-Control-Allow-Origin": "*",
    "Access-Control-Allow-Headers": "Content-Type,Authorization",
    "Access-Control-Allow-Methods": "GET,OPTIONS",
    "Content-Type": "application/json",
}

_repo: Optional[DynamoTelemetryRepo] = None


def repo() -> DynamoTelemetryRepo:
    global _repo
    if _repo is None:
        _repo = DynamoTelemetryRepo(TABLE_NAME, REGION)
    return _repo


def default_status() -> Dict[str, Any]:
    return {
        "vehicleStatus": "SIN_CONEXION",
        "rpm": 0,
        "speed": 0,
        "temperature": 0,
        "voltage": 0.0,
        "fuel": 0,
        "engineStatus": "SIN_DATOS",
        "capabilities": {},
        "timestamp": 0,
        "source": "none",
        "offline": True,
    }


def _b64url(texto: str) -> bytes:
    return base64.urlsafe_b64decode(texto + "=" * (-len(texto) % 4))


def verify_jwt(token: str) -> Tuple[bool, str]:
    """Valida firma HS256 y expiracion. Devuelve (valido, motivo)."""
    if not JWT_SECRET:
        return False, "JWT_SECRET_KEY no configurado en la funcion"
    partes = token.split(".")
    if len(partes) != 3:
        return False, "token mal formado"
    try:
        firma = _b64url(partes[2])
        esperada = hmac.new(
            JWT_SECRET.encode("utf-8"),
            f"{partes[0]}.{partes[1]}".encode("utf-8"),
            hashlib.sha256,
        ).digest()
        if not hmac.compare_digest(firma, esperada):
            return False, "firma invalida"
        claims = json.loads(_b64url(partes[1]))
    except (ValueError, json.JSONDecodeError):
        return False, "token ilegible"

    ahora = time.time()
    if "exp" in claims and float(claims["exp"]) < ahora:
        return False, "token expirado"
    if "nbf" in claims and float(claims["nbf"]) > ahora + 30:
        return False, "token aun no valido"
    return True, ""


def _respuesta(codigo: int, cuerpo: Any, extra: Optional[Dict[str, str]] = None):
    headers = dict(CORS_HEADERS)
    if extra:
        headers.update(extra)
    return {
        "statusCode": codigo,
        "headers": headers,
        "body": json.dumps(cuerpo, ensure_ascii=False),
    }


def _token_del_evento(event: Dict[str, Any]) -> str:
    headers = {k.lower(): v for k, v in (event.get("headers") or {}).items()}
    autorizacion = headers.get("authorization", "")
    if autorizacion.lower().startswith("bearer "):
        return autorizacion[7:].strip()
    return ""


def health() -> Dict[str, Any]:
    resultado = {"cloud": "down", "mqtt": "down", "db": "down"}
    ultimo = None
    try:
        ultimo = repo().latest(DEVICE_ID)
        resultado["cloud"] = "ok"
        resultado["db"] = "ok"
    except Exception:  # noqa: BLE001 - el health debe responder siempre
        pass

    if ultimo is not None:
        ts = int(ultimo.get("ts", 0))
        if ts and time.time() * 1000 - ts <= FRESH_WINDOW_S * 1000:
            resultado["mqtt"] = "ok"

    estado = "ok" if all(v == "ok" for v in resultado.values()) else "degraded"
    return {
        "service": "EVA3 API",
        "version": API_VERSION,
        "status": estado,
        **resultado,
    }


def status() -> Dict[str, Any]:
    item = repo().latest(DEVICE_ID)
    if item is None:
        return default_status()
    return to_api_status(item)


def history(limit: int) -> list:
    items = repo().history(DEVICE_ID, limit=limit)
    return [to_api_history(item) for item in items]


def handler(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    metodo = (
        event.get("requestContext", {}).get("http", {}).get("method")
        or event.get("httpMethod")
        or "GET"
    ).upper()
    ruta = event.get("rawPath") or event.get("path") or "/"

    if metodo == "OPTIONS":
        return _respuesta(204, {})

    if ruta == "/api/health" and metodo == "GET":
        return _respuesta(200, health())

    if ruta in ("/api/vehicle/status", "/api/vehicle/history") and metodo == "GET":
        token = _token_del_evento(event)
        if not token:
            return _respuesta(
                401, {"success": False, "message": "Falta el token de sesion."}
            )
        valido, motivo = verify_jwt(token)
        if not valido:
            return _respuesta(
                401, {"success": False, "message": f"Token invalido: {motivo}."}
            )

        try:
            if ruta == "/api/vehicle/status":
                return _respuesta(200, status())

            parametros = event.get("queryStringParameters") or {}
            try:
                limite = int(parametros.get("limit", 50))
            except (TypeError, ValueError):
                limite = 50
            limite = max(1, min(limite, 200))
            return _respuesta(
                200, history(limite), {"X-Data-Source": "dynamodb"}
            )
        except Exception as error:  # noqa: BLE001
            return _respuesta(
                503,
                {
                    "success": False,
                    "message": f"DynamoDB no disponible: {error}",
                },
            )

    return _respuesta(404, {"success": False, "message": "Ruta no encontrada."})
