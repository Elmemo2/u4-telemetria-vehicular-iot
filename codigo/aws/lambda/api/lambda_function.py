"""API de U4 sobre Lambda + API Gateway HTTP API (Etapa 4C).

Sirve los endpoints que consume la app Android:

    GET  /api/health
    POST /api/register
    POST /api/login
    GET  /api/vehicle/status
    GET  /api/vehicle/history?limit=50

Los datos salen de DynamoDB (tabla `u4_telemetry`), que llena la regla de
AWS IoT. Los usuarios viven en `u4_users`; la contrasena se guarda con
PBKDF2-HMAC-SHA256 (nunca en claro). La conversion item -> JSON de la app se
reutiliza desde `dynamodb_repo.py` y `users_repo.py` (se empaquetan junto a
este archivo) para no duplicar el contrato.

Autenticacion: JWT HS256 emitido por /api/login. Se valida la firma y la
expiracion con la libreria estandar, sin dependencias extra.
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
from users_repo import (
    UserExistsError,
    UserRepo,
    hash_password,
    is_valid_rut,
    normalize_rut,
    verify_password,
)

TABLE_NAME = os.environ.get("TABLE_NAME", "u4_telemetry")
USERS_TABLE = os.environ.get("USERS_TABLE", "u4_users")
REGION = os.environ.get("AWS_REGION", "us-east-1")
DEVICE_ID = os.environ.get("DEVICE_ID", "esp32-u4-01")
JWT_SECRET = os.environ.get("JWT_SECRET_KEY", "")
JWT_TTL_S = int(os.environ.get("JWT_TTL_S", "43200"))
# Si el ultimo dato es mas viejo que esto, el dispositivo se considera caido.
FRESH_WINDOW_S = int(os.environ.get("FRESH_WINDOW_S", "120"))
API_VERSION = "4.1.0"

CORS_HEADERS = {
    "Access-Control-Allow-Origin": "*",
    "Access-Control-Allow-Headers": "Content-Type,Authorization",
    "Access-Control-Allow-Methods": "GET,POST,OPTIONS",
    "Content-Type": "application/json",
}

_repo: Optional[DynamoTelemetryRepo] = None
_users: Optional[UserRepo] = None


def repo() -> DynamoTelemetryRepo:
    global _repo
    if _repo is None:
        _repo = DynamoTelemetryRepo(TABLE_NAME, REGION)
    return _repo


def users() -> UserRepo:
    global _users
    if _users is None:
        _users = UserRepo(USERS_TABLE, REGION)
    return _users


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


def _b64url_encode(datos: bytes) -> str:
    return base64.urlsafe_b64encode(datos).rstrip(b"=").decode("ascii")


def _json_body(event: Dict[str, Any]) -> Dict[str, Any]:
    raw = event.get("body") or ""
    if event.get("isBase64Encoded"):
        raw = base64.b64decode(raw).decode("utf-8")
    if not raw.strip():
        raise ValueError("cuerpo vacio")
    datos = json.loads(raw)
    if not isinstance(datos, dict):
        raise ValueError("el cuerpo debe ser un objeto JSON")
    return datos


def issue_jwt(rut: str, nombre: str) -> str:
    if not JWT_SECRET:
        raise RuntimeError("JWT_SECRET_KEY no configurado")
    ahora = int(time.time())
    cabecera = _b64url_encode(
        json.dumps({"alg": "HS256", "typ": "JWT"}, separators=(",", ":")).encode()
    )
    claims = _b64url_encode(
        json.dumps(
            {
                "sub": rut,
                "nombre": nombre,
                "iat": ahora,
                "exp": ahora + JWT_TTL_S,
                "iss": "u4-api",
            },
            separators=(",", ":"),
            ensure_ascii=False,
        ).encode("utf-8")
    )
    entrada = f"{cabecera}.{claims}"
    firma = hmac.new(
        JWT_SECRET.encode("utf-8"), entrada.encode("ascii"), hashlib.sha256
    ).digest()
    return f"{entrada}.{_b64url_encode(firma)}"


def _public_user(item: Dict[str, Any]) -> Dict[str, str]:
    return {
        "id": str(item.get("rut", "")),
        "nombre": str(item.get("nombre", "")),
        "rut": str(item.get("rut", "")),
    }


def _error(codigo: int, mensaje: str):
    return _respuesta(codigo, {"success": False, "message": mensaje})


def register_user(event: Dict[str, Any]):
    try:
        body = _json_body(event)
    except (ValueError, json.JSONDecodeError):
        return _error(400, "El cuerpo de la solicitud no es JSON valido.")

    nombre = str(body.get("nombre", "")).strip()
    rut = normalize_rut(body.get("rut", ""))
    password = str(body.get("password", ""))

    if not nombre:
        return _error(400, "El nombre es obligatorio.")
    if not is_valid_rut(rut):
        return _error(400, "El RUT ingresado no es valido.")
    if len(password) < 6:
        return _error(400, "La contrasena debe tener al menos 6 caracteres.")
    if len(password) > 128:
        return _error(400, "La contrasena es demasiado larga.")

    item = {
        "rut": rut,
        "nombre": nombre,
        "created_at": int(time.time() * 1000),
        **hash_password(password),
    }
    try:
        users().create(item)
    except UserExistsError:
        return _error(409, "Este RUT ya esta registrado.")
    except Exception:
        return _error(503, "No se pudo guardar el usuario. Intenta nuevamente.")

    return _respuesta(
        201,
        {
            "success": True,
            "message": "Usuario registrado correctamente.",
            "user": _public_user(item),
        },
    )


def login_user(event: Dict[str, Any]):
    try:
        body = _json_body(event)
    except (ValueError, json.JSONDecodeError):
        return _error(400, "El cuerpo de la solicitud no es JSON valido.")

    rut = normalize_rut(body.get("rut", ""))
    password = str(body.get("password", ""))
    if not is_valid_rut(rut) or not password:
        return _error(401, "RUT o contrasena incorrectos.")

    try:
        item = users().get(rut)
    except Exception:
        return _error(503, "No se pudo consultar el usuario. Intenta nuevamente.")
    if item is None or not verify_password(password, item):
        return _error(401, "RUT o contrasena incorrectos.")

    try:
        token = issue_jwt(rut, str(item.get("nombre", "")))
    except RuntimeError:
        return _error(503, "La API no tiene configurado el secreto JWT.")

    return _respuesta(
        200,
        {
            "success": True,
            "message": "Inicio de sesion exitoso.",
            "user": _public_user(item),
            "token": token,
            "access_token": token,
        },
    )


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
        "service": "U4 API",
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

    if ruta == "/api/register" and metodo == "POST":
        return register_user(event)

    if ruta == "/api/login" and metodo == "POST":
        return login_user(event)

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
