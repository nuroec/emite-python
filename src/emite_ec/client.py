"""Clientes sincrono y asincrono oficiales de EMITE.EC."""

from __future__ import annotations

from typing import Any, Optional

import httpx

from ._http import (
    DEFAULT_BASE_URL,
    DEFAULT_MAX_RETRIES,
    DEFAULT_TIMEOUT_SECONDS,
    AsyncHttpTransport,
    SyncHttpTransport,
)
from .exceptions import RateLimitInfo
from .models import (
    AmbienteSri,
    FacturaCreate,
    GuiaRemisionCreate,
    LiquidacionCompraCreate,
    NotaCreditoCreate,
    NotaDebitoCreate,
    RetencionCreate,
)
from .resources import (
    AsyncCatalogosResource,
    AsyncClientesResource,
    AsyncComprobantesResource,
    AsyncConsultasResource,
    AsyncCuentaResource,
    AsyncProductosResource,
    AsyncRecursoEmision,
    CatalogosResource,
    ClientesResource,
    ComprobantesResource,
    ConsultasResource,
    CuentaResource,
    ProductosResource,
    RecursoEmision,
)


class EmiteClient:
    """Cliente sincrono oficial de la API B2B de Facturacion Electronica SRI Ecuador de EMITE.EC."""

    def __init__(
        self,
        api_key: str,
        *,
        ambiente: Optional[AmbienteSri] = None,
        base_url: str = DEFAULT_BASE_URL,
        timeout: float = DEFAULT_TIMEOUT_SECONDS,
        max_retries: int = DEFAULT_MAX_RETRIES,
        auto_idempotency: bool = True,
        user_agent_suffix: Optional[str] = None,
        http_client: Optional[httpx.Client] = None,
        transport: Optional[httpx.BaseTransport] = None,
    ) -> None:
        self._transport = SyncHttpTransport(
            api_key=api_key,
            ambiente=ambiente,
            base_url=base_url,
            timeout=timeout,
            max_retries=max_retries,
            auto_idempotency=auto_idempotency,
            user_agent_suffix=user_agent_suffix,
            http_client=http_client,
            transport=transport,
        )
        self.facturas: RecursoEmision[FacturaCreate] = RecursoEmision(
            self._transport, "/comprobantes/factura"
        )
        self.liquidaciones: RecursoEmision[LiquidacionCompraCreate] = RecursoEmision(
            self._transport, "/comprobantes/liquidacion-compra"
        )
        self.notas_credito: RecursoEmision[NotaCreditoCreate] = RecursoEmision(
            self._transport, "/comprobantes/nota-credito"
        )
        self.notas_debito: RecursoEmision[NotaDebitoCreate] = RecursoEmision(
            self._transport, "/comprobantes/nota-debito"
        )
        self.guias_remision: RecursoEmision[GuiaRemisionCreate] = RecursoEmision(
            self._transport, "/comprobantes/guia-remision"
        )
        self.retenciones: RecursoEmision[RetencionCreate] = RecursoEmision(
            self._transport, "/comprobantes/retencion"
        )
        self.comprobantes = ComprobantesResource(self._transport)
        self.clientes = ClientesResource(self._transport)
        self.productos = ProductosResource(self._transport)
        self.catalogos = CatalogosResource(self._transport)
        self.consultas = ConsultasResource(self._transport)
        self.cuenta = CuentaResource(self._transport)

    @property
    def last_rate_limit(self) -> Optional[RateLimitInfo]:
        """Ultimos headers X-RateLimit-* recibidos por esta instancia."""
        return self._transport.last_rate_limit

    @property
    def last_request_id(self) -> Optional[str]:
        """Ultimo X-Request-ID recibido por esta instancia."""
        return self._transport.last_request_id

    def close(self) -> None:
        """Cierra el pool HTTP subyacente cuando es administrado por el cliente."""
        self._transport.close()

    def __enter__(self) -> EmiteClient:
        return self

    def __exit__(self, *_: Any) -> None:
        self.close()


class AsyncEmiteClient:
    """Cliente asincrono oficial (`asyncio` / `httpx.AsyncClient`) de EMITE.EC."""

    def __init__(
        self,
        api_key: str,
        *,
        ambiente: Optional[AmbienteSri] = None,
        base_url: str = DEFAULT_BASE_URL,
        timeout: float = DEFAULT_TIMEOUT_SECONDS,
        max_retries: int = DEFAULT_MAX_RETRIES,
        auto_idempotency: bool = True,
        user_agent_suffix: Optional[str] = None,
        http_client: Optional[httpx.AsyncClient] = None,
        transport: Optional[httpx.AsyncBaseTransport] = None,
    ) -> None:
        self._transport = AsyncHttpTransport(
            api_key=api_key,
            ambiente=ambiente,
            base_url=base_url,
            timeout=timeout,
            max_retries=max_retries,
            auto_idempotency=auto_idempotency,
            user_agent_suffix=user_agent_suffix,
            http_client=http_client,
            transport=transport,
        )
        self.facturas: AsyncRecursoEmision[FacturaCreate] = AsyncRecursoEmision(
            self._transport, "/comprobantes/factura"
        )
        self.liquidaciones: AsyncRecursoEmision[LiquidacionCompraCreate] = AsyncRecursoEmision(
            self._transport, "/comprobantes/liquidacion-compra"
        )
        self.notas_credito: AsyncRecursoEmision[NotaCreditoCreate] = AsyncRecursoEmision(
            self._transport, "/comprobantes/nota-credito"
        )
        self.notas_debito: AsyncRecursoEmision[NotaDebitoCreate] = AsyncRecursoEmision(
            self._transport, "/comprobantes/nota-debito"
        )
        self.guias_remision: AsyncRecursoEmision[GuiaRemisionCreate] = AsyncRecursoEmision(
            self._transport, "/comprobantes/guia-remision"
        )
        self.retenciones: AsyncRecursoEmision[RetencionCreate] = AsyncRecursoEmision(
            self._transport, "/comprobantes/retencion"
        )
        self.comprobantes = AsyncComprobantesResource(self._transport)
        self.clientes = AsyncClientesResource(self._transport)
        self.productos = AsyncProductosResource(self._transport)
        self.catalogos = AsyncCatalogosResource(self._transport)
        self.consultas = AsyncConsultasResource(self._transport)
        self.cuenta = AsyncCuentaResource(self._transport)

    @property
    def last_rate_limit(self) -> Optional[RateLimitInfo]:
        """Ultimos headers X-RateLimit-* recibidos por esta instancia."""
        return self._transport.last_rate_limit

    @property
    def last_request_id(self) -> Optional[str]:
        """Ultimo X-Request-ID recibido por esta instancia."""
        return self._transport.last_request_id

    async def aclose(self) -> None:
        """Cierra el pool HTTP asincrono subyacente cuando es administrado por el cliente."""
        await self._transport.aclose()

    async def __aenter__(self) -> AsyncEmiteClient:
        return self

    async def __aexit__(self, *_: Any) -> None:
        await self.aclose()
