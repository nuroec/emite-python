"""Pruebas de errores tipados, reintentos, anti-duplicados y polling SRI."""

from __future__ import annotations

from typing import Any

import httpx
import pytest

from emite_ec import (
    AsyncEmiteClient,
    EmiteAuthError,
    EmiteClient,
    EmiteError,
    EmiteIdempotencyError,
    EmiteNetworkError,
    EmiteNotFoundError,
    EmiteRateLimitError,
    EmiteServerError,
    EmiteTimeoutError,
    EmiteValidationError,
)


@pytest.mark.parametrize(
    ("status", "exc_cls", "body"),
    [
        (
            400,
            EmiteValidationError,
            {"detail": "RUC invalido", "error_code": "INVALID_RUC", "request_id": "r1"},
        ),
        (
            401,
            EmiteAuthError,
            {"detail": "API Key invalida", "error_code": "UNAUTHORIZED", "request_id": "r2"},
        ),
        (
            403,
            EmiteAuthError,
            {"detail": "Sin permisos", "error_code": "FORBIDDEN", "request_id": "r3"},
        ),
        (
            404,
            EmiteNotFoundError,
            {"detail": "No existe", "error_code": "NOT_FOUND", "request_id": "r4"},
        ),
        (
            409,
            EmiteIdempotencyError,
            {
                "detail": "Idempotency-Key en conflicto",
                "error_code": "IDEMPOTENCY_CONFLICT",
                "request_id": "r5",
            },
        ),
        (
            422,
            EmiteValidationError,
            {"detail": [{"loc": ["body", "cliente"], "msg": "Requerido"}]},
        ),
        (
            429,
            EmiteRateLimitError,
            {"detail": "Limite excedido", "error_code": "RATE_LIMIT", "request_id": "r6"},
        ),
        (
            500,
            EmiteServerError,
            {"detail": "Error interno", "error_code": "INTERNAL_ERROR", "request_id": "r7"},
        ),
    ],
)
def test_mapeo_de_errores_tipados(
    status: int,
    exc_cls: type[EmiteError],
    body: dict[str, Any],
) -> None:
    """Valida la jerarquia EmiteError y extraccion de detail/error_code/request_id."""

    def handler(request: httpx.Request) -> httpx.Response:
        headers = {
            "X-RateLimit-Limit": "60",
            "X-RateLimit-Remaining": "0",
            "X-RateLimit-Reset": "12",
        }
        if status == 429:
            headers["Retry-After"] = "7"
        return httpx.Response(status, json=body, headers=headers)

    transport = httpx.MockTransport(handler)
    with EmiteClient(api_key="emite_key", max_retries=0, transport=transport) as cliente:
        with pytest.raises(exc_cls) as exc_info:
            cliente.cuenta.obtener()

    err = exc_info.value
    assert err.status == status
    assert err.rate_limit is not None
    assert err.rate_limit.limit == 60
    assert err.rate_limit.remaining == 0
    if isinstance(err, EmiteRateLimitError):
        assert err.retry_after_seconds == 7.0
    if "request_id" in body:
        assert err.request_id == body["request_id"]
    if "error_code" in body:
        assert err.error_code == body["error_code"]


def test_reintento_en_429_y_503_con_idempotency_key() -> None:
    """Reintenta 429/503 cuando hay Idempotency-Key activa y respeta Retry-After=0."""
    intentos = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal intentos
        intentos += 1
        if intentos == 1:
            return httpx.Response(
                429,
                json={"detail": "Rate limit", "error_code": "RATE_LIMIT"},
                headers={"Retry-After": "0"},
            )
        if intentos == 2:
            return httpx.Response(503, json={"detail": "SRI temporalmente caido"})
        return httpx.Response(200, json={"id": 99, "estado": "AUTORIZADA"})

    transport = httpx.MockTransport(handler)
    with EmiteClient(
        api_key="emite_key",
        max_retries=2,
        auto_idempotency=True,
        transport=transport,
    ) as cliente:
        res = cliente.facturas.emitir(
            {
                "cliente": {"identificacion": "1793212860001"},
                "detalles": [{"descripcion": "Item", "cantidad": 1, "precio": "10.00"}],
            }
        )

    assert intentos == 3
    assert res["id"] == 99


def test_no_reintenta_post_sin_idempotency_key() -> None:
    """Regla anti-duplicados: nunca reintenta POST si auto_idempotency=False y no hay llave."""
    intentos = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal intentos
        intentos += 1
        return httpx.Response(503, json={"detail": "Gateway temporalmente no disponible"})

    transport = httpx.MockTransport(handler)
    with EmiteClient(
        api_key="emite_key",
        max_retries=3,
        auto_idempotency=False,
        transport=transport,
    ) as cliente:
        with pytest.raises(EmiteServerError):
            cliente.facturas.emitir(
                {
                    "cliente": {"identificacion": "1793212860001"},
                    "detalles": [{"descripcion": "Item", "cantidad": 1, "precio": "10.00"}],
                }
            )

    assert intentos == 1


def test_manejo_timeout_y_error_de_red() -> None:
    """Convierte TimeoutException y ConnectError en EmiteTimeoutError y EmiteNetworkError."""

    def timeout_handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("Timeout leyendo respuesta")

    with EmiteClient(
        api_key="emite_key",
        max_retries=0,
        transport=httpx.MockTransport(timeout_handler),
    ) as cliente_timeout:
        with pytest.raises(EmiteTimeoutError):
            cliente_timeout.cuenta.obtener()

    def net_handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("Fallo DNS")

    with EmiteClient(
        api_key="emite_key",
        max_retries=0,
        transport=httpx.MockTransport(net_handler),
    ) as cliente_net:
        with pytest.raises(EmiteNetworkError):
            cliente_net.cuenta.obtener()


def test_esperar_autorizacion_exito_rechazo_y_timeout(monkeypatch: pytest.MonkeyPatch) -> None:
    """Valida polling sync: estado AUTORIZADA, rechazo opt-in y timeout."""
    monkeypatch.setattr("emite_ec.resources.time.sleep", lambda _: None)
    estados = ["RECIBIDA", "AUTORIZADA"]
    indice = 0

    def handler_ok(request: httpx.Request) -> httpx.Response:
        nonlocal indice
        estado = estados[min(indice, len(estados) - 1)]
        indice += 1
        return httpx.Response(200, json={"id": 50, "estado": estado})

    with EmiteClient(api_key="emite_key", transport=httpx.MockTransport(handler_ok)) as cliente:
        res = cliente.comprobantes.esperar_autorizacion(50, timeout_seconds=5.0, interval_seconds=0.1)
        assert res["estado"] == "AUTORIZADA"

    def handler_rechazo(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"id": 51, "estado": "RECHAZADA", "mensaje_sri": "Error 70"})

    with EmiteClient(api_key="emite_key", transport=httpx.MockTransport(handler_rechazo)) as cli_r:
        with pytest.raises(EmiteError) as err_rechazo:
            cli_r.comprobantes.esperar_autorizacion(51, lanzar_en_rechazo=True)
        assert err_rechazo.value.error_code == "SRI_RECHAZADA"

    def handler_pendiente(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"id": 52, "estado": "PENDIENTE"})

    reloj = {"t": 0.0}

    def fake_monotonic() -> float:
        val = reloj["t"]
        reloj["t"] += 2.0
        return val

    monkeypatch.setattr("emite_ec.resources.time.monotonic", fake_monotonic)
    with EmiteClient(api_key="emite_key", transport=httpx.MockTransport(handler_pendiente)) as cli_t:
        with pytest.raises(EmiteTimeoutError):
            cli_t.comprobantes.esperar_autorizacion(52, timeout_seconds=1.0, interval_seconds=0.1)


@pytest.mark.asyncio
async def test_async_rechazo_en_esperar_autorizacion() -> None:
    """Valida polling async cuando el comprobante es rechazado."""

    async def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"id": 77, "estado": "RECHAZADA", "mensaje_sri": "Clave duplicada"})

    async with AsyncEmiteClient(api_key="emite_key", transport=httpx.MockTransport(handler)) as cli:
        with pytest.raises(EmiteError) as exc:
            await cli.comprobantes.esperar_autorizacion(77, lanzar_en_rechazo=True)
        assert exc.value.error_code == "SRI_RECHAZADA"
