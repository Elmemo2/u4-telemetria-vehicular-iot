"""Prueba local de la Lambda de la Etapa 4B, sin tocar AWS.

Inyecta un repositorio falso y comprueba:

- /api/health responde 200.
- /api/vehicle/status exige token y devuelve el contrato de la app.
- /api/vehicle/history respeta el limite y devuelve la lista.
- Un token expirado o con firma alterada se rechaza con 401.

Uso (desde la raiz del entregable):
    python codigo\\aws\\test_api_lambda.py
"""

import base64
import hashlib
import hmac
import json
import os
import sys
import time
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
LAMBDA_DIR = BASE_DIR / "lambda" / "api"

SECRET = "secreto-de-prueba-no-real"
os.environ["JWT_SECRET_KEY"] = SECRET
os.environ["DEVICE_ID"] = "esp32-u4-01"
os.environ["TABLE_NAME"] = "u4_telemetry"
os.environ["USERS_TABLE"] = "u4_users"
# Iteraciones bajas solo para que la prueba local sea rapida; produccion usa
# el valor de la variable de entorno de la Lambda.
os.environ["PASSWORD_ITERATIONS"] = "1000"

sys.path.insert(0, str(LAMBDA_DIR))

import lambda_function as api  # noqa: E402


class RepoFalso:
    def __init__(self):
        self.ultimo = {
            "deviceId": "esp32-u4-01",
            "ts": int(time.time() * 1000),
            "seq": 900,
            "rpm": 850,
            "speed": 12,
            "temperature": 88,
            "voltage": 13.9,
            "fuel": 0,
            "vehicleStatus": "CONECTADO",
            "engineStatus": "NORMAL",
            "capabilities": {"rpm": True, "fuel": False},
        }

    def latest(self, device_id):
        return self.ultimo

    def history(self, device_id, limit=50):
        return [self.ultimo for _ in range(min(limit, 3))]


class UsersFalso:
    def __init__(self):
        self.items = {}

    def get(self, rut):
        return self.items.get(rut)

    def create(self, item):
        if item["rut"] in self.items:
            raise api.UserExistsError("RUT ya registrado")
        self.items[item["rut"]] = item


def b64(datos: bytes) -> str:
    return base64.urlsafe_b64encode(datos).rstrip(b"=").decode("ascii")


def token(exp_delta=3600, secreto=SECRET):
    cabecera = b64(json.dumps({"alg": "HS256", "typ": "JWT"}).encode())
    cuerpo = b64(
        json.dumps(
            {"sub": "1", "exp": int(time.time()) + exp_delta, "fresh": False}
        ).encode()
    )
    firma = hmac.new(
        secreto.encode(), f"{cabecera}.{cuerpo}".encode(), hashlib.sha256
    ).digest()
    return f"{cabecera}.{cuerpo}.{b64(firma)}"


def evento(ruta, metodo="GET", token_valor=None, query=None, body=None):
    headers = {}
    if token_valor:
        headers["authorization"] = f"Bearer {token_valor}"
    return {
        "rawPath": ruta,
        "headers": headers,
        "queryStringParameters": query,
        "body": json.dumps(body) if isinstance(body, dict) else body,
        "isBase64Encoded": False,
        "requestContext": {"http": {"method": metodo}},
    }


def main() -> int:
    api._repo = RepoFalso()
    api._users = UsersFalso()
    fallos = []

    def comprobar(nombre, condicion, detalle=""):
        if condicion:
            print(f"  OK  {nombre}")
        else:
            print(f"  FALLA {nombre} {detalle}")
            fallos.append(nombre)

    print("Salud:")
    r = api.handler(evento("/api/health"), None)
    cuerpo = json.loads(r["body"])
    comprobar("200", r["statusCode"] == 200, r["statusCode"])
    comprobar("status ok", cuerpo["status"] == "ok", cuerpo)
    comprobar("cloud ok", cuerpo["cloud"] == "ok", cuerpo)
    comprobar("mqtt ok (dato fresco)", cuerpo["mqtt"] == "ok", cuerpo)

    print("Sin token:")
    r = api.handler(evento("/api/vehicle/status"), None)
    comprobar("401", r["statusCode"] == 401, r["statusCode"])

    print("Token valido:")
    r = api.handler(evento("/api/vehicle/status", token_valor=token()), None)
    datos = json.loads(r["body"])
    comprobar("200", r["statusCode"] == 200, r["statusCode"])
    comprobar("rpm", datos["rpm"] == 850, datos)
    comprobar("voltage", datos["voltage"] == 13.9, datos)
    comprobar("timestamp", datos["timestamp"] == api._repo.ultimo["ts"], datos)
    comprobar("capabilities", datos["capabilities"]["fuel"] is False, datos)
    comprobar("source", datos["source"] == "dynamodb", datos)
    comprobar("dato fresco online", datos["offline"] is False, datos)

    print("Dato antiguo:")
    api._repo.ultimo["ts"] = int(time.time() * 1000) - 120_000
    r = api.handler(evento("/api/vehicle/status", token_valor=token()), None)
    datos = json.loads(r["body"])
    comprobar("200 dato antiguo", r["statusCode"] == 200, r["statusCode"])
    comprobar("marca offline", datos["offline"] is True, datos)
    api._repo.ultimo["ts"] = int(time.time() * 1000)

    print("Token expirado:")
    r = api.handler(
        evento("/api/vehicle/status", token_valor=token(exp_delta=-60)), None
    )
    comprobar("401 expirado", r["statusCode"] == 401, r["statusCode"])

    print("Token con firma alterada:")
    r = api.handler(
        evento("/api/vehicle/status", token_valor=token(secreto="otro")), None
    )
    comprobar("401 firma", r["statusCode"] == 401, r["statusCode"])

    print("Historial:")
    r = api.handler(
        evento("/api/vehicle/history", token_valor=token(), query={"limit": "2"}),
        None,
    )
    lista = json.loads(r["body"])
    comprobar("200", r["statusCode"] == 200, r["statusCode"])
    comprobar("2 items", len(lista) == 2, len(lista))
    comprobar("created_at", "created_at" in lista[0], lista[0])
    comprobar("X-Data-Source", r["headers"]["X-Data-Source"] == "dynamodb", r["headers"])

    print("Registro:")
    r = api.handler(
        evento("/api/register", metodo="POST", body={"rut": "11.111.111-1", "password": "clave-segura-123"}),
        None,
    )
    comprobar("400 sin nombre", r["statusCode"] == 400, r["statusCode"])

    r = api.handler(
        evento("/api/register", metodo="POST", body={"nombre": "Prueba", "rut": "11.111.111-2", "password": "clave-segura-123"}),
        None,
    )
    comprobar("400 RUT invalido", r["statusCode"] == 400, r["statusCode"])

    r = api.handler(
        evento("/api/register", metodo="POST", body={"nombre": "Prueba", "rut": "11.111.111-1", "password": "123"}),
        None,
    )
    comprobar("400 password corta", r["statusCode"] == 400, r["statusCode"])

    registro = {"nombre": "Usuario Prueba", "rut": "11.111.111-1", "password": "clave-segura-123"}
    r = api.handler(evento("/api/register", metodo="POST", body=registro), None)
    cuerpo = json.loads(r["body"])
    comprobar("201", r["statusCode"] == 201, r["statusCode"])
    comprobar("success", cuerpo["success"] is True, cuerpo)
    comprobar("rut normalizado", cuerpo["user"]["rut"] == "111111111", cuerpo)
    item = api._users.items["111111111"]
    comprobar("password no en claro", item["password_hash"] != registro["password"], item.keys())
    comprobar("sin campo password", "password" not in item, item.keys())
    comprobar("salt", len(item["salt"]) >= 32, item.get("salt"))
    comprobar("hash no en respuesta", "password_hash" not in cuerpo, cuerpo)

    r = api.handler(evento("/api/register", metodo="POST", body=registro), None)
    comprobar("409 duplicado", r["statusCode"] == 409, r["statusCode"])

    print("Login:")
    r = api.handler(
        evento("/api/login", metodo="POST", body={"rut": "11.111.111-1", "password": "incorrecta"}),
        None,
    )
    comprobar("401 password mala", r["statusCode"] == 401, r["statusCode"])

    r = api.handler(
        evento("/api/login", metodo="POST", body={"rut": "22.222.222-2", "password": "clave-segura-123"}),
        None,
    )
    comprobar("401 usuario inexistente", r["statusCode"] == 401, r["statusCode"])

    r = api.handler(
        evento("/api/login", metodo="POST", body={"rut": "11.111.111-1", "password": "clave-segura-123"}),
        None,
    )
    login = json.loads(r["body"])
    comprobar("200 login", r["statusCode"] == 200, r["statusCode"])
    comprobar("success login", login["success"] is True, login)
    comprobar("token", bool(login.get("token")), login.keys())
    comprobar("access_token", login.get("token") == login.get("access_token"), login.keys())
    comprobar("user login", login["user"]["nombre"] == "Usuario Prueba", login)
    comprobar("sin password login", "password_hash" not in login, login)

    r = api.handler(
        evento("/api/vehicle/status", token_valor=login["token"]), None
    )
    comprobar("200 status con token login", r["statusCode"] == 200, r["statusCode"])

    print("Ruta desconocida:")
    r = api.handler(evento("/api/nada"), None)
    comprobar("404", r["statusCode"] == 404, r["statusCode"])

    print()
    if fallos:
        print(f"FALLARON {len(fallos)} comprobaciones: {fallos}")
        return 1
    print("Todas las comprobaciones pasaron.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
