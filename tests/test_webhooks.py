"""Pruebas de verificacion HMAC-SHA256 V2 anti-replay y V1 legacy para webhooks."""

from __future__ import annotations

import hashlib
import hmac
import json

import pytest

from emite_ec import EmiteWebhookError
from emite_ec.webhooks import (
    compute_webhook_signature_v1,
    compute_webhook_signature_v2,
    parse_webhook_event,
    verify_webhook_signature,
)

SECRETO = "whsec_nuro_prod_2026_test_secret"
PAYLOAD_OBJ = {
    "id": 4501,
    "clave_acceso": "1012202601179321286000110010010000001011234567811",
    "estado": "AUTORIZADA",
}
PAYLOAD_STR = json.dumps(PAYLOAD_OBJ, separators=(",", ":"), ensure_ascii=False)
TS_ACTUAL = 1765370000


def test_webhook_v2_valido_y_parse_event_case_insensitive() -> None:
    """Verifica compatibilidad exacta con dispatcher.py (`{ts}.{raw}` -> `t=<ts>,v1=<hex>`)."""
    esperado_hex = hmac.new(
        SECRETO.encode("utf-8"),
        f"{TS_ACTUAL}.{PAYLOAD_STR}".encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()
    firma_v2 = compute_webhook_signature_v2(PAYLOAD_STR, SECRETO, TS_ACTUAL)
    assert firma_v2 == f"t={TS_ACTUAL},v1={esperado_hex}"

    headers = {
        "x-facturador-signature-v2": firma_v2,
        "X-Facturador-Timestamp": str(TS_ACTUAL),
        "X-Facturador-Delivery-ID": "deliv-9988",
        "X-Facturador-Event": "comprobante.autorizado",
    }

    evento = parse_webhook_event(
        PAYLOAD_STR.encode("utf-8"),
        headers=headers,
        secret=SECRETO,
        now_seconds=TS_ACTUAL + 25,
    )
    assert evento.version == "v2"
    assert evento.timestamp == TS_ACTUAL
    assert evento.delivery_id == "deliv-9988"
    assert evento.event == "comprobante.autorizado"
    assert evento.payload["id"] == 4501


def test_webhook_rechaza_replay_expirado_y_futuro() -> None:
    """Rechaza replay antiguo o timestamp futuro fuera de tolerance_seconds."""
    firma_v2 = compute_webhook_signature_v2(PAYLOAD_STR, SECRETO, TS_ACTUAL)
    headers = {"X-Facturador-Signature-V2": firma_v2}

    with pytest.raises(EmiteWebhookError) as exc_old:
        verify_webhook_signature(
            payload=PAYLOAD_STR,
            headers=headers,
            secret=SECRETO,
            tolerance_seconds=300,
            now_seconds=TS_ACTUAL + 301,
        )
    assert exc_old.value.reason == "TIMESTAMP_EXPIRED"

    with pytest.raises(EmiteWebhookError) as exc_future:
        verify_webhook_signature(
            payload=PAYLOAD_STR,
            headers=headers,
            secret=SECRETO,
            tolerance_seconds=300,
            now_seconds=TS_ACTUAL - 301,
        )
    assert exc_future.value.reason == "TIMESTAMP_EXPIRED"


def test_webhook_rechaza_payload_alterado_secreto_erroneo_y_timestamp_mismatch() -> None:
    """Detecta manipulacion de cuerpo, secreto equivocado y discordancia en Timestamp."""
    firma_v2 = compute_webhook_signature_v2(PAYLOAD_STR, SECRETO, TS_ACTUAL)

    with pytest.raises(EmiteWebhookError) as exc_tampered:
        verify_webhook_signature(
            payload=PAYLOAD_STR.replace("AUTORIZADA", "RECHAZADA"),
            headers={"X-Facturador-Signature-V2": firma_v2},
            secret=SECRETO,
            now_seconds=TS_ACTUAL,
        )
    assert exc_tampered.value.reason == "SIGNATURE_MISMATCH"

    with pytest.raises(EmiteWebhookError) as exc_secret:
        verify_webhook_signature(
            payload=PAYLOAD_STR,
            headers={"X-Facturador-Signature-V2": firma_v2},
            secret="otro_secreto",
            now_seconds=TS_ACTUAL,
        )
    assert exc_secret.value.reason == "SIGNATURE_MISMATCH"

    with pytest.raises(EmiteWebhookError) as exc_ts_mismatch:
        verify_webhook_signature(
            payload=PAYLOAD_STR,
            headers={
                "X-Facturador-Signature-V2": firma_v2,
                "X-Facturador-Timestamp": str(TS_ACTUAL + 1),
            },
            secret=SECRETO,
            now_seconds=TS_ACTUAL,
        )
    assert exc_ts_mismatch.value.reason == "TIMESTAMP_MISMATCH"


def test_webhook_v1_solo_opt_in_y_errores_formato() -> None:
    """La firma V1 legacy solo se acepta cuando allow_legacy_v1=True."""
    firma_v1 = compute_webhook_signature_v1(PAYLOAD_STR, SECRETO)

    with pytest.raises(EmiteWebhookError) as exc_missing:
        verify_webhook_signature(
            payload=PAYLOAD_STR,
            headers={"X-Facturador-Signature": firma_v1},
            secret=SECRETO,
        )
    assert exc_missing.value.reason == "MISSING_SIGNATURE"

    meta_v1 = verify_webhook_signature(
        payload=PAYLOAD_STR,
        headers={"X-Facturador-Signature": firma_v1},
        secret=SECRETO,
        allow_legacy_v1=True,
    )
    assert meta_v1.version == "v1"
    assert meta_v1.timestamp is None

    with pytest.raises(EmiteWebhookError) as exc_fmt:
        verify_webhook_signature(
            payload=PAYLOAD_STR,
            headers={"X-Facturador-Signature-V2": "malformado"},
            secret=SECRETO,
        )
    assert exc_fmt.value.reason == "INVALID_FORMAT"
