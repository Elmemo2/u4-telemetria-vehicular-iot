"""Usuarios de U4: normalizacion de RUT, hash de contrasena y acceso a DynamoDB.

La tabla `u4_users` usa `rut` normalizado como partition key. La contrasena
nunca se guarda en claro: se guarda PBKDF2-HMAC-SHA256 con sal aleatoria e
iteraciones configurables.

Este modulo se empaqueta junto a `lambda_function.py`; no depende de Flask ni
del codigo de la Unidad 3.
"""

import hashlib
import hmac
import os
import re
import secrets
from typing import Any, Dict, Optional

import boto3
from botocore.exceptions import ClientError

ITERATIONS = int(os.environ.get("PASSWORD_ITERATIONS", "600000"))
SALT_BYTES = 16


class UserExistsError(Exception):
    """El RUT ya esta registrado."""


def normalize_rut(rut: Any) -> str:
    """Deja solo digitos y K, en mayuscula."""
    limpio = re.sub(r"[^0-9kK]", "", str(rut or ""))
    return limpio.upper()


def rut_dv(cuerpo: str) -> str:
    suma = 0
    factor = 2
    for digito in reversed(cuerpo):
        suma += int(digito) * factor
        factor = 2 if factor == 7 else factor + 1
    resto = 11 - (suma % 11)
    if resto == 11:
        return "0"
    if resto == 10:
        return "K"
    return str(resto)


def is_valid_rut(rut: Any) -> bool:
    normalizado = normalize_rut(rut)
    if not re.fullmatch(r"\d{7,8}[0-9K]", normalizado):
        return False
    return normalizado[-1] == rut_dv(normalizado[:-1])


def hash_password(password: str, iterations: Optional[int] = None) -> Dict[str, Any]:
    iteraciones = int(iterations or ITERATIONS)
    salt = secrets.token_bytes(SALT_BYTES)
    digest = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), salt, iteraciones
    )
    return {
        "password_hash": digest.hex(),
        "salt": salt.hex(),
        "iterations": iteraciones,
    }


def verify_password(password: str, item: Dict[str, Any]) -> bool:
    try:
        salt = bytes.fromhex(str(item["salt"]))
        esperado = bytes.fromhex(str(item["password_hash"]))
        iteraciones = int(item.get("iterations", ITERATIONS))
    except (KeyError, TypeError, ValueError):
        return False
    actual = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), salt, iteraciones
    )
    return hmac.compare_digest(actual, esperado)


class UserRepo:
    """Acceso minimo a `u4_users`; facil de reemplazar en pruebas."""

    def __init__(self, table_name: str, region: str, resource: Optional[Any] = None):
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

    def get(self, rut: str) -> Optional[Dict[str, Any]]:
        respuesta = self.table.get_item(Key={"rut": rut}, ConsistentRead=True)
        return respuesta.get("Item")

    def create(self, item: Dict[str, Any]) -> None:
        try:
            self.table.put_item(
                Item=item,
                ConditionExpression="attribute_not_exists(rut)",
            )
        except ClientError as error:
            if error.response["Error"]["Code"] == "ConditionalCheckFailedException":
                raise UserExistsError("RUT ya registrado") from error
            raise

    def delete(self, rut: str) -> None:
        self.table.delete_item(Key={"rut": rut})
