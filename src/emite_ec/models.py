"""Tipos ligeros (TypedDict / dataclasses) alineados con OpenAPI 3.1 B2B de EMITE."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Generic, Literal, Mapping, Optional, TypedDict, TypeVar, Union

import httpx

from .exceptions import RateLimitInfo

T = TypeVar("T")

AmbienteSri = Literal[1, 2]
FormatoRide = Literal["a4", "80mm", "58mm"]
TipoIdentificacionSri = Literal["04", "05", "06", "07", "08"]
TipoComprobanteSri = Literal["01", "03", "04", "05", "06", "07"]
NumeroValor = Union[int, float, str]


@dataclass(frozen=True)
class EmiteResponse(Generic[T]):
    """Contenedor opcional de respuesta con cabeceras de trazabilidad y cuota."""

    data: T
    status: int
    request_id: Optional[str]
    rate_limit: Optional[RateLimitInfo]
    headers: httpx.Headers


class RequestOptions(TypedDict, total=False):
    """Opciones puntuales por peticion HTTP."""

    idempotency_key: str
    timeout: float
    headers: Mapping[str, str]


class CampoAdicional(TypedDict):
    """Campo adicional clave-valor impreso en infoAdicional y RIDE (maximo 15)."""

    nombre: str
    valor: str


class _ClienteB2BReq(TypedDict):
    identificacion: str


class ClienteB2BCreate(_ClienteB2BReq, total=False):
    tipo_identificacion: Optional[str]
    razon_social: Optional[str]
    direccion: Optional[str]
    direccion_es_defecto: Optional[bool]
    telefono: Optional[str]
    email: Optional[str]


class _DetalleB2BReq(TypedDict):
    descripcion: str


class DetalleB2BCreate(_DetalleB2BReq, total=False):
    codigo_principal: Optional[str]
    cantidad: NumeroValor
    precio: Optional[NumeroValor]
    precio_unitario: Optional[NumeroValor]
    precio_con_iva: Optional[NumeroValor]
    pvp: Optional[NumeroValor]
    precio_final: Optional[NumeroValor]
    incluye_iva: Optional[bool]
    precio_incluye_iva: Optional[bool]
    con_iva: Optional[bool]
    iva_incluido: Optional[bool]
    subtotal: Optional[NumeroValor]
    impuesto_valor: Optional[NumeroValor]
    descuento: NumeroValor
    impuesto_porcentaje: str


class _PagoB2BReq(TypedDict):
    forma_pago: str
    total: NumeroValor


class PagoB2BCreate(_PagoB2BReq, total=False):
    plazo: Optional[Union[int, str]]
    unidad_tiempo: Optional[str]


class _FacturaReq(TypedDict):
    cliente: ClienteB2BCreate
    detalles: list[DetalleB2BCreate]


class FacturaCreate(_FacturaReq, total=False):
    forma_pago: str
    pagos: Optional[list[PagoB2BCreate]]
    observaciones: Optional[str]
    establecimiento: Optional[str]
    punto_emision: Optional[str]
    secuencial: Optional[Union[int, str]]
    ambiente: Optional[AmbienteSri]
    campos_adicionales: Optional[list[CampoAdicional]]
    info_adicional: Optional[list[CampoAdicional]]
    propina: Optional[NumeroValor]
    referencia_externa: Optional[str]
    tiempo_espera_sri: Optional[int]
    enviar_whatsapp: Optional[bool]
    whatsapp_telefono: Optional[str]


class _LiquidacionReq(TypedDict):
    proveedor: ClienteB2BCreate
    detalles: list[DetalleB2BCreate]


class LiquidacionCompraCreate(_LiquidacionReq, total=False):
    forma_pago: str
    pagos: Optional[list[PagoB2BCreate]]
    establecimiento: Optional[str]
    punto_emision: Optional[str]
    secuencial: Optional[Union[int, str]]
    ambiente: Optional[AmbienteSri]
    observaciones: Optional[str]
    campos_adicionales: Optional[list[CampoAdicional]]
    referencia_externa: Optional[str]
    tiempo_espera_sri: Optional[int]
    enviar_whatsapp: Optional[bool]
    whatsapp_telefono: Optional[str]


class _DetalleNCReq(TypedDict):
    cantidad: NumeroValor


class DetalleNotaCreditoCreate(_DetalleNCReq, total=False):
    codigo_principal: Optional[str]
    descripcion: Optional[str]
    precio_unitario: Optional[NumeroValor]
    descuento: NumeroValor
    impuesto_porcentaje: str
    producto_id: Optional[int]


class _NotaCreditoReq(TypedDict):
    motivo: str


class NotaCreditoCreate(_NotaCreditoReq, total=False):
    factura_id: Optional[int]
    clave_acceso_factura: Optional[str]
    numero_factura: Optional[str]
    detalles: Optional[list[DetalleNotaCreditoCreate]]
    establecimiento: Optional[str]
    punto_emision: Optional[str]
    secuencial: Optional[Union[int, str]]
    ambiente: Optional[AmbienteSri]
    observaciones: Optional[str]
    campos_adicionales: Optional[list[CampoAdicional]]
    referencia_externa: Optional[str]
    tiempo_espera_sri: Optional[int]
    enviar_whatsapp: Optional[bool]
    whatsapp_telefono: Optional[str]


class _MotivoNDReq(TypedDict):
    razon: str
    valor: NumeroValor


class MotivoNotaDebitoCreate(_MotivoNDReq, total=False):
    tarifa: Optional[NumeroValor]
    impuesto_porcentaje: Optional[str]


class _NotaDebitoReq(TypedDict):
    motivos: list[MotivoNotaDebitoCreate]


class NotaDebitoCreate(_NotaDebitoReq, total=False):
    factura_id: Optional[int]
    clave_acceso_factura: Optional[str]
    numero_factura: Optional[str]
    forma_pago: Optional[str]
    pagos: Optional[list[PagoB2BCreate]]
    establecimiento: Optional[str]
    punto_emision: Optional[str]
    secuencial: Optional[Union[int, str]]
    ambiente: Optional[AmbienteSri]
    observaciones: Optional[str]
    campos_adicionales: Optional[list[CampoAdicional]]
    referencia_externa: Optional[str]
    tiempo_espera_sri: Optional[int]
    enviar_whatsapp: Optional[bool]
    whatsapp_telefono: Optional[str]


class TransportistaGuiaCreate(TypedDict):
    razon_social: str
    tipo_identificacion: str
    identificacion: str
    placa: str


class _BienGuiaReq(TypedDict):
    codigo_interno: str
    descripcion: str
    cantidad: NumeroValor


class BienGuiaCreate(_BienGuiaReq, total=False):
    codigo_adicional: Optional[str]


class _DestinatarioGuiaReq(TypedDict):
    identificacion: str
    razon_social: str
    direccion: str
    motivo_traslado: str
    bienes: list[BienGuiaCreate]


class DestinatarioGuiaCreate(_DestinatarioGuiaReq, total=False):
    doc_aduanero_unico: Optional[str]
    cod_establecimiento_destino: Optional[str]
    ruta: Optional[str]
    cod_doc_sustento: Optional[str]
    num_doc_sustento: Optional[str]
    num_autorizacion_doc_sustento: Optional[str]
    fecha_emision_doc_sustento: Optional[str]
    email: Optional[str]


class _GuiaRemisionReq(TypedDict):
    direccion_partida: str
    transportista: TransportistaGuiaCreate
    fecha_inicio_transporte: str
    fecha_fin_transporte: str
    destinatarios: list[DestinatarioGuiaCreate]


class GuiaRemisionCreate(_GuiaRemisionReq, total=False):
    rise: Optional[str]
    establecimiento: Optional[str]
    punto_emision: Optional[str]
    secuencial: Optional[Union[int, str]]
    ambiente: Optional[AmbienteSri]
    observaciones: Optional[str]
    campos_adicionales: Optional[list[CampoAdicional]]
    referencia_externa: Optional[str]
    tiempo_espera_sri: Optional[int]
    enviar_whatsapp: Optional[bool]
    whatsapp_telefono: Optional[str]


class _SujetoRetenidoReq(TypedDict):
    identificacion: str


class SujetoRetenido(_SujetoRetenidoReq, total=False):
    tipo_identificacion: Optional[str]
    razon_social: Optional[str]
    direccion: Optional[str]
    email: Optional[str]
    telefono: Optional[str]
    tipo_sujeto_retenido: Optional[str]
    parte_relacionada: Optional[str]


class _ImpuestoRetencionReq(TypedDict):
    codigo: str
    codigo_retencion: str
    base_imponible: NumeroValor


class ImpuestoRetencionCreate(_ImpuestoRetencionReq, total=False):
    porcentaje_retener: Optional[NumeroValor]
    valor_retenido: Optional[NumeroValor]


class _DocSustentoRetReq(TypedDict):
    num_doc_sustento: str
    fecha_emision: str
    retenciones: list[ImpuestoRetencionCreate]


class DocSustentoRetencionCreate(_DocSustentoRetReq, total=False):
    cod_sustento: str
    cod_doc_sustento: str
    num_autorizacion_doc_sustento: Optional[str]
    fecha_registro_contable: Optional[str]
    pago_local_exterior: str
    total_sin_impuestos: Optional[NumeroValor]
    importe_total: Optional[NumeroValor]
    impuestos: Optional[list[dict[str, Any]]]
    pagos: Optional[list[PagoB2BCreate]]


class _RetencionReq(TypedDict):
    sujeto_retenido: SujetoRetenido
    periodo_fiscal: str
    docs_sustento: list[DocSustentoRetencionCreate]


class RetencionCreate(_RetencionReq, total=False):
    establecimiento: Optional[str]
    punto_emision: Optional[str]
    secuencial: Optional[Union[int, str]]
    ambiente: Optional[AmbienteSri]
    observaciones: Optional[str]
    campos_adicionales: Optional[list[CampoAdicional]]
    referencia_externa: Optional[str]
    tiempo_espera_sri: Optional[int]
    enviar_whatsapp: Optional[bool]
    whatsapp_telefono: Optional[str]


class _ClienteCreateReq(TypedDict):
    tipo_identificacion: str
    identificacion: str
    razon_social: str


class ClienteCreate(_ClienteCreateReq, total=False):
    direccion: Optional[str]
    telefono: Optional[str]
    email: Optional[str]
    activo: bool


class ClienteUpdate(TypedDict, total=False):
    tipo_identificacion: Optional[str]
    identificacion: Optional[str]
    razon_social: Optional[str]
    direccion: Optional[str]
    telefono: Optional[str]
    email: Optional[str]
    activo: Optional[bool]


class ClienteResponse(TypedDict, total=False):
    id: int
    tenant_id: int
    tipo_identificacion: str
    identificacion: str
    razon_social: str
    direccion: Optional[str]
    telefono: Optional[str]
    email: Optional[str]
    activo: bool
    email_estado: Optional[str]
    email_ultimo_error: Optional[str]
    email_ultimo_error_fecha: Optional[str]
    tiempo_procesamiento_ms: Optional[float]
    duracion_ms: Optional[float]


class _ProductoCreateReq(TypedDict):
    codigo_principal: str
    nombre: str
    precio_unitario: NumeroValor


class ProductoCreate(_ProductoCreateReq, total=False):
    codigo_auxiliar: Optional[str]
    tipo_producto: str
    iva: str
    activo: bool
    categoria_id: Optional[int]
    imagen_url: Optional[str]
    stock_actual: Optional[NumeroValor]
    stock_minimo: Optional[NumeroValor]
    controlar_stock: Optional[bool]
    codigo_barras: Optional[str]
    permite_fraccion: Optional[bool]
    es_compuesto: Optional[bool]


class ProductoUpdate(TypedDict, total=False):
    codigo_principal: Optional[str]
    codigo_auxiliar: Optional[str]
    nombre: Optional[str]
    precio_unitario: Optional[NumeroValor]
    tipo_producto: Optional[str]
    iva: Optional[str]
    activo: Optional[bool]
    categoria_id: Optional[int]
    imagen_url: Optional[str]
    stock_actual: Optional[NumeroValor]
    stock_minimo: Optional[NumeroValor]
    controlar_stock: Optional[bool]
    codigo_barras: Optional[str]
    permite_fraccion: Optional[bool]
    es_compuesto: Optional[bool]


class ProductoResponse(TypedDict, total=False):
    id: int
    tenant_id: int
    codigo_principal: str
    codigo_auxiliar: Optional[str]
    nombre: str
    precio_unitario: str
    tipo_producto: str
    iva: str
    activo: bool
    categoria_id: Optional[int]
    imagen_url: Optional[str]
    stock_actual: Optional[str]
    stock_minimo: Optional[str]
    controlar_stock: Optional[bool]
    codigo_barras: Optional[str]
    permite_fraccion: Optional[bool]
    es_compuesto: Optional[bool]
    tiempo_procesamiento_ms: Optional[float]
    duracion_ms: Optional[float]


class DetalleResponse(TypedDict, total=False):
    id: int
    producto_id: Optional[int]
    codigo_principal: Optional[str]
    descripcion: str
    cantidad: str
    precio_unitario: str
    precio_con_iva: Optional[str]
    subtotal: Optional[str]
    impuesto_valor: str
    descuento: str
    impuesto_codigo: str
    impuesto_porcentaje: str
    precio_total_sin_impuesto: str


class ComprobanteResponse(TypedDict, total=False):
    id: int
    tenant_id: int
    cliente_id: int
    tipo_comprobante: str
    fecha_emision: Optional[str]
    punto_emision: Optional[str]
    establecimiento: Optional[str]
    clave_acceso: Optional[str]
    secuencial: str
    estado: str
    ambiente: int
    subtotal_sin_impuestos: str
    subtotal_0: str
    iva: str
    propina: Optional[str]
    importe_total: str
    referencia_externa: Optional[str]
    impuestos_resumen: list[dict[str, Any]]
    numero_autorizacion: Optional[str]
    fecha_autorizacion: Optional[str]
    mensaje_sri: Optional[str]
    forma_pago: Optional[str]
    pagos: Optional[list[dict[str, Any]]]
    observaciones: Optional[str]
    email_enviado: Optional[bool]
    email_estado: Optional[str]
    email_error_detalle: Optional[str]
    email_destinatario: Optional[str]
    detalles: list[DetalleResponse]
    cliente: Optional[ClienteResponse]
    created_at: str
    tiempo_procesamiento_ms: Optional[float]
    duracion_ms: Optional[float]
    url_ride: Optional[str]
    url_pdf: Optional[str]
    url_xml: Optional[str]
    tiene_xml_autorizado: Optional[bool]
    doc_modificado_id: Optional[int]
    motivo_modificacion: Optional[str]
    doc_modificado_numero: Optional[str]
    doc_modificado_tipo: Optional[str]
    doc_modificado_clave: Optional[str]
    doc_modificado_total: Optional[str]
    doc_modificado_fecha: Optional[str]
    notas_credito_relacionadas: Optional[list[dict[str, Any]]]
    esta_anulada_por_nc: Optional[bool]
    saldo_pendiente: Optional[str]
    total_anulado_nc: Optional[str]
    whatsapp_estado: Optional[str]
    whatsapp_motivo: Optional[str]


class ConsultaValidezResponse(TypedDict, total=False):
    clave_acceso: str
    es_valido: bool
    estado_sri: str
    estado_comprobante: Optional[str]
    numero_autorizacion: Optional[str]
    fecha_autorizacion: Optional[str]
    ambiente: int
    tipo_comprobante: Optional[str]
    tipo_comprobante_nombre: Optional[str]
    emisor_ruc: Optional[str]
    emisor_razon_social: Optional[str]
    registrado_en_sistema: bool
    comprobante_id: Optional[int]
    mensajes_sri: list[dict[str, Any]]
    tiempo_procesamiento_ms: Optional[float]
    duracion_ms: Optional[float]


class ConsultaIdentificacionResponse(TypedDict, total=False):
    identificacion: str
    tipo_identificacion: str
    razon_social: str
    nombre_comercial: Optional[str]
    estado_sri: str
    obligado_contabilidad: Optional[str]
    regimen: Optional[str]
    contribuyente_especial: Optional[str]
    agente_retencion: Optional[str]
    direccion: Optional[str]
    ciudad: Optional[str]
    establecimientos_activos: int
    cobertura_parcial: bool
    fuentes_consultadas: list[str]
    cache_hit: bool
    consultado_en: str


class ReenviarCorreoRequest(TypedDict, total=False):
    email: Optional[str]


class EnviarWhatsAppResponse(TypedDict, total=False):
    """Respuesta 202 de POST /comprobantes/{id}/enviar-whatsapp (API 1.2.0). Sin telefono en claro."""

    exito: bool
    mensaje_id: int
    estado: str
    destinatario_mascara: Optional[str]
    reenvios_restantes: int
    mensaje: str


class CuentaWhatsApp(TypedDict, total=False):
    """Bloque whatsapp de GET /cuenta (API 1.2.0). Sin tokens ni IDs de Meta."""

    disponible: bool
    modo: Optional[str]
    cupo_restante: Optional[int]


class ReenviarCorreoResponse(TypedDict):
    exito: bool
    email: str
    mensaje: str


class EliminarResponse(TypedDict, total=False):
    exito: bool
    mensaje: str
    tiempo_procesamiento_ms: float
    duracion_ms: float


class CuentaResponse(TypedDict, total=False):
    empresa: dict[str, Any]
    suscripcion: dict[str, Any]
    limites: dict[str, Any]
    certificado_digital: dict[str, Any]
    establecimientos: list[dict[str, Any]]
    whatsapp: CuentaWhatsApp


class CatalogosResponse(TypedDict, total=False):
    tipos_identificacion: list[dict[str, str]]
    formas_pago: list[dict[str, str]]
    porcentajes_iva: list[dict[str, str]]
    tipos_comprobante: list[dict[str, str]]
    sustentos_tributarios: list[dict[str, str]]
    tipos_documento_sustento: list[dict[str, str]]
    tiempo_procesamiento_ms: float
    duracion_ms: float


class CatalogosRetencionesResponse(TypedDict, total=False):
    impuesto_renta: list[dict[str, Any]]
    impuesto_iva: list[dict[str, Any]]
    sustentos_tributarios: list[dict[str, str]]
    tipos_documento_sustento: list[dict[str, str]]
    tiempo_procesamiento_ms: float
    duracion_ms: float
