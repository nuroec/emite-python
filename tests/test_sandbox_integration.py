"""Prueba opcional contra Sandbox real (se omite automaticamente si no hay API Key)."""

from __future__ import annotations

import os

import pytest

from emite_ec import EmiteClient

SANDBOX_API_KEY = os.getenv("EMITE_SANDBOX_API_KEY", "").strip()


@pytest.mark.skipif(
    not SANDBOX_API_KEY,
    reason="Define EMITE_SANDBOX_API_KEY para ejecutar pruebas reales contra Sandbox SRI.",
)
def test_sandbox_lectura_cuenta_y_catalogos() -> None:
    """Consulta no destructiva en Sandbox B2B cuando existe EMITE_SANDBOX_API_KEY."""
    base_url = os.getenv("EMITE_BASE_URL", "https://api.emite.ec/api/v1/b2b")
    with EmiteClient(api_key=SANDBOX_API_KEY, ambiente=1, base_url=base_url) as cliente:
        cuenta = cliente.cuenta.obtener()
        catalogos = cliente.catalogos.obtener()
        assert isinstance(cuenta, dict)
        assert isinstance(catalogos, dict)
