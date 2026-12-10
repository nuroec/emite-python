"""Excepciones tipadas y metadatos de cuota para el SDK oficial de EMITE."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Literal, Optional, Union

EmiteWebhookErrorReason = Literal[
    "MISSING_SIGNATURE",
    "INVALID_FORMAT",
    "TIMESTAMP_MISMATCH",
    "TIMESTAMP_EXPIRED",
    "SIGNATURE_MISMATCH",
    "INVALID_PAYLOAD",
]


@dataclass(frozen=True)
class RateLimitInfo:
    """Informacion de cuotas por ventana enviada por el limitador de tasa de EMITE."""

    limit: int
    remaining: int
    reset: int


class EmiteError(Exception):
    """Error base para cualquier fallo devuelto por la API B2B de EMITE o la capa de red."""

    def __init__(
        self,
        message: str,
        *,
        status: Optional[int] = None,
        error_code: str = "EMITE_ERROR",
        detail: Optional[Union[str, list[dict[str, Any]]]] = None,
        request_id: Optional[str] = None,
        rate_limit: Optional[RateLimitInfo] = None,
        raw_body: Any = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.status = status
        self.error_code = error_code
        self.detail = detail
        self.request_id = request_id
        self.rate_limit = rate_limit
        self.raw_body = raw_body


class EmiteAuthError(EmiteError):
    """Error de autenticacion o autorizacion (HTTP 401/403, e.g. UNAUTHORIZED_API_KEY, PLAN_API_DISABLED)."""


class EmiteValidationError(EmiteError):
    """Error de validacion tributaria o de esquema (HTTP 400/422)."""


class EmiteIdempotencyError(EmiteError):
    """Error de conflicto o idempotencia (HTTP 409, p. ej. IDEMPOTENCY_PAYLOAD_MISMATCH)."""


class EmiteRateLimitError(EmiteError):
    """Error de limite de tasa superado (HTTP 429)."""

    def __init__(
        self,
        message: str,
        *,
        retry_after_seconds: Optional[float] = None,
        status: Optional[int] = 429,
        error_code: str = "RATE_LIMIT_EXCEEDED",
        detail: Optional[Union[str, list[dict[str, Any]]]] = None,
        request_id: Optional[str] = None,
        rate_limit: Optional[RateLimitInfo] = None,
        raw_body: Any = None,
    ) -> None:
        super().__init__(
            message,
            status=status,
            error_code=error_code,
            detail=detail,
            request_id=request_id,
            rate_limit=rate_limit,
            raw_body=raw_body,
        )
        self.retry_after_seconds = retry_after_seconds


class EmiteNotFoundError(EmiteError):
    """Recurso no encontrado en el tenant o SRI (HTTP 404)."""


class EmiteServerError(EmiteError):
    """Error interno del servidor, cuota 402 o intermitencia aguas arriba (HTTP 5xx)."""


class EmiteTimeoutError(EmiteError):
    """Timeout de la peticion HTTP o del polling de espera de autorizacion."""


class EmiteNetworkError(EmiteError):
    """Error de conectividad de red antes de recibir respuesta HTTP."""


class EmiteWebhookError(Exception):
    """Error lanzado al fallar la verificacion HMAC o la ventana anti-replay de un webhook."""

    def __init__(self, reason: EmiteWebhookErrorReason, message: str) -> None:
        super().__init__(message)
        self.reason = reason
        self.message = message
