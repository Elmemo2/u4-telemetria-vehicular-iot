#!/usr/bin/env python3
"""Valida un JSON de telemetria EVA3 contra el contrato real de la app.

Lee la clave HMAC de secrets.h (o de la variable EVA3_HMAC_KEY) y usa
raspberry-api/models.py, el mismo validador que usa el gateway.

Uso:
    python validate_telemetry.py --selftest
    python validate_telemetry.py --file salida_serial.txt
    python validate_telemetry.py --json '{"deviceId": ...}'
    type salida_serial.txt | python validate_telemetry.py

La entrada puede ser el JSON solo o el log completo del monitor serie: se busca
la primera linea que empiece con "JSON " o el primer objeto {...}.
"""
from __future__ import annotations

import argparse
import hashlib
import hmac as hmac_lib
import json
import os
import re
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve()
CODIGO_DIR = HERE.parents[1]
API_DIR = HERE.parent
SECRETS_FILE = CODIGO_DIR / "esp32" / "src" / "secrets.h"

sys.path.insert(0, str(API_DIR))
from models import ValidationError, parse_telemetry  # noqa: E402

DEVICE_ID = "esp32-eva3-01"


def load_hmac_key() -> str:
    key = os.environ.get("EVA3_HMAC_KEY", "").strip()
    if key:
        return key

    if not SECRETS_FILE.exists():
        raise SystemExit(f"No existe {SECRETS_FILE}")

    text = SECRETS_FILE.read_text(encoding="utf-8", errors="replace")
    match = re.search(r'#define\s+EVA3_HMAC_KEY\s+"([^"]*)"', text)
    if not match:
        raise SystemExit("No se encontro EVA3_HMAC_KEY en secrets.h")
    key = match.group(1).strip()
    if not key or key.startswith("CAMBIAR"):
        raise SystemExit("EVA3_HMAC_KEY sigue con el valor de ejemplo")
    return key


def extract_payload(text: str) -> dict:
    text = text.strip()
    if not text:
        raise SystemExit("Entrada vacia")

    for line in text.splitlines():
        line = line.strip()
        if line.startswith("JSON "):
            return json.loads(line[5:].strip())

    try:
        value = json.loads(text)
        if isinstance(value, dict):
            return value
    except json.JSONDecodeError:
        pass

    start = text.find("{")
    end = text.rfind("}")
    if start >= 0 and end > start:
        value = json.loads(text[start : end + 1])
        if isinstance(value, dict):
            return value

    raise SystemExit("No se encontro un objeto JSON en la entrada")


def describe(telemetry) -> None:
    print("Contrato OK")
    print(f"  deviceId    : {telemetry.device_id}")
    print(f"  ts          : {telemetry.ts}")
    print(f"  seq         : {telemetry.seq}")
    print(f"  rpm         : {telemetry.rpm}")
    print(f"  speed       : {telemetry.speed}")
    print(f"  temperature : {telemetry.temperature}")
    print(f"  voltage     : {telemetry.voltage:.1f}")
    print(f"  fuel        : {telemetry.fuel}")
    print(f"  vehicle     : {telemetry.vehicle_status}")
    print(f"  engine      : {telemetry.engine_status}")
    caps = telemetry.capabilities or {}
    print(f"  capabilities: {json.dumps(caps, sort_keys=True)}")
    if caps.get("fuel") is False:
        print("  aviso       : el vehiculo no soporta combustible; la app debe mostrar N/D")


def expect_failure(payload: dict, key: str, expected: str) -> None:
    try:
        parse_telemetry(payload, key, allowed_device_ids={DEVICE_ID})
    except ValidationError as error:
        if expected not in str(error):
            raise SystemExit(f"Fallo inesperado: {error}")
        print(f"  negativo OK : {expected}")
        return
    raise SystemExit(f"Se esperaba un fallo por: {expected}")


def selftest(key: str) -> int:
    ts = int(time.time() * 1000)
    payload = {
        "deviceId": DEVICE_ID,
        "ts": ts,
        "seq": 1,
        "rpm": 1850,
        "speed": 62,
        "temperature": 87,
        "voltage": 13.8,
        "fuel": 0,
        "vehicleStatus": "CONECTADO",
        "engineStatus": "NORMAL",
        "capabilities": {
            "rpm": True,
            "speed": True,
            "temperature": True,
            "voltage": True,
            "fuel": False,
        },
    }
    canonical = (
        f"{payload['deviceId']}|{payload['ts']}|{payload['seq']}|"
        f"{payload['rpm']}|{payload['speed']}|{payload['temperature']}|"
        f"{payload['voltage']:.1f}|{payload['fuel']}"
    )
    payload["hmac"] = hmac_lib.new(
        key.encode("utf-8"), canonical.encode("utf-8"), hashlib.sha256
    ).hexdigest()

    print("== Vector sintetico (debe coincidir con 't' del firmware) ==")
    print(f"canonical: {canonical}")
    print(json.dumps(payload, ensure_ascii=True))
    print()

    telemetry = parse_telemetry(payload, key, allowed_device_ids={DEVICE_ID})
    describe(telemetry)

    if telemetry.to_public_dict().get("capabilities", {}).get("fuel") is not False:
        raise SystemExit("to_public_dict no conserva capabilities")
    if telemetry.to_dynamo_item().get("capabilities", {}).get("fuel") is not False:
        raise SystemExit("to_dynamo_item no conserva capabilities")

    legacy = {key_: value for key_, value in payload.items() if key_ != "capabilities"}
    legacy_telemetry = parse_telemetry(legacy, key, allowed_device_ids={DEVICE_ID})
    if legacy_telemetry.capabilities:
        raise SystemExit("un mensaje sin capabilities no debe inventar el campo")
    print("  compat OK  : mensaje sin capabilities sigue siendo valido")

    print()
    print("== Pruebas negativas ==")
    bad = dict(payload)
    bad["rpm"] = 20000
    expect_failure(bad, key, "rpm fuera de rango")

    bad = dict(payload)
    bad["hmac"] = "0" * 64
    expect_failure(bad, key, "HMAC inv")

    bad = dict(payload)
    bad["deviceId"] = "otro-dispositivo"
    expect_failure(bad, key, "Dispositivo no autorizado")

    print()
    print("SELFTEST OK")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Valida telemetria EVA3")
    parser.add_argument("--file", help="archivo con el JSON o el log del monitor")
    parser.add_argument("--json", help="JSON directo")
    parser.add_argument(
        "--ignore-skew",
        action="store_true",
        help="no exigir ts dentro de +/-5 min (solo para probar JSON viejos)",
    )
    parser.add_argument("--selftest", action="store_true")
    args = parser.parse_args()

    key = load_hmac_key()

    if args.selftest:
        return selftest(key)

    if args.json:
        text = args.json
    elif args.file:
        text = Path(args.file).read_text(encoding="utf-8", errors="replace")
    else:
        text = sys.stdin.read()

    payload = extract_payload(text)
    now_ms = int(payload.get("ts", 0)) if args.ignore_skew else None

    try:
        telemetry = parse_telemetry(
            payload,
            key,
            allowed_device_ids={DEVICE_ID},
            now_ms=now_ms,
        )
    except ValidationError as error:
        print(f"RECHAZADO: {error}")
        return 1

    describe(telemetry)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
