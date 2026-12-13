"""Pruebas de emision de los 6 comprobantes SRI y endpoints auxiliares (sync y async)."""

from __future__ import annotations

import json
from typing import Any

import httpx
import pytest

from emite_ec import AsyncEmiteClient, EmiteClient


def _respuesta_comprobante(tipo: str, comp_id: int = 101) -> dict[str, Any]:
    return {
        "id": comp_id,
        "tipo_comprobante": tipo,
        "clave_acceso": "1012202601179321286000110010010000001011234567811",
        "numero_comprobante": "001-001-000000101",
        "estado": "AUTORIZADA",
        "ambiente": 1,
        "total": "115.00",
    }


@pytest.mark.parametrize(
    ("recurso", "endpoint_esperado", "tipo_doc", "payload"),
    [
        (
            "facturas",
            "/api/v1/b2b/comprobantes/factura",
            "01",
            {
                "cliente": {
                    "identificacion": "1793212860001",
                    "razon_social": "NURO S.A.S.",
                    "email": "facturas@nuro.ec",
                },
                "detalles": [
                    {
                        "codigo_principal": "SERV-01",
                        "descripcion": "Suscripcion SaaS mensual",
                        "cantidad": 1,
                        "precio_con_iva": "115.00",
                        "impuesto_porcentaje": "15",
                    }
                ],
                "forma_pago": "20",
                "tiempo_espera_sri": 10,
                "referencia_externa": "ORD-2026-001",
            },
        ),
        (
            "liquidaciones",
            "/api/v1/b2b/comprobantes/liquidacion-compra",
            "03",
            {
                "proveedor": {
                    "identificacion": "1710034065",
                    "tipo_identificacion": "05",
                    "razon_social": "Proveedor Rural",
                },
                "detalles": [
                    {
                        "descripcion": "Compra agricola directa",
                        "cantidad": 2,
                        "precio": "25.00",
                        "impuesto_porcentaje": "0",
                    }
                ],
            },
        ),
        (
            "notas_credito",
            "/api/v1/b2b/comprobantes/nota-credito",
            "04",
            {
                "comprobante_modificado_id": 101,
                "motivo": "Devolucion parcial de servicio",
                "detalles": [
                    {
                        "descripcion": "Ajuste servicio",
                        "cantidad": 1,
                        "precio": "10.00",
                        "impuesto_porcentaje": "15",
                    }
                ],
            },
        ),
        (
            "notas_debito",
            "/api/v1/b2b/comprobantes/nota-debito",
            "05",
            {
                "comprobante_modificado_id": 101,
                "motivos": [{"razon": "Intereses por mora", "valor": "5.00"}],
                "impuesto_porcentaje": "15",
            },
        ),
        (
            "guias_remision",
            "/api/v1/b2b/comprobantes/guia-remision",
            "06",
            {
                "fecha_inicio_transporte": "2026-12-10",
                "fecha_fin_transporte": "2026-12-11",
                "dir_partida": "Av. Amazonas N34-120, Quito",
                "transportista": {
                    "identificacion": "1793212860001",
                    "razon_social": "TransNuro S.A.S.",
                    "placa": "PBA1234",
                },
                "destinatarios": [
                    {
                        "identificacion": "0990011223001",
                        "razon_social": "Bodega Guayaquil",
                        "dir_destinatario": "Av. 9 de Octubre 100",
                        "motivo_traslado": "Venta",
                        "detalles": [{"descripcion": "Cajas de producto", "cantidad": 5}],
                    }
                ],
            },
        ),
        (
            "retenciones",
            "/api/v1/b2b/comprobantes/retencion",
            "07",
            {
                "sujeto_retenido": {
                    "identificacion": "1793212860001",
                    "tipo_identificacion": "04",
                    "razon_social": "NURO S.A.S.",
                },
                "periodo_fiscal": "12/2026",
                "detalles": [
                    {
                        "codigo_impuesto": "1",
                        "codigo_retencion": "312",
                        "base_imponible": "100.00",
                        "porcentaje_retener": "1.75",
                    }
                ],
            },
        ),
    ],
)
def test_emitir_seis_comprobantes_sync_con_auto_idempotencia(
    recurso: str,
    endpoint_esperado: str,
    tipo_doc: str,
    payload: dict[str, Any],
) -> None:
    """Verifica headers X-API-Key, Idempotency-Key automatica y ambiente por defecto."""
    capturado: dict[str, Any] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        capturado["method"] = request.method
        capturado["path"] = request.url.path
        capturado["headers"] = dict(request.headers)
        capturado["body"] = json.loads(request.content.decode("utf-8"))
        return httpx.Response(
            200,
            json=_respuesta_comprobante(tipo_doc),
            headers={
                "X-Request-ID": "req-emite-01",
                "X-RateLimit-Limit": "60",
                "X-RateLimit-Remaining": "59",
                "X-RateLimit-Reset": "45",
            },
        )

    transport = httpx.MockTransport(handler)
    with EmiteClient(api_key="emite_test_secret", ambiente=1, transport=transport) as cliente:
        recurso_obj = getattr(cliente, recurso)
        resp_meta = recurso_obj.emitir(payload, con_respuesta=True)

    assert capturado["method"] == "POST"
    assert capturado["path"] == endpoint_esperado
    assert capturado["headers"]["x-api-key"] == "emite_test_secret"
    assert len(capturado["headers"]["idempotency-key"]) >= 32
    assert capturado["body"]["ambiente"] == 1
    assert resp_meta.data["tipo_comprobante"] == tipo_doc
    assert resp_meta.request_id == "req-emite-01"
    assert resp_meta.rate_limit is not None
    assert resp_meta.rate_limit.limit == 60
    assert resp_meta.rate_limit.remaining == 59
    assert cliente.last_request_id == "req-emite-01"


def test_idempotency_key_manual_y_descarga_xml_ride_y_crud() -> None:
    """Cubre idempotencia explicita, descargas binarias XML/RIDE y recursos B2B restantes."""
    llamadas: list[tuple[str, str, dict[str, str]]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        llamadas.append((request.method, str(request.url), dict(request.headers)))
        path = request.url.path
        if path == "/api/v1/b2b/comprobantes/factura":
            return httpx.Response(200, json=_respuesta_comprobante("01"))
        if path == "/api/v1/b2b/comprobantes":
            return httpx.Response(200, json=[_respuesta_comprobante("01")])
        if path == "/api/v1/b2b/comprobantes/101/xml":
            return httpx.Response(
                200,
                text="<factura id='comprobante'><infoTributaria /></factura>",
                headers={"content-type": "application/xml"},
            )
        if path == "/api/v1/b2b/comprobantes/101/ride":
            return httpx.Response(
                200,
                content=b"%PDF-1.4\n%RIDE-80MM",
                headers={"content-type": "application/pdf"},
            )
        if path == "/api/v1/b2b/comprobantes/101/pdf":
            return httpx.Response(
                200,
                content=b"%PDF-1.4\n%PDF-A4",
                headers={"content-type": "application/pdf"},
            )
        if path == "/api/v1/b2b/comprobantes/101/reenviar-correo":
            return httpx.Response(200, json={"enviado": True, "email": "cliente@empresa.ec"})
        if path.startswith("/api/v1/b2b/comprobantes/consultar/"):
            return httpx.Response(200, json={"estado": "AUTORIZADA", "autorizado_sri": True})
        if path == "/api/v1/b2b/clientes" and request.method == "POST":
            return httpx.Response(201, json={"id": 10, "identificacion": "1793212860001"})
        if path == "/api/v1/b2b/clientes/10" and request.method == "PUT":
            return httpx.Response(200, json={"id": 10, "razon_social": "NURO S.A.S. Editada"})
        if path == "/api/v1/b2b/productos" and request.method == "GET":
            return httpx.Response(200, json=[{"id": 5, "codigo": "P-01"}])
        if path == "/api/v1/b2b/catalogos":
            return httpx.Response(200, json={"formas_pago": [], "tarifas_iva": []})
        if path == "/api/v1/b2b/catalogos/retenciones":
            return httpx.Response(200, json={"retenciones": []})
        if path == "/api/v1/b2b/cuenta":
            return httpx.Response(200, json={"plan": "Ilimitado", "documentos_mes": 120})
        if path == "/api/v1/b2b/suscripcion/estado":
            return httpx.Response(200, json={"plan": "Ilimitado", "estado": "ACTIVA"})
        if path == "/api/v1/b2b/consultas/identificacion/1793212860001":
            return httpx.Response(
                200,
                json={
                    "identificacion": "1793212860001",
                    "tipo_identificacion": "04",
                    "razon_social": "NURO S.A.S.",
                    "estado_sri": "ACTIVO",
                    "cobertura_parcial": False,
                    "fuentes_consultadas": ["SRI", "SUPERCIAS"],
                },
            )
        if path == "/api/v1/b2b/comprobantes/101" and request.method == "DELETE":
            return httpx.Response(200, json={"eliminado": True, "mensaje": "Anulado"})
        return httpx.Response(404, json={"detail": "No encontrado"})

    transport = httpx.MockTransport(handler)
    with EmiteClient(api_key="emite_live_abc", transport=transport) as cliente:
        res_factura = cliente.facturas.emitir(
            {
                "cliente": {"identificacion": "1793212860001"},
                "detalles": [{"descripcion": "Servicio", "cantidad": 1, "precio": "10.00"}],
            },
            idempotency_key="mi-clave-unica-001",
        )
        assert res_factura["id"] == 101
        assert llamadas[0][2]["idempotency-key"] == "mi-clave-unica-001"

        lista = cliente.comprobantes.listar(skip=0, limit=10)
        assert len(lista) == 1
        assert "skip=0" in llamadas[1][1] and "limit=10" in llamadas[1][1]

        xml = cliente.comprobantes.descargar_xml(101)
        assert "<factura" in xml
        assert "application/xml" in llamadas[2][2]["accept"]

        ride = cliente.comprobantes.descargar_ride(101, formato="80mm")
        assert ride.startswith(b"%PDF-1.4")
        assert "formato=80mm" in llamadas[3][1]
        assert llamadas[3][2]["accept"] == "application/pdf"

        pdf = cliente.comprobantes.descargar_pdf(101, formato="a4")
        assert pdf == b"%PDF-1.4\n%PDF-A4"

        reenvio = cliente.comprobantes.reenviar_correo(101, {"email": "otro@empresa.ec"})
        assert reenvio["enviado"] is True

        validez = cliente.comprobantes.consultar_validez(
            "1012202601179321286000110010010000001011234567811",
            consultar_sri_en_vivo=True,
        )
        assert validez["autorizado_sri"] is True

        cli = cliente.clientes.crear({"identificacion": "1793212860001"})
        assert cli["id"] == 10
        cli_upd = cliente.clientes.actualizar(10, {"razon_social": "NURO S.A.S. Editada"})
        assert cli_upd["razon_social"] == "NURO S.A.S. Editada"

        prods = cliente.productos.listar()
        assert len(prods) == 1
        assert cliente.catalogos.obtener() == {"formas_pago": [], "tarifas_iva": []}
        assert cliente.catalogos.obtener_retenciones() == {"retenciones": []}
        assert cliente.cuenta.obtener()["plan"] == "Ilimitado"
        assert cliente.cuenta.obtener_estado_suscripcion()["estado"] == "ACTIVA"
        assert cliente.comprobantes.anular(101)["eliminado"] is True

        consulta = cliente.consultas.identificacion("1793212860001")
        assert consulta["identificacion"] == "1793212860001"
        assert consulta["cobertura_parcial"] is False


@pytest.mark.asyncio
async def test_async_client_emite_y_descarga() -> None:
    """Valida AsyncEmiteClient con httpx.MockTransport asincrono."""

    async def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/api/v1/b2b/comprobantes/factura":
            return httpx.Response(
                200,
                json=_respuesta_comprobante("01", comp_id=202),
                headers={"X-Request-ID": "req-async-1"},
            )
        if request.url.path == "/api/v1/b2b/comprobantes/202/ride":
            return httpx.Response(200, content=b"%PDF-ASYNC-58MM")
        if request.url.path == "/api/v1/b2b/consultas/identificacion/1710034065":
            return httpx.Response(
                200,
                json={
                    "identificacion": "1710034065",
                    "tipo_identificacion": "05",
                    "razon_social": "JUAN PEREZ",
                    "estado_sri": "ACTIVO",
                    "cobertura_parcial": True,
                    "fuentes_consultadas": ["SRI"],
                },
            )
        return httpx.Response(404, json={"detail": "Not found"})

    transport = httpx.MockTransport(handler)
    async with AsyncEmiteClient(api_key="emite_async_key", ambiente=1, transport=transport) as cli:
        comp = await cli.facturas.emitir(
            {
                "cliente": {"identificacion": "1793212860001"},
                "detalles": [{"descripcion": "Plan Pro", "cantidad": 1, "precio": "20.00"}],
            }
        )
        pdf = await cli.comprobantes.descargar_ride(comp["id"], formato="58mm")
        consulta_async = await cli.consultas.identificacion("1710034065")
        assert comp["id"] == 202
        assert pdf == b"%PDF-ASYNC-58MM"
        assert consulta_async["cobertura_parcial"] is True
        assert cli.last_request_id == "req-async-1"


def _handler_enviar_whatsapp(llamadas: list[tuple[str, str, bytes]]) -> Any:
    def handler(request: httpx.Request) -> httpx.Response:
        llamadas.append((request.method, request.url.path, request.content))
        if request.url.path == "/api/v1/b2b/comprobantes/101/enviar-whatsapp":
            return httpx.Response(
                202,
                json={
                    "exito": True,
                    "mensaje_id": 1287,
                    "estado": "EN_COLA",
                    "destinatario_mascara": "+5939****4567",
                    "reenvios_restantes": 1,
                    "mensaje": "Aviso por WhatsApp encolado para envio.",
                },
            )
        if request.url.path == "/api/v1/b2b/comprobantes/102/enviar-whatsapp":
            return httpx.Response(
                409,
                json={
                    "detail": "Se alcanzo el maximo de reenvios.",
                    "error_code": "LIMITE_REENVIOS",
                },
            )
        return httpx.Response(404, json={"detail": "Not found"})

    return handler


def test_r2_enviar_whatsapp_sync_202_y_409() -> None:
    """R2 1.2.0: enviar_whatsapp hace POST sin cuerpo, acepta 202 y propaga 409 con error_code."""
    from emite_ec import EmiteError

    llamadas: list[tuple[str, str, bytes]] = []
    transport = httpx.MockTransport(_handler_enviar_whatsapp(llamadas))
    with EmiteClient(api_key="emite_live_abc", transport=transport) as cliente:
        res = cliente.comprobantes.enviar_whatsapp(101)
        assert res["estado"] == "EN_COLA"
        assert res["destinatario_mascara"] == "+5939****4567"
        assert res["reenvios_restantes"] == 1
        assert llamadas[0][0] == "POST"
        assert llamadas[0][2] == b""

        with pytest.raises(EmiteError) as exc:
            cliente.comprobantes.enviar_whatsapp(102)
        assert exc.value.error_code == "LIMITE_REENVIOS"
        assert exc.value.status == 409
        # Sin Idempotency-Key el POST no se reintenta: un solo intento por llamada.
        assert len(llamadas) == 2


@pytest.mark.asyncio
async def test_r2_enviar_whatsapp_async_202() -> None:
    """R2 1.2.0: paridad async de enviar_whatsapp."""
    llamadas: list[tuple[str, str, bytes]] = []
    transport = httpx.MockTransport(_handler_enviar_whatsapp(llamadas))
    async with AsyncEmiteClient(api_key="emite_live_abc", transport=transport) as cli:
        res = await cli.comprobantes.enviar_whatsapp(101)
        assert res["mensaje_id"] == 1287
        assert llamadas == [("POST", "/api/v1/b2b/comprobantes/101/enviar-whatsapp", b"")]
