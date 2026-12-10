"""Transporte HTTP resiliente (sync y async) sobre httpx para la API B2B de EMITE."""

from __future__ import annotations

import asyncio
import json
import random
import time
import uuid
from email.utils import parsedate_to_datetime
from typing import Any, Mapping, Optional, Union

import httpx

from ._version import __version__
from .exceptions import (
    EmiteAuthError,
    EmiteError,
    EmiteIdempotencyError,
    EmiteNetworkError,
    EmiteNotFoundError,
    EmiteRateLimitError,
    EmiteServerError,
    EmiteTimeoutError,
    EmiteValidationError,
    RateLimitInfo,
)
from .models import AmbienteSri, EmiteResponse

SDK_NAME = "emite-ec"
DEFAULT_BASE_URL = "https://api.emite.ec/api/v1/b2b"
DEFAULT_TIMEOUT_SECONDS = 30.0
DEFAULT_MAX_RETRIES = 2


def extraer_rate_limit(headers: httpx.Headers) -> Optional[RateLimitInfo]:
    """Extrae las cabeceras estandar X-RateLimit-* si estan presentes."""
    limit_raw = headers.get("x-ratelimit-limit")
    remaining_raw = headers.get("x-ratelimit-remaining")
    reset_raw = headers.get("x-ratelimit-reset")
    if limit_raw is None and remaining_raw is None and reset_raw is None:
        return None
    try:
        limit = int(limit_raw) if limit_raw is not None else 0
        remaining = int(remaining_raw) if remaining_raw is not None else 0
        reset = int(reset_raw) if reset_raw is not None else 0
    except ValueError:
        return None
    return RateLimitInfo(limit=limit, remaining=remaining, reset=reset)


def _parsear_retry_after(headers: httpx.Headers) -> Optional[float]:
    raw = headers.get("retry-after")
    if not raw:
        return None
    try:
        val = float(raw)
        return val if val >= 0 else None
    except ValueError:
        pass
    try:
        dt = parsedate_to_datetime(raw)
        diff = float(dt.timestamp()) - time.time()
        return max(0.0, float(diff))
    except (TypeError, ValueError):
        return None


def _construir_mensaje_error(status: int, detail: Any, raw_text: str) -> str:
    if isinstance(detail, str) and detail.strip():
        return detail
    if isinstance(detail, list) and detail:
        partes: list[str] = []
        for item in detail:
            if isinstance(item, dict):
                loc_val = item.get("loc")
                loc = ".".join(str(x) for x in loc_val) if isinstance(loc_val, list) else ""
                msg = str(item.get("msg") or json.dumps(item, ensure_ascii=False))
                partes.append(f"{loc}: {msg}" if loc else msg)
            else:
                partes.append(str(item))
        return f"Error de validacion HTTP {status}: {'; '.join(partes)}"
    if raw_text.strip():
        return f"Error HTTP {status}: {raw_text[:300]}"
    return f"Error HTTP {status} en la API de EMITE"


def _construir_excepcion_http(
    status: int,
    headers: httpx.Headers,
    raw_body: Any,
    raw_text: str,
    rate_limit: Optional[RateLimitInfo],
) -> EmiteError:
    request_id = headers.get("x-request-id") or headers.get("x-correlation-id")
    detail: Any = None
    error_code = f"HTTP_{status}"

    if isinstance(raw_body, dict):
        if "detail" in raw_body:
            detail = raw_body.get("detail")
        if isinstance(raw_body.get("error_code"), str):
            error_code = str(raw_body["error_code"])
        if isinstance(raw_body.get("request_id"), str):
            request_id = str(raw_body["request_id"])

    message = _construir_mensaje_error(status, detail, raw_text)
    if status in (401, 403):
        return EmiteAuthError(
            message,
            status=status,
            error_code=error_code,
            detail=detail,
            request_id=request_id,
            rate_limit=rate_limit,
            raw_body=raw_body if raw_body is not None else raw_text,
        )
    if status == 404:
        return EmiteNotFoundError(
            message,
            status=status,
            error_code=error_code,
            detail=detail,
            request_id=request_id,
            rate_limit=rate_limit,
            raw_body=raw_body if raw_body is not None else raw_text,
        )
    if status == 409:
        return EmiteIdempotencyError(
            message,
            status=status,
            error_code=error_code,
            detail=detail,
            request_id=request_id,
            rate_limit=rate_limit,
            raw_body=raw_body if raw_body is not None else raw_text,
        )
    if status in (400, 422):
        return EmiteValidationError(
            message,
            status=status,
            error_code=error_code,
            detail=detail,
            request_id=request_id,
            rate_limit=rate_limit,
            raw_body=raw_body if raw_body is not None else raw_text,
        )
    if status == 429:
        return EmiteRateLimitError(
            message,
            status=status,
            error_code=error_code,
            detail=detail,
            request_id=request_id,
            rate_limit=rate_limit,
            raw_body=raw_body if raw_body is not None else raw_text,
            retry_after_seconds=_parsear_retry_after(headers),
        )
    if status >= 500 or status == 402:
        return EmiteServerError(
            message,
            status=status,
            error_code=error_code,
            detail=detail,
            request_id=request_id,
            rate_limit=rate_limit,
            raw_body=raw_body if raw_body is not None else raw_text,
        )
    return EmiteError(
        message,
        status=status,
        error_code=error_code,
        detail=detail,
        request_id=request_id,
        rate_limit=rate_limit,
        raw_body=raw_body if raw_body is not None else raw_text,
    )


def _puede_reintentar(method: str, idempotency_key: Optional[str], status: Optional[int] = None) -> bool:
    if status is not None and status not in (429, 502, 503, 504):
        return False
    if method == "POST" and not idempotency_key:
        return False
    return method in ("GET", "PUT", "DELETE") or (method == "POST" and bool(idempotency_key))


def _calcular_backoff_segundos(intento: int, retry_after_seconds: Optional[float] = None) -> float:
    if retry_after_seconds is not None and retry_after_seconds >= 0:
        return min(float(retry_after_seconds), 15.0)
    base = 0.3 * float(2**intento)
    jitter = random.uniform(0.0, 0.1)
    return min(base + jitter, 10.0)


def _limpiar_query(query: Optional[Mapping[str, Any]]) -> dict[str, Union[str, int, bool]]:
    if not query:
        return {}
    salida: dict[str, Union[str, int, bool]] = {}
    for k, v in query.items():
        if v is not None:
            salida[k] = v
    return salida


def _decodificar_respuesta_exitosa(
    response: httpx.Response,
    response_type: str,
) -> Any:
    if response_type == "bytes":
        return response.content
    if response_type == "text":
        return response.content.decode("utf-8")
    return response.json() if response.content else {}


class _BaseTransportConfig:
    def __init__(
        self,
        *,
        api_key: str,
        ambiente: Optional[AmbienteSri] = None,
        base_url: str = DEFAULT_BASE_URL,
        timeout: float = DEFAULT_TIMEOUT_SECONDS,
        max_retries: int = DEFAULT_MAX_RETRIES,
        auto_idempotency: bool = True,
        user_agent_suffix: Optional[str] = None,
    ) -> None:
        if not isinstance(api_key, str) or not api_key.strip():
            raise EmiteAuthError(
                "Debes proporcionar una api_key valida al inicializar el cliente de EMITE.",
                error_code="MISSING_API_KEY",
            )
        self.api_key = api_key.strip()
        self.default_ambiente = ambiente
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self.max_retries = max(0, max_retries)
        self.auto_idempotency = auto_idempotency
        sufijo = f" ({user_agent_suffix.strip()})" if user_agent_suffix and user_agent_suffix.strip() else ""
        self.user_agent = f"emite-sdk-py/{__version__}{sufijo}"
        self.last_rate_limit: Optional[RateLimitInfo] = None
        self.last_request_id: Optional[str] = None

    def build_url(self, path: str) -> str:
        norm = path if path.startswith("/") else f"/{path}"
        return f"{self.base_url}{norm}"

    def resolve_idempotency_key(
        self,
        *,
        supports_idempotency: bool,
        explicit_key: Optional[str],
    ) -> Optional[str]:
        if explicit_key and explicit_key.strip():
            return explicit_key.strip()
        if supports_idempotency and self.auto_idempotency:
            return str(uuid.uuid4())
        return None

    def build_headers(
        self,
        *,
        accept: Optional[str],
        idempotency_key: Optional[str],
        has_body: bool,
        extra_headers: Optional[Mapping[str, str]],
    ) -> dict[str, str]:
        headers: dict[str, str] = {
            "X-API-Key": self.api_key,
            "User-Agent": self.user_agent,
            "Accept": accept or "application/json",
        }
        if has_body:
            headers["Content-Type"] = "application/json"
        if idempotency_key:
            headers["Idempotency-Key"] = idempotency_key
        if extra_headers:
            headers.update(extra_headers)
        return headers

    def record_response_meta(self, response: httpx.Response) -> tuple[Optional[RateLimitInfo], Optional[str]]:
        rate_limit = extraer_rate_limit(response.headers)
        request_id = response.headers.get("x-request-id") or response.headers.get("x-correlation-id")
        if rate_limit is not None:
            self.last_rate_limit = rate_limit
        if request_id is not None:
            self.last_request_id = request_id
        return rate_limit, request_id

    def parse_http_error(self, response: httpx.Response, rate_limit: Optional[RateLimitInfo]) -> EmiteError:
        raw_text = response.text
        try:
            raw_json: Any = response.json() if raw_text else None
        except ValueError:
            raw_json = None
        err = _construir_excepcion_http(
            response.status_code, response.headers, raw_json, raw_text, rate_limit
        )
        if err.request_id:
            self.last_request_id = err.request_id
        return err


class SyncHttpTransport(_BaseTransportConfig):
    """Transporte HTTP sincrono con reintentos seguros e inyeccion de cliente/transporte httpx."""

    def __init__(
        self,
        *,
        api_key: str,
        ambiente: Optional[AmbienteSri] = None,
        base_url: str = DEFAULT_BASE_URL,
        timeout: float = DEFAULT_TIMEOUT_SECONDS,
        max_retries: int = DEFAULT_MAX_RETRIES,
        auto_idempotency: bool = True,
        user_agent_suffix: Optional[str] = None,
        http_client: Optional[httpx.Client] = None,
        transport: Optional[httpx.BaseTransport] = None,
    ) -> None:
        super().__init__(
            api_key=api_key,
            ambiente=ambiente,
            base_url=base_url,
            timeout=timeout,
            max_retries=max_retries,
            auto_idempotency=auto_idempotency,
            user_agent_suffix=user_agent_suffix,
        )
        self._owns_client = http_client is None
        self._client = http_client or httpx.Client(timeout=timeout, transport=transport)

    def close(self) -> None:
        if self._owns_client:
            self._client.close()

    def request(
        self,
        *,
        method: str,
        path: str,
        query: Optional[Mapping[str, Any]] = None,
        body: Any = None,
        supports_idempotency: bool = False,
        response_type: str = "json",
        accept: Optional[str] = None,
        idempotency_key: Optional[str] = None,
        timeout: Optional[float] = None,
        headers: Optional[Mapping[str, str]] = None,
    ) -> EmiteResponse[Any]:
        url = self.build_url(path)
        params = _limpiar_query(query)
        idem = self.resolve_idempotency_key(
            supports_idempotency=supports_idempotency,
            explicit_key=idempotency_key,
        )
        req_headers = self.build_headers(
            accept=accept,
            idempotency_key=idem,
            has_body=body is not None,
            extra_headers=headers,
        )
        req_timeout = self.timeout if timeout is None else timeout
        ultimo_error: Optional[EmiteError] = None

        for intento in range(self.max_retries + 1):
            try:
                response = self._client.request(
                    method=method,
                    url=url,
                    params=params or None,
                    json=body,
                    headers=req_headers,
                    timeout=req_timeout,
                )
            except httpx.TimeoutException as exc:
                err_to = EmiteTimeoutError(
                    f"Tiempo de espera agotado ({req_timeout}s) al invocar {method} {path}.",
                    error_code="REQUEST_TIMEOUT",
                )
                if intento < self.max_retries and _puede_reintentar(method, idem):
                    ultimo_error = err_to
                    time.sleep(_calcular_backoff_segundos(intento))
                    continue
                raise err_to from exc
            except httpx.HTTPError as exc:
                err_net = EmiteNetworkError(
                    f"Error de red al invocar {method} {path}: {exc}",
                    error_code="NETWORK_ERROR",
                )
                if intento < self.max_retries and _puede_reintentar(method, idem):
                    ultimo_error = err_net
                    time.sleep(_calcular_backoff_segundos(intento))
                    continue
                raise err_net from exc

            rate_limit, request_id = self.record_response_meta(response)
            if response.is_error:
                err_http = self.parse_http_error(response, rate_limit)
                if intento < self.max_retries and _puede_reintentar(method, idem, response.status_code):
                    ultimo_error = err_http
                    retry_after = (
                        err_http.retry_after_seconds
                        if isinstance(err_http, EmiteRateLimitError)
                        else None
                    )
                    time.sleep(_calcular_backoff_segundos(intento, retry_after))
                    continue
                raise err_http

            data = _decodificar_respuesta_exitosa(response, response_type)
            return EmiteResponse(
                data=data,
                status=response.status_code,
                request_id=request_id,
                rate_limit=rate_limit,
                headers=response.headers,
            )

        raise ultimo_error or EmiteError("Error desconocido ejecutando peticion B2B.")


class AsyncHttpTransport(_BaseTransportConfig):
    """Transporte HTTP asincrono con reintentos seguros e inyeccion de cliente/transporte httpx."""

    def __init__(
        self,
        *,
        api_key: str,
        ambiente: Optional[AmbienteSri] = None,
        base_url: str = DEFAULT_BASE_URL,
        timeout: float = DEFAULT_TIMEOUT_SECONDS,
        max_retries: int = DEFAULT_MAX_RETRIES,
        auto_idempotency: bool = True,
        user_agent_suffix: Optional[str] = None,
        http_client: Optional[httpx.AsyncClient] = None,
        transport: Optional[httpx.AsyncBaseTransport] = None,
    ) -> None:
        super().__init__(
            api_key=api_key,
            ambiente=ambiente,
            base_url=base_url,
            timeout=timeout,
            max_retries=max_retries,
            auto_idempotency=auto_idempotency,
            user_agent_suffix=user_agent_suffix,
        )
        self._owns_client = http_client is None
        self._client = http_client or httpx.AsyncClient(timeout=timeout, transport=transport)

    async def aclose(self) -> None:
        if self._owns_client:
            await self._client.aclose()

    async def request(
        self,
        *,
        method: str,
        path: str,
        query: Optional[Mapping[str, Any]] = None,
        body: Any = None,
        supports_idempotency: bool = False,
        response_type: str = "json",
        accept: Optional[str] = None,
        idempotency_key: Optional[str] = None,
        timeout: Optional[float] = None,
        headers: Optional[Mapping[str, str]] = None,
    ) -> EmiteResponse[Any]:
        url = self.build_url(path)
        params = _limpiar_query(query)
        idem = self.resolve_idempotency_key(
            supports_idempotency=supports_idempotency,
            explicit_key=idempotency_key,
        )
        req_headers = self.build_headers(
            accept=accept,
            idempotency_key=idem,
            has_body=body is not None,
            extra_headers=headers,
        )
        req_timeout = self.timeout if timeout is None else timeout
        ultimo_error: Optional[EmiteError] = None

        for intento in range(self.max_retries + 1):
            try:
                response = await self._client.request(
                    method=method,
                    url=url,
                    params=params or None,
                    json=body,
                    headers=req_headers,
                    timeout=req_timeout,
                )
            except httpx.TimeoutException as exc:
                err_to = EmiteTimeoutError(
                    f"Tiempo de espera agotado ({req_timeout}s) al invocar {method} {path}.",
                    error_code="REQUEST_TIMEOUT",
                )
                if intento < self.max_retries and _puede_reintentar(method, idem):
                    ultimo_error = err_to
                    await asyncio.sleep(_calcular_backoff_segundos(intento))
                    continue
                raise err_to from exc
            except httpx.HTTPError as exc:
                err_net = EmiteNetworkError(
                    f"Error de red al invocar {method} {path}: {exc}",
                    error_code="NETWORK_ERROR",
                )
                if intento < self.max_retries and _puede_reintentar(method, idem):
                    ultimo_error = err_net
                    await asyncio.sleep(_calcular_backoff_segundos(intento))
                    continue
                raise err_net from exc

            rate_limit, request_id = self.record_response_meta(response)
            if response.is_error:
                err_http = self.parse_http_error(response, rate_limit)
                if intento < self.max_retries and _puede_reintentar(method, idem, response.status_code):
                    ultimo_error = err_http
                    retry_after = (
                        err_http.retry_after_seconds
                        if isinstance(err_http, EmiteRateLimitError)
                        else None
                    )
                    await asyncio.sleep(_calcular_backoff_segundos(intento, retry_after))
                    continue
                raise err_http

            data = _decodificar_respuesta_exitosa(response, response_type)
            return EmiteResponse(
                data=data,
                status=response.status_code,
                request_id=request_id,
                rate_limit=rate_limit,
                headers=response.headers,
            )

        raise ultimo_error or EmiteError("Error desconocido ejecutando peticion B2B.")
