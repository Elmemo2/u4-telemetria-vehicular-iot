"""Modelo y validación de la telemetría de EVA3."""
import hashlib
import hmac as hmac_lib
import time
from dataclasses import dataclass, field
from typing import Any, Dict, Optional, Set

MAX_TS_SKEW_MS = 5 * 60 * 1000

REQUIRED_FIELDS = (
    "deviceId",
    "ts",
    "seq",
    "rpm",
    "speed",
    "temperature",
    "voltage",
    "fuel",
)


class ValidationError(ValueError):
    """El mensaje no cumple el contrato o la firma no es válida."""


@dataclass
class Telemetry:
    device_id: str
    ts: int
    seq: int
    rpm: int
    speed: int
    temperature: int
    voltage: float
    fuel: int
    vehicle_status: str
    engine_status: str
    hmac: str
    hmac_valid: bool = True
    origin: str = "esp32"
    # PIDs que el vehiculo entrega realmente. Un false significa que el valor
    # numerico del campo es un relleno (0) y la app debe mostrar N/D.
    capabilities: Dict[str, bool] = field(default_factory=dict)

    @property
    def canonical(self) -> str:
        return (
            f"{self.device_id}|{self.ts}|{self.seq}|{self.rpm}|{self.speed}|"
            f"{self.temperature}|{self.voltage:.1f}|{self.fuel}"
        )

    def to_dynamo_item(self) -> Dict[str, Any]:
        return {
            "deviceId": self.device_id,
            "ts": self.ts,
            "seq": self.seq,
            "rpm": self.rpm,
            "speed": self.speed,
            "temperature": self.temperature,
            "voltage": round(self.voltage, 1),
            "fuel": self.fuel,
            "vehicleStatus": self.vehicle_status,
            "engineStatus": self.engine_status,
            "capabilities": self.capabilities,
            "hmacValid": self.hmac_valid,
            "origin": self.origin,
        }

    def to_public_dict(self) -> Dict[str, Any]:
        """Formato compatible con la app Android de EVA2."""
        return {
            "vehicleStatus": self.vehicle_status,
            "rpm": self.rpm,
            "speed": self.speed,
            "temperature": self.temperature,
            "voltage": round(self.voltage, 1),
            "fuel": self.fuel,
            "engineStatus": self.engine_status,
            "capabilities": self.capabilities,
            "timestamp": self.ts,
            "source": "dynamodb",
            "offline": False,
        }


def _as_int(payload: Dict[str, Any], name: str, minimum: int, maximum: int) -> int:
    value = payload.get(name)
    if value is None or isinstance(value, bool):
        raise ValidationError(f"Campo obligatorio o tipo inválido: {name}")
    try:
        number = int(value)
    except (TypeError, ValueError) as error:
        raise ValidationError(f"Campo no numérico: {name}") from error
    if isinstance(value, float) and not value.is_integer():
        raise ValidationError(f"Se esperaba un entero en {name}")
    if number < minimum or number > maximum:
        raise ValidationError(f"{name} fuera de rango: {number}")
    return number


def _as_float(payload: Dict[str, Any], name: str, minimum: float, maximum: float) -> float:
    value = payload.get(name)
    if value is None or isinstance(value, bool):
        raise ValidationError(f"Campo obligatorio o tipo inválido: {name}")
    try:
        number = float(value)
    except (TypeError, ValueError) as error:
        raise ValidationError(f"Campo no numérico: {name}") from error
    if number < minimum or number > maximum:
        raise ValidationError(f"{name} fuera de rango: {number}")
    return number


def parse_telemetry(
    payload: Dict[str, Any],
    hmac_key: str,
    allowed_device_ids: Optional[Set[str]] = None,
    now_ms: Optional[int] = None,
) -> Telemetry:
    """Valida el contrato, el timestamp y la firma HMAC-SHA256 del ESP32."""
    if not isinstance(payload, dict):
        raise ValidationError("El payload debe ser un objeto JSON")

    for field in REQUIRED_FIELDS:
        if field not in payload:
            raise ValidationError(f"Falta el campo obligatorio: {field}")

    device_id = str(payload.get("deviceId", "")).strip()
    if not device_id:
        raise ValidationError("deviceId vacío")
    if allowed_device_ids is not None and device_id not in allowed_device_ids:
        raise ValidationError(f"Dispositivo no autorizado: {device_id}")

    ts = _as_int(payload, "ts", 1_600_000_000_000, 9_999_999_999_999)
    current_ms = int(time.time() * 1000) if now_ms is None else int(now_ms)
    if abs(current_ms - ts) > MAX_TS_SKEW_MS:
        raise ValidationError("Timestamp fuera de la ventana permitida (posible replay)")

    seq = _as_int(payload, "seq", 1, 4_294_967_295)
    rpm = _as_int(payload, "rpm", 0, 10_000)
    speed = _as_int(payload, "speed", 0, 300)
    temperature = _as_int(payload, "temperature", -40, 150)
    voltage = _as_float(payload, "voltage", 0.0, 30.0)
    fuel = _as_int(payload, "fuel", 0, 100)

    vehicle_status = str(payload.get("vehicleStatus", "CONNECTED"))
    engine_status = str(payload.get("engineStatus", "NORMAL"))
    received_hmac = str(payload.get("hmac", "")).strip()

    # Opcional para no romper mensajes viejos, pero el ESP32 de la Etapa 2
    # siempre lo envia. Solo se aceptan booleanos.
    raw_capabilities = payload.get("capabilities", {})
    if raw_capabilities is None:
        raw_capabilities = {}
    if not isinstance(raw_capabilities, dict):
        raise ValidationError("capabilities debe ser un objeto JSON")
    capabilities: Dict[str, bool] = {}
    for name, value in raw_capabilities.items():
        if not isinstance(value, bool):
            raise ValidationError(f"capabilities.{name} debe ser booleano")
        capabilities[str(name)] = value

    telemetry = Telemetry(
        device_id=device_id,
        ts=ts,
        seq=seq,
        rpm=rpm,
        speed=speed,
        temperature=temperature,
        voltage=voltage,
        fuel=fuel,
        vehicle_status=vehicle_status,
        engine_status=engine_status,
        hmac=received_hmac,
        hmac_valid=False,
        capabilities=capabilities,
    )

    if not hmac_key:
        raise ValidationError("EVA3_HMAC_KEY no está configurada")

    expected = hmac_lib.new(
        hmac_key.encode("utf-8"),
        telemetry.canonical.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()
    if not received_hmac or not hmac_lib.compare_digest(expected, received_hmac):
        raise ValidationError("HMAC inválido")

    telemetry.hmac_valid = True
    return telemetry
