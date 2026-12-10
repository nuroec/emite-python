"""Verificacion HMAC-SHA256 y anti-replay para webhooks salientes de EMITE."""

from __future__ import annotations

import hashlib
import hmac
import json
import re
import time
from dataclasses import dataclass
from typing import Any, Literal, Mapping, Optional, Sequence, Union

from .exceptions import EmiteWebhookError

DEFAULT_TOLERANCE_SECONDS = 300
_HEX_SHA256_RE = re.compile(r"^[0-9a-f]{64}$", re.IGNORECASE)


@dataclass(frozen=True)
class VerifiedWebhookMeta:
    """Metadatos validados de la firma HMAC de un webhook de EMITE."""

    version: Literal["v2", "v1"]
    timestamp: Optional[int]
    delivery_id: Optional[str]
    event: Optional[str]


@dataclass(frozen=True)
class WebhookEvent:
    """Evento de webhook verificado junto con su cuerpo JSON decodificado."""

    event: str
    delivery_id: Optional[str]
    timestamp: Optional[int]
    version: Literal["v2", "v1"]
    payload: dict[str, Any]


def _leer_header_ci(headers: Mapping[str, Any], nombre: str) -> Optional[str]:
    target = nombre.lower()
    for k, v in headers.items():
        if str(k).lower() == target:
            if isinstance(v, (list, tuple)):
                return str(v[0]) if v else None
            return None if v is None else str(v)
    return None


def _payload_a_bytes(payload: Union[str, bytes, bytearray]) -> bytes:
    if isinstance(payload, bytes):
        return payload
    if isinstance(payload, bytearray):
        return bytes(payload)
    if isinstance(payload, str):
        return payload.encode("utf-8")
    raise EmiteWebhookError(
        "INVALID_PAYLOAD",
        "El payload del webhook debe entregarse como raw str UTF-8 o bytes.",
    )


def _parsear_signature_v2(header_val: str) -> tuple[int, list[str]]:
    timestamp_str: Optional[str] = None
    firmas_hex: list[str] = []

    for parte in header_val.split(","):
        trozo = parte.strip()
        if "=" not in trozo:
            continue
        clave, valor = trozo.split("=", 1)
        clave = clave.strip()
        valor = valor.strip()
        if clave == "t":
            timestamp_str = valor
        elif clave == "v1" and _HEX_SHA256_RE.match(valor):
            firmas_hex.append(valor.lower())

    if not timestamp_str or not timestamp_str.isdigit() or not firmas_hex:
        raise EmiteWebhookError(
            "INVALID_FORMAT",
            "La cabecera X-Facturador-Signature-V2 debe tener el formato `t=<unix_ts>,v1=<hex_sha256>`.",
        )

    ts = int(timestamp_str)
    if ts <= 0:
        raise EmiteWebhookError("INVALID_FORMAT", "Timestamp invalido en X-Facturador-Signature-V2.")
    return ts, firmas_hex


def _validar_coherencia_y_vigencia_ts(
    timestamp: int,
    headers: Mapping[str, Any],
    tolerance_seconds: int,
    now_seconds: Optional[int],
) -> None:
    ts_header_raw = _leer_header_ci(headers, "x-facturador-timestamp")
    if ts_header_raw is not None:
        ts_clean = ts_header_raw.strip()
        if not ts_clean.isdigit() or int(ts_clean) != timestamp:
            raise EmiteWebhookError(
                "TIMESTAMP_MISMATCH",
                "X-Facturador-Timestamp no coincide con el parametro t= de X-Facturador-Signature-V2.",
            )

    ahora = int(time.time()) if now_seconds is None else now_seconds
    if abs(ahora - timestamp) > tolerance_seconds:
        raise EmiteWebhookError(
            "TIMESTAMP_EXPIRED",
            f"El webhook excede la ventana anti-replay de {tolerance_seconds} segundos.",
        )


def _construir_meta(
    version: Literal["v2", "v1"],
    timestamp: Optional[int],
    headers: Mapping[str, Any],
) -> VerifiedWebhookMeta:
    delivery_id = (_leer_header_ci(headers, "x-facturador-delivery-id") or "").strip() or None
    event = (_leer_header_ci(headers, "x-facturador-event") or "").strip() or None
    return VerifiedWebhookMeta(
        version=version,
        timestamp=timestamp,
        delivery_id=delivery_id,
        event=event,
    )


def compute_webhook_signature_v1(payload: Union[str, bytes, bytearray], secret: str) -> str:
    """Calcula la firma HMAC-SHA256 V1 (`sha256=<hex>`) compatible con EMITE."""
    raw = _payload_a_bytes(payload)
    digest = hmac.new(secret.encode("utf-8"), raw, hashlib.sha256).hexdigest()
    return f"sha256={digest}"


def compute_webhook_signature_v2(
    payload: Union[str, bytes, bytearray],
    secret: str,
    timestamp_seconds: int,
) -> str:
    """Calcula la firma HMAC-SHA256 V2 anti-replay (`t=<ts>,v1=<hex>`) compatible con EMITE."""
    raw = _payload_a_bytes(payload)
    mensaje = f"{timestamp_seconds}.".encode("utf-8") + raw
    digest = hmac.new(secret.encode("utf-8"), mensaje, hashlib.sha256).hexdigest()
    return f"t={timestamp_seconds},v1={digest}"


def _extraer_firma_legacy_v1(header_val: str) -> str:
    limpio = header_val.strip()
    hex_val = limpio[7:].strip() if limpio.lower().startswith("sha256=") else limpio
    if not _HEX_SHA256_RE.match(hex_val):
        raise EmiteWebhookError(
            "INVALID_FORMAT",
            "La cabecera X-Facturador-Signature (V1) debe tener el formato `sha256=<hex_sha256>`.",
        )
    return hex_val.lower()


def verify_webhook_signature(
    *,
    payload: Union[str, bytes, bytearray],
    headers: Mapping[str, Any],
    secret: str,
    tolerance_seconds: int = DEFAULT_TOLERANCE_SECONDS,
    allow_legacy_v1: bool = False,
    now_seconds: Optional[int] = None,
) -> VerifiedWebhookMeta:
    """Verifica firma HMAC-SHA256 V2 anti-replay (y V1 opt-in) usando comparacion en tiempo constante."""
    if not secret:
        raise EmiteWebhookError(
            "MISSING_SIGNATURE",
            "El secreto del webhook es obligatorio para verificar firmas.",
        )

    raw = _payload_a_bytes(payload)
    sig_v2 = _leer_header_ci(headers, "x-facturador-signature-v2")

    if sig_v2 and sig_v2.strip():
        ts, firmas_hex = _parsear_signature_v2(sig_v2)
        _validar_coherencia_y_vigencia_ts(ts, headers, tolerance_seconds, now_seconds)
        esperado_hex = hmac.new(
            secret.encode("utf-8"),
            f"{ts}.".encode("utf-8") + raw,
            hashlib.sha256,
        ).hexdigest()
        coincide = any(hmac.compare_digest(firma, esperado_hex) for firma in firmas_hex)
        if not coincide:
            raise EmiteWebhookError(
                "SIGNATURE_MISMATCH",
                "La firma HMAC-SHA256 V2 del webhook no coincide con el payload recibido.",
            )
        return _construir_meta("v2", ts, headers)

    if allow_legacy_v1:
        sig_v1 = _leer_header_ci(headers, "x-facturador-signature")
        if not sig_v1 or not sig_v1.strip():
            raise EmiteWebhookError(
                "MISSING_SIGNATURE",
                "No se encontro X-Facturador-Signature-V2 ni X-Facturador-Signature.",
            )
        hex_v1 = _extraer_firma_legacy_v1(sig_v1)
        esperado_v1 = hmac.new(secret.encode("utf-8"), raw, hashlib.sha256).hexdigest()
        if not hmac.compare_digest(hex_v1, esperado_v1):
            raise EmiteWebhookError(
                "SIGNATURE_MISMATCH",
                "La firma HMAC-SHA256 V1 del webhook no coincide con el payload recibido.",
            )
        return _construir_meta("v1", None, headers)

    raise EmiteWebhookError(
        "MISSING_SIGNATURE",
        "Falta la cabecera obligatoria X-Facturador-Signature-V2 para validar el webhook.",
    )


def parse_webhook_event(
    payload: Union[str, bytes, bytearray],
    *,
    headers: Mapping[str, Any],
    secret: str,
    tolerance_seconds: int = DEFAULT_TOLERANCE_SECONDS,
    allow_legacy_v1: bool = False,
    now_seconds: Optional[int] = None,
) -> WebhookEvent:
    """Verifica la firma HMAC + anti-replay y devuelve el evento tipado decodificado."""
    meta = verify_webhook_signature(
        payload=payload,
        headers=headers,
        secret=secret,
        tolerance_seconds=tolerance_seconds,
        allow_legacy_v1=allow_legacy_v1,
        now_seconds=now_seconds,
    )
    texto = payload if isinstance(payload, str) else bytes(payload).decode("utf-8")
    try:
        parsed = json.loads(texto)
    except json.JSONDecodeError as exc:
        raise EmiteWebhookError(
            "INVALID_PAYLOAD",
            "El cuerpo del webhook no contiene un JSON valido.",
        ) from exc

    if not isinstance(parsed, dict):
        raise EmiteWebhookError("INVALID_PAYLOAD", "El cuerpo JSON del webhook debe ser un objeto.")

    event_name = meta.event or str(parsed.get("estado") or "comprobante.evento")
    return WebhookEvent(
        event=event_name,
        delivery_id=meta.delivery_id,
        timestamp=meta.timestamp,
        version=meta.version,
        payload=parsed,
    )


__all__: Sequence[str] = (
    "DEFAULT_TOLERANCE_SECONDS",
    "VerifiedWebhookMeta",
    "WebhookEvent",
    "compute_webhook_signature_v1",
    "compute_webhook_signature_v2",
    "parse_webhook_event",
    "verify_webhook_signature",
)
