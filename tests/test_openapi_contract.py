"""Pruebas anti-drift entre el contrato OpenAPI B2B real y el SDK emite-ec."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, get_args

from emite_ec import AsyncEmiteClient, EmiteClient
from emite_ec.models import FormatoRide

SDK_ROOT = Path(__file__).resolve().parent.parent
SNAPSHOT_PATH = SDK_ROOT / "openapi" / "openapi-b2b.snapshot.json"
REPO_OPENAPI_PATH = SDK_ROOT.parent.parent / "web" / "public" / "openapi.json"


def _cargar_openapi() -> dict[str, Any]:
    return json.loads(SNAPSHOT_PATH.read_text(encoding="utf-8"))


def test_snapshot_sincronizado_con_web_public_openapi() -> None:
    """Verifica que el snapshot del SDK sea semanticamente identico a web/public/openapi.json (anti-drift)."""
    assert SNAPSHOT_PATH.is_file(), f"Falta snapshot OpenAPI en {SNAPSHOT_PATH}"
    if REPO_OPENAPI_PATH.is_file():
        assert json.loads(SNAPSHOT_PATH.read_text(encoding="utf-8")) == json.loads(
            REPO_OPENAPI_PATH.read_text(encoding="utf-8")
        ), (
            "El snapshot OpenAPI del SDK Python esta desactualizado respecto a "
            "web/public/openapi.json. Ejecuta: python scripts/sync_openapi.py"
        )


def test_metadatos_y_seguridad_openapi() -> None:
    """Confirma server base y esquema de autenticacion X-API-Key del contrato real."""
    spec = _cargar_openapi()
    servers = spec.get("servers", [])
    assert servers and servers[0]["url"] == "https://api.emite.ec"

    security_schemes = spec["components"]["securitySchemes"]
    api_key_scheme = security_schemes["ApiKeyAuth"]
    assert api_key_scheme["type"] == "apiKey"
    assert api_key_scheme["in"] == "header"
    assert api_key_scheme["name"] == "X-API-Key"


def test_cobertura_completa_23_paths_y_30_operaciones() -> None:
    """Garantiza cobertura 1:1 de los 23 paths (30 operaciones HTTP) en Sync y Async."""
    spec = _cargar_openapi()
    paths: dict[str, dict[str, Any]] = spec["paths"]

    assert len(paths) == 23
    total_ops = sum(
        1
        for methods in paths.values()
        for m in methods.keys()
        if m.lower() in {"get", "post", "put", "delete", "patch"}
    )
    assert total_ops == 30

    mapa_esperado: dict[tuple[str, str], str] = {
        ("POST", "/api/v1/b2b/comprobantes/factura"): "facturas.emitir",
        ("POST", "/api/v1/b2b/comprobantes/nota-credito"): "notas_credito.emitir",
        ("POST", "/api/v1/b2b/comprobantes/nota-debito"): "notas_debito.emitir",
        ("POST", "/api/v1/b2b/comprobantes/retencion"): "retenciones.emitir",
        ("POST", "/api/v1/b2b/comprobantes/liquidacion-compra"): "liquidaciones.emitir",
        ("POST", "/api/v1/b2b/comprobantes/guia-remision"): "guias_remision.emitir",
        ("GET", "/api/v1/b2b/comprobantes"): "comprobantes.listar",
        ("GET", "/api/v1/b2b/comprobantes/{id}"): "comprobantes.obtener",
        ("DELETE", "/api/v1/b2b/comprobantes/{id}"): "comprobantes.eliminar",
        (
            "GET",
            "/api/v1/b2b/comprobantes/consultar/{clave_acceso}",
        ): "comprobantes.consultar_validez",
        ("GET", "/api/v1/b2b/comprobantes/{id}/xml"): "comprobantes.descargar_xml",
        ("GET", "/api/v1/b2b/comprobantes/{id}/ride"): "comprobantes.descargar_ride",
        ("GET", "/api/v1/b2b/comprobantes/{id}/pdf"): "comprobantes.descargar_pdf",
        (
            "POST",
            "/api/v1/b2b/comprobantes/{id}/reenviar-correo",
        ): "comprobantes.reenviar_correo",
        (
            "POST",
            "/api/v1/b2b/comprobantes/{id}/enviar-whatsapp",
        ): "comprobantes.enviar_whatsapp",
        ("POST", "/api/v1/b2b/clientes"): "clientes.crear",
        ("GET", "/api/v1/b2b/clientes"): "clientes.listar",
        ("GET", "/api/v1/b2b/clientes/{id}"): "clientes.obtener",
        ("PUT", "/api/v1/b2b/clientes/{id}"): "clientes.actualizar",
        ("DELETE", "/api/v1/b2b/clientes/{id}"): "clientes.eliminar",
        ("POST", "/api/v1/b2b/productos"): "productos.crear",
        ("GET", "/api/v1/b2b/productos"): "productos.listar",
        ("GET", "/api/v1/b2b/productos/{id}"): "productos.obtener",
        ("PUT", "/api/v1/b2b/productos/{id}"): "productos.actualizar",
        ("DELETE", "/api/v1/b2b/productos/{id}"): "productos.eliminar",
        ("GET", "/api/v1/b2b/catalogos"): "catalogos.obtener",
        ("GET", "/api/v1/b2b/catalogos/retenciones"): "catalogos.obtener_retenciones",
        ("GET", "/api/v1/b2b/cuenta"): "cuenta.obtener",
        (
            "GET",
            "/api/v1/b2b/suscripcion/estado",
        ): "cuenta.obtener_estado_suscripcion",
        (
            "GET",
            "/api/v1/b2b/consultas/identificacion/{numero}",
        ): "consultas.identificacion",
    }

    operaciones_spec = {
        (method.upper(), path)
        for path, methods in paths.items()
        for method in methods
        if method.lower() in {"get", "post", "put", "delete", "patch"}
    }
    assert operaciones_spec == set(mapa_esperado.keys())

    sync_client = EmiteClient(api_key="emite_live_test_key")
    async_client = AsyncEmiteClient(api_key="emite_live_test_key")
    try:
        for ruta_attr in mapa_esperado.values():
            recurso_nombre, metodo_nombre = ruta_attr.split(".")
            assert callable(getattr(getattr(sync_client, recurso_nombre), metodo_nombre))
            assert callable(getattr(getattr(async_client, recurso_nombre), metodo_nombre))
    finally:
        sync_client.close()


def test_formatos_ride_y_esquema_error_openapi() -> None:
    """Comprueba que los formatos de RIDE y esquema ErrorB2BResponse coincidan con OpenAPI."""
    spec = _cargar_openapi()
    ride_op = spec["paths"]["/api/v1/b2b/comprobantes/{id}/ride"]["get"]
    formato_param = next(p for p in ride_op["parameters"] if p["name"] == "formato")
    assert set(get_args(FormatoRide)) == set(formato_param["schema"]["enum"])
    assert formato_param["schema"]["default"] == "a4"

    error_props = set(spec["components"]["schemas"]["ErrorB2BResponse"]["properties"].keys())
    assert {"detail", "error_code", "request_id"}.issubset(error_props)
