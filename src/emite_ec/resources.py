"""Recursos sincronos y asincronos que cubren los 22 paths B2B de EMITE."""

from __future__ import annotations

import asyncio
import time
from typing import Any, Generic, Literal, Mapping, Optional, TypeVar, Union, overload
from urllib.parse import quote

from ._http import AsyncHttpTransport, SyncHttpTransport
from .exceptions import EmiteError, EmiteTimeoutError
from .models import (
    AmbienteSri,
    CatalogosResponse,
    CatalogosRetencionesResponse,
    ClienteCreate,
    ClienteResponse,
    ClienteUpdate,
    ComprobanteResponse,
    ConsultaIdentificacionResponse,
    ConsultaValidezResponse,
    CuentaResponse,
    EliminarResponse,
    EmiteResponse,
    EnviarWhatsAppResponse,
    FormatoRide,
    ProductoCreate,
    ProductoResponse,
    ProductoUpdate,
    ReenviarCorreoRequest,
    ReenviarCorreoResponse,
)

TPayload = TypeVar("TPayload", bound=Mapping[str, Any])
_ESTADOS_TERMINALES = frozenset({"AUTORIZADA", "RECHAZADA", "ANULADA", "ERROR", "ERROR_FIRMA"})


def _aplicar_ambiente_por_defecto(
    payload: Mapping[str, Any],
    ambiente_por_defecto: Optional[AmbienteSri],
) -> dict[str, Any]:
    copia = dict(payload)
    if copia.get("ambiente") is None and "ambiente" not in copia and ambiente_por_defecto is not None:
        copia["ambiente"] = ambiente_por_defecto
    return copia


class RecursoEmision(Generic[TPayload]):
    """Recurso sincrono de emision para un tipo de comprobante SRI."""

    def __init__(self, transport: SyncHttpTransport, endpoint: str) -> None:
        self._transport = transport
        self._endpoint = endpoint

    @overload
    def emitir(
        self,
        payload: TPayload,
        *,
        idempotency_key: Optional[str] = None,
        timeout: Optional[float] = None,
        headers: Optional[Mapping[str, str]] = None,
        con_respuesta: Literal[False] = False,
    ) -> ComprobanteResponse: ...

    @overload
    def emitir(
        self,
        payload: TPayload,
        *,
        idempotency_key: Optional[str] = None,
        timeout: Optional[float] = None,
        headers: Optional[Mapping[str, str]] = None,
        con_respuesta: Literal[True],
    ) -> EmiteResponse[ComprobanteResponse]: ...

    def emitir(
        self,
        payload: TPayload,
        *,
        idempotency_key: Optional[str] = None,
        timeout: Optional[float] = None,
        headers: Optional[Mapping[str, str]] = None,
        con_respuesta: bool = False,
    ) -> Union[ComprobanteResponse, EmiteResponse[ComprobanteResponse]]:
        body = _aplicar_ambiente_por_defecto(payload, self._transport.default_ambiente)
        meta = self._transport.request(
            method="POST",
            path=self._endpoint,
            body=body,
            supports_idempotency=True,
            idempotency_key=idempotency_key,
            timeout=timeout,
            headers=headers,
        )
        return meta if con_respuesta else meta.data


class AsyncRecursoEmision(Generic[TPayload]):
    """Recurso asincrono de emision para un tipo de comprobante SRI."""

    def __init__(self, transport: AsyncHttpTransport, endpoint: str) -> None:
        self._transport = transport
        self._endpoint = endpoint

    @overload
    async def emitir(
        self,
        payload: TPayload,
        *,
        idempotency_key: Optional[str] = None,
        timeout: Optional[float] = None,
        headers: Optional[Mapping[str, str]] = None,
        con_respuesta: Literal[False] = False,
    ) -> ComprobanteResponse: ...

    @overload
    async def emitir(
        self,
        payload: TPayload,
        *,
        idempotency_key: Optional[str] = None,
        timeout: Optional[float] = None,
        headers: Optional[Mapping[str, str]] = None,
        con_respuesta: Literal[True],
    ) -> EmiteResponse[ComprobanteResponse]: ...

    async def emitir(
        self,
        payload: TPayload,
        *,
        idempotency_key: Optional[str] = None,
        timeout: Optional[float] = None,
        headers: Optional[Mapping[str, str]] = None,
        con_respuesta: bool = False,
    ) -> Union[ComprobanteResponse, EmiteResponse[ComprobanteResponse]]:
        body = _aplicar_ambiente_por_defecto(payload, self._transport.default_ambiente)
        meta = await self._transport.request(
            method="POST",
            path=self._endpoint,
            body=body,
            supports_idempotency=True,
            idempotency_key=idempotency_key,
            timeout=timeout,
            headers=headers,
        )
        return meta if con_respuesta else meta.data


class ComprobantesResource:
    """Gestion sincrona, consulta, XML/RIDE y polling SRI de comprobantes."""

    def __init__(self, transport: SyncHttpTransport) -> None:
        self._transport = transport

    def listar(
        self,
        *,
        skip: Optional[int] = None,
        limit: Optional[int] = None,
        timeout: Optional[float] = None,
        headers: Optional[Mapping[str, str]] = None,
    ) -> list[ComprobanteResponse]:
        meta = self._transport.request(
            method="GET",
            path="/comprobantes",
            query={"skip": skip, "limit": limit},
            timeout=timeout,
            headers=headers,
        )
        return list(meta.data)

    def obtener(
        self,
        id_o_clave: Union[int, str],
        *,
        timeout: Optional[float] = None,
        headers: Optional[Mapping[str, str]] = None,
    ) -> ComprobanteResponse:
        ref = quote(str(id_o_clave), safe="")
        meta = self._transport.request(
            method="GET",
            path=f"/comprobantes/{ref}",
            timeout=timeout,
            headers=headers,
        )
        res: ComprobanteResponse = meta.data
        return res

    def consultar_validez(
        self,
        clave_acceso: str,
        *,
        consultar_sri_en_vivo: Optional[bool] = None,
        timeout: Optional[float] = None,
        headers: Optional[Mapping[str, str]] = None,
    ) -> ConsultaValidezResponse:
        clave_ref = quote(clave_acceso, safe="")
        meta = self._transport.request(
            method="GET",
            path=f"/comprobantes/consultar/{clave_ref}",
            query={"consultar_sri_en_vivo": consultar_sri_en_vivo},
            timeout=timeout,
            headers=headers,
        )
        res: ConsultaValidezResponse = meta.data
        return res

    def descargar_xml(
        self,
        id_o_clave: Union[int, str],
        *,
        timeout: Optional[float] = None,
        headers: Optional[Mapping[str, str]] = None,
    ) -> str:
        ref = quote(str(id_o_clave), safe="")
        meta = self._transport.request(
            method="GET",
            path=f"/comprobantes/{ref}/xml",
            response_type="text",
            accept="application/xml, text/xml",
            timeout=timeout,
            headers=headers,
        )
        return str(meta.data)

    def descargar_ride(
        self,
        id_o_clave: Union[int, str],
        *,
        formato: Optional[FormatoRide] = None,
        timeout: Optional[float] = None,
        headers: Optional[Mapping[str, str]] = None,
    ) -> bytes:
        ref = quote(str(id_o_clave), safe="")
        meta = self._transport.request(
            method="GET",
            path=f"/comprobantes/{ref}/ride",
            query={"formato": formato},
            response_type="bytes",
            accept="application/pdf",
            timeout=timeout,
            headers=headers,
        )
        return bytes(meta.data)

    def descargar_pdf(
        self,
        id_o_clave: Union[int, str],
        *,
        formato: Optional[FormatoRide] = None,
        timeout: Optional[float] = None,
        headers: Optional[Mapping[str, str]] = None,
    ) -> bytes:
        ref = quote(str(id_o_clave), safe="")
        meta = self._transport.request(
            method="GET",
            path=f"/comprobantes/{ref}/pdf",
            query={"formato": formato},
            response_type="bytes",
            accept="application/pdf",
            timeout=timeout,
            headers=headers,
        )
        return bytes(meta.data)

    def reenviar_correo(
        self,
        id_o_clave: Union[int, str],
        payload: Optional[ReenviarCorreoRequest] = None,
        *,
        timeout: Optional[float] = None,
        headers: Optional[Mapping[str, str]] = None,
    ) -> ReenviarCorreoResponse:
        ref = quote(str(id_o_clave), safe="")
        meta = self._transport.request(
            method="POST",
            path=f"/comprobantes/{ref}/reenviar-correo",
            body=dict(payload) if payload is not None else {},
            timeout=timeout,
            headers=headers,
        )
        res: ReenviarCorreoResponse = meta.data
        return res

    def enviar_whatsapp(
        self,
        id_o_clave: Union[int, str],
        *,
        timeout: Optional[float] = None,
        headers: Optional[Mapping[str, str]] = None,
    ) -> EnviarWhatsAppResponse:
        """Reenvia por WhatsApp el aviso de un comprobante autorizado en produccion (maximo 2).

        202 con el aviso en cola. Errores: 400 (pruebas o no autorizado), 403 PLAN_WHATSAPP_DISABLED,
        404 DOCUMENT_NOT_FOUND y 409 por motivo operativo (LIMITE_REENVIOS, SIN_CUPO, BLOQUEADO_BYO...).
        """
        ref = quote(str(id_o_clave), safe="")
        meta = self._transport.request(
            method="POST",
            path=f"/comprobantes/{ref}/enviar-whatsapp",
            timeout=timeout,
            headers=headers,
        )
        res: EnviarWhatsAppResponse = meta.data
        return res

    def eliminar(
        self,
        id_o_clave: Union[int, str],
        *,
        timeout: Optional[float] = None,
        headers: Optional[Mapping[str, str]] = None,
    ) -> EliminarResponse:
        ref = quote(str(id_o_clave), safe="")
        meta = self._transport.request(
            method="DELETE",
            path=f"/comprobantes/{ref}",
            timeout=timeout,
            headers=headers,
        )
        res: EliminarResponse = meta.data
        return res

    def anular(
        self,
        id_o_clave: Union[int, str],
        *,
        timeout: Optional[float] = None,
        headers: Optional[Mapping[str, str]] = None,
    ) -> EliminarResponse:
        return self.eliminar(id_o_clave, timeout=timeout, headers=headers)

    def esperar_autorizacion(
        self,
        id_o_clave: Union[int, str],
        *,
        timeout_seconds: float = 30.0,
        interval_seconds: float = 1.5,
        lanzar_en_rechazo: bool = False,
    ) -> ComprobanteResponse:
        interval = max(0.1, interval_seconds)
        inicio = time.monotonic()

        while True:
            comp = self.obtener(id_o_clave)
            estado = str(comp.get("estado") or "")
            if estado in _ESTADOS_TERMINALES:
                if lanzar_en_rechazo and estado in ("RECHAZADA", "ERROR", "ERROR_FIRMA"):
                    msg = str(comp.get("mensaje_sri") or f"Comprobante en estado terminal {estado}")
                    raise EmiteError(
                        msg,
                        status=200,
                        error_code=f"SRI_{estado}",
                        detail=msg,
                        raw_body=comp,
                    )
                return comp

            transcurrido = time.monotonic() - inicio
            if transcurrido >= timeout_seconds:
                raise EmiteTimeoutError(
                    f"El comprobante {id_o_clave} continuo en estado '{estado}' tras {timeout_seconds}s.",
                    error_code="AUTHORIZATION_TIMEOUT",
                    raw_body=comp,
                )

            restante = timeout_seconds - transcurrido
            time.sleep(min(interval, restante))


class AsyncComprobantesResource:
    """Gestion asincrona, consulta, XML/RIDE y polling SRI de comprobantes."""

    def __init__(self, transport: AsyncHttpTransport) -> None:
        self._transport = transport

    async def listar(
        self,
        *,
        skip: Optional[int] = None,
        limit: Optional[int] = None,
        timeout: Optional[float] = None,
        headers: Optional[Mapping[str, str]] = None,
    ) -> list[ComprobanteResponse]:
        meta = await self._transport.request(
            method="GET",
            path="/comprobantes",
            query={"skip": skip, "limit": limit},
            timeout=timeout,
            headers=headers,
        )
        return list(meta.data)

    async def obtener(
        self,
        id_o_clave: Union[int, str],
        *,
        timeout: Optional[float] = None,
        headers: Optional[Mapping[str, str]] = None,
    ) -> ComprobanteResponse:
        ref = quote(str(id_o_clave), safe="")
        meta = await self._transport.request(
            method="GET",
            path=f"/comprobantes/{ref}",
            timeout=timeout,
            headers=headers,
        )
        res: ComprobanteResponse = meta.data
        return res

    async def consultar_validez(
        self,
        clave_acceso: str,
        *,
        consultar_sri_en_vivo: Optional[bool] = None,
        timeout: Optional[float] = None,
        headers: Optional[Mapping[str, str]] = None,
    ) -> ConsultaValidezResponse:
        clave_ref = quote(clave_acceso, safe="")
        meta = await self._transport.request(
            method="GET",
            path=f"/comprobantes/consultar/{clave_ref}",
            query={"consultar_sri_en_vivo": consultar_sri_en_vivo},
            timeout=timeout,
            headers=headers,
        )
        res: ConsultaValidezResponse = meta.data
        return res

    async def descargar_xml(
        self,
        id_o_clave: Union[int, str],
        *,
        timeout: Optional[float] = None,
        headers: Optional[Mapping[str, str]] = None,
    ) -> str:
        ref = quote(str(id_o_clave), safe="")
        meta = await self._transport.request(
            method="GET",
            path=f"/comprobantes/{ref}/xml",
            response_type="text",
            accept="application/xml, text/xml",
            timeout=timeout,
            headers=headers,
        )
        return str(meta.data)

    async def descargar_ride(
        self,
        id_o_clave: Union[int, str],
        *,
        formato: Optional[FormatoRide] = None,
        timeout: Optional[float] = None,
        headers: Optional[Mapping[str, str]] = None,
    ) -> bytes:
        ref = quote(str(id_o_clave), safe="")
        meta = await self._transport.request(
            method="GET",
            path=f"/comprobantes/{ref}/ride",
            query={"formato": formato},
            response_type="bytes",
            accept="application/pdf",
            timeout=timeout,
            headers=headers,
        )
        return bytes(meta.data)

    async def descargar_pdf(
        self,
        id_o_clave: Union[int, str],
        *,
        formato: Optional[FormatoRide] = None,
        timeout: Optional[float] = None,
        headers: Optional[Mapping[str, str]] = None,
    ) -> bytes:
        ref = quote(str(id_o_clave), safe="")
        meta = await self._transport.request(
            method="GET",
            path=f"/comprobantes/{ref}/pdf",
            query={"formato": formato},
            response_type="bytes",
            accept="application/pdf",
            timeout=timeout,
            headers=headers,
        )
        return bytes(meta.data)

    async def reenviar_correo(
        self,
        id_o_clave: Union[int, str],
        payload: Optional[ReenviarCorreoRequest] = None,
        *,
        timeout: Optional[float] = None,
        headers: Optional[Mapping[str, str]] = None,
    ) -> ReenviarCorreoResponse:
        ref = quote(str(id_o_clave), safe="")
        meta = await self._transport.request(
            method="POST",
            path=f"/comprobantes/{ref}/reenviar-correo",
            body=dict(payload) if payload is not None else {},
            timeout=timeout,
            headers=headers,
        )
        res: ReenviarCorreoResponse = meta.data
        return res

    async def enviar_whatsapp(
        self,
        id_o_clave: Union[int, str],
        *,
        timeout: Optional[float] = None,
        headers: Optional[Mapping[str, str]] = None,
    ) -> EnviarWhatsAppResponse:
        """Reenvia por WhatsApp el aviso de un comprobante autorizado en produccion (maximo 2).

        202 con el aviso en cola. Errores: 400 (pruebas o no autorizado), 403 PLAN_WHATSAPP_DISABLED,
        404 DOCUMENT_NOT_FOUND y 409 por motivo operativo (LIMITE_REENVIOS, SIN_CUPO, BLOQUEADO_BYO...).
        """
        ref = quote(str(id_o_clave), safe="")
        meta = await self._transport.request(
            method="POST",
            path=f"/comprobantes/{ref}/enviar-whatsapp",
            timeout=timeout,
            headers=headers,
        )
        res: EnviarWhatsAppResponse = meta.data
        return res

    async def eliminar(
        self,
        id_o_clave: Union[int, str],
        *,
        timeout: Optional[float] = None,
        headers: Optional[Mapping[str, str]] = None,
    ) -> EliminarResponse:
        ref = quote(str(id_o_clave), safe="")
        meta = await self._transport.request(
            method="DELETE",
            path=f"/comprobantes/{ref}",
            timeout=timeout,
            headers=headers,
        )
        res: EliminarResponse = meta.data
        return res

    async def anular(
        self,
        id_o_clave: Union[int, str],
        *,
        timeout: Optional[float] = None,
        headers: Optional[Mapping[str, str]] = None,
    ) -> EliminarResponse:
        return await self.eliminar(id_o_clave, timeout=timeout, headers=headers)

    async def esperar_autorizacion(
        self,
        id_o_clave: Union[int, str],
        *,
        timeout_seconds: float = 30.0,
        interval_seconds: float = 1.5,
        lanzar_en_rechazo: bool = False,
    ) -> ComprobanteResponse:
        interval = max(0.1, interval_seconds)
        inicio = time.monotonic()

        while True:
            comp = await self.obtener(id_o_clave)
            estado = str(comp.get("estado") or "")
            if estado in _ESTADOS_TERMINALES:
                if lanzar_en_rechazo and estado in ("RECHAZADA", "ERROR", "ERROR_FIRMA"):
                    msg = str(comp.get("mensaje_sri") or f"Comprobante en estado terminal {estado}")
                    raise EmiteError(
                        msg,
                        status=200,
                        error_code=f"SRI_{estado}",
                        detail=msg,
                        raw_body=comp,
                    )
                return comp

            transcurrido = time.monotonic() - inicio
            if transcurrido >= timeout_seconds:
                raise EmiteTimeoutError(
                    f"El comprobante {id_o_clave} continuo en estado '{estado}' tras {timeout_seconds}s.",
                    error_code="AUTHORIZATION_TIMEOUT",
                    raw_body=comp,
                )

            restante = timeout_seconds - transcurrido
            await asyncio.sleep(min(interval, restante))


class ClientesResource:
    """CRUD sincrono del catalogo de clientes en EMITE."""

    def __init__(self, transport: SyncHttpTransport) -> None:
        self._transport = transport

    def crear(self, payload: ClienteCreate, *, timeout: Optional[float] = None) -> ClienteResponse:
        res: ClienteResponse = self._transport.request(
            method="POST", path="/clientes", body=dict(payload), timeout=timeout
        ).data
        return res

    def listar(
        self, *, skip: Optional[int] = None, limit: Optional[int] = None, timeout: Optional[float] = None
    ) -> list[ClienteResponse]:
        return list(
            self._transport.request(
                method="GET", path="/clientes", query={"skip": skip, "limit": limit}, timeout=timeout
            ).data
        )

    def obtener(self, cliente_id: int, *, timeout: Optional[float] = None) -> ClienteResponse:
        res: ClienteResponse = self._transport.request(
            method="GET", path=f"/clientes/{cliente_id}", timeout=timeout
        ).data
        return res

    def actualizar(
        self, cliente_id: int, payload: ClienteUpdate, *, timeout: Optional[float] = None
    ) -> ClienteResponse:
        res: ClienteResponse = self._transport.request(
            method="PUT", path=f"/clientes/{cliente_id}", body=dict(payload), timeout=timeout
        ).data
        return res

    def eliminar(self, cliente_id: int, *, timeout: Optional[float] = None) -> EliminarResponse:
        res: EliminarResponse = self._transport.request(
            method="DELETE", path=f"/clientes/{cliente_id}", timeout=timeout
        ).data
        return res


class AsyncClientesResource:
    """CRUD asincrono del catalogo de clientes en EMITE."""

    def __init__(self, transport: AsyncHttpTransport) -> None:
        self._transport = transport

    async def crear(self, payload: ClienteCreate, *, timeout: Optional[float] = None) -> ClienteResponse:
        res: ClienteResponse = (
            await self._transport.request(
                method="POST", path="/clientes", body=dict(payload), timeout=timeout
            )
        ).data
        return res

    async def listar(
        self, *, skip: Optional[int] = None, limit: Optional[int] = None, timeout: Optional[float] = None
    ) -> list[ClienteResponse]:
        meta = await self._transport.request(
            method="GET", path="/clientes", query={"skip": skip, "limit": limit}, timeout=timeout
        )
        return list(meta.data)

    async def obtener(self, cliente_id: int, *, timeout: Optional[float] = None) -> ClienteResponse:
        res: ClienteResponse = (
            await self._transport.request(method="GET", path=f"/clientes/{cliente_id}", timeout=timeout)
        ).data
        return res

    async def actualizar(
        self, cliente_id: int, payload: ClienteUpdate, *, timeout: Optional[float] = None
    ) -> ClienteResponse:
        res: ClienteResponse = (
            await self._transport.request(
                method="PUT", path=f"/clientes/{cliente_id}", body=dict(payload), timeout=timeout
            )
        ).data
        return res

    async def eliminar(self, cliente_id: int, *, timeout: Optional[float] = None) -> EliminarResponse:
        res: EliminarResponse = (
            await self._transport.request(method="DELETE", path=f"/clientes/{cliente_id}", timeout=timeout)
        ).data
        return res


class ProductosResource:
    """CRUD sincrono del catalogo de productos en EMITE."""

    def __init__(self, transport: SyncHttpTransport) -> None:
        self._transport = transport

    def crear(self, payload: ProductoCreate, *, timeout: Optional[float] = None) -> ProductoResponse:
        res: ProductoResponse = self._transport.request(
            method="POST", path="/productos", body=dict(payload), timeout=timeout
        ).data
        return res

    def listar(
        self, *, skip: Optional[int] = None, limit: Optional[int] = None, timeout: Optional[float] = None
    ) -> list[ProductoResponse]:
        return list(
            self._transport.request(
                method="GET", path="/productos", query={"skip": skip, "limit": limit}, timeout=timeout
            ).data
        )

    def obtener(self, producto_id: int, *, timeout: Optional[float] = None) -> ProductoResponse:
        res: ProductoResponse = self._transport.request(
            method="GET", path=f"/productos/{producto_id}", timeout=timeout
        ).data
        return res

    def actualizar(
        self, producto_id: int, payload: ProductoUpdate, *, timeout: Optional[float] = None
    ) -> ProductoResponse:
        res: ProductoResponse = self._transport.request(
            method="PUT", path=f"/productos/{producto_id}", body=dict(payload), timeout=timeout
        ).data
        return res

    def eliminar(self, producto_id: int, *, timeout: Optional[float] = None) -> EliminarResponse:
        res: EliminarResponse = self._transport.request(
            method="DELETE", path=f"/productos/{producto_id}", timeout=timeout
        ).data
        return res


class AsyncProductosResource:
    """CRUD asincrono del catalogo de productos en EMITE."""

    def __init__(self, transport: AsyncHttpTransport) -> None:
        self._transport = transport

    async def crear(self, payload: ProductoCreate, *, timeout: Optional[float] = None) -> ProductoResponse:
        res: ProductoResponse = (
            await self._transport.request(
                method="POST", path="/productos", body=dict(payload), timeout=timeout
            )
        ).data
        return res

    async def listar(
        self, *, skip: Optional[int] = None, limit: Optional[int] = None, timeout: Optional[float] = None
    ) -> list[ProductoResponse]:
        meta = await self._transport.request(
            method="GET", path="/productos", query={"skip": skip, "limit": limit}, timeout=timeout
        )
        return list(meta.data)

    async def obtener(self, producto_id: int, *, timeout: Optional[float] = None) -> ProductoResponse:
        res: ProductoResponse = (
            await self._transport.request(method="GET", path=f"/productos/{producto_id}", timeout=timeout)
        ).data
        return res

    async def actualizar(
        self, producto_id: int, payload: ProductoUpdate, *, timeout: Optional[float] = None
    ) -> ProductoResponse:
        res: ProductoResponse = (
            await self._transport.request(
                method="PUT", path=f"/productos/{producto_id}", body=dict(payload), timeout=timeout
            )
        ).data
        return res

    async def eliminar(self, producto_id: int, *, timeout: Optional[float] = None) -> EliminarResponse:
        res: EliminarResponse = (
            await self._transport.request(method="DELETE", path=f"/productos/{producto_id}", timeout=timeout)
        ).data
        return res


class CatalogosResource:
    """Consulta sincrona de catalogos oficiales SRI."""

    def __init__(self, transport: SyncHttpTransport) -> None:
        self._transport = transport

    def obtener(self, *, timeout: Optional[float] = None) -> CatalogosResponse:
        res: CatalogosResponse = self._transport.request(
            method="GET", path="/catalogos", timeout=timeout
        ).data
        return res

    def obtener_retenciones(self, *, timeout: Optional[float] = None) -> CatalogosRetencionesResponse:
        res: CatalogosRetencionesResponse = self._transport.request(
            method="GET", path="/catalogos/retenciones", timeout=timeout
        ).data
        return res


class AsyncCatalogosResource:
    """Consulta asincrona de catalogos oficiales SRI."""

    def __init__(self, transport: AsyncHttpTransport) -> None:
        self._transport = transport

    async def obtener(self, *, timeout: Optional[float] = None) -> CatalogosResponse:
        res: CatalogosResponse = (
            await self._transport.request(method="GET", path="/catalogos", timeout=timeout)
        ).data
        return res

    async def obtener_retenciones(self, *, timeout: Optional[float] = None) -> CatalogosRetencionesResponse:
        res: CatalogosRetencionesResponse = (
            await self._transport.request(method="GET", path="/catalogos/retenciones", timeout=timeout)
        ).data
        return res


class CuentaResource:
    """Introspeccion sincrona de empresa, cuotas, certificado .p12 y secuenciales."""

    def __init__(self, transport: SyncHttpTransport) -> None:
        self._transport = transport

    def obtener(self, *, timeout: Optional[float] = None) -> CuentaResponse:
        res: CuentaResponse = self._transport.request(method="GET", path="/cuenta", timeout=timeout).data
        return res

    def obtener_estado_suscripcion(self, *, timeout: Optional[float] = None) -> CuentaResponse:
        res: CuentaResponse = self._transport.request(
            method="GET", path="/suscripcion/estado", timeout=timeout
        ).data
        return res


class AsyncCuentaResource:
    """Introspeccion asincrona de empresa, cuotas, certificado .p12 y secuenciales."""

    def __init__(self, transport: AsyncHttpTransport) -> None:
        self._transport = transport

    async def obtener(self, *, timeout: Optional[float] = None) -> CuentaResponse:
        res: CuentaResponse = (
            await self._transport.request(method="GET", path="/cuenta", timeout=timeout)
        ).data
        return res

    async def obtener_estado_suscripcion(self, *, timeout: Optional[float] = None) -> CuentaResponse:
        res: CuentaResponse = (
            await self._transport.request(method="GET", path="/suscripcion/estado", timeout=timeout)
        ).data
        return res


class ConsultasResource:
    """Consulta sincrona tributaria y societaria por RUC o cedula."""

    def __init__(self, transport: SyncHttpTransport) -> None:
        self._transport = transport

    def identificacion(
        self, numero: str, *, timeout: Optional[float] = None
    ) -> ConsultaIdentificacionResponse:
        numero_seguro = quote(str(numero).strip(), safe="")
        res: ConsultaIdentificacionResponse = self._transport.request(
            method="GET",
            path=f"/consultas/identificacion/{numero_seguro}",
            timeout=timeout,
        ).data
        return res


class AsyncConsultasResource:
    """Consulta asincrona tributaria y societaria por RUC o cedula."""

    def __init__(self, transport: AsyncHttpTransport) -> None:
        self._transport = transport

    async def identificacion(
        self, numero: str, *, timeout: Optional[float] = None
    ) -> ConsultaIdentificacionResponse:
        numero_seguro = quote(str(numero).strip(), safe="")
        res: ConsultaIdentificacionResponse = (
            await self._transport.request(
                method="GET",
                path=f"/consultas/identificacion/{numero_seguro}",
                timeout=timeout,
            )
        ).data
        return res
