"""Pruebas de utilidades locales SRI Ecuador (Modulo 11, RUC/Cedula y ROUND_HALF_UP)."""

from __future__ import annotations

from decimal import Decimal

import pytest

from emite_ec.sri import (
    calcular_digito_verificador_modulo11,
    parsear_clave_acceso,
    redondear_sri,
    validar_clave_acceso,
    validar_identificacion_ecuador,
)


def _construir_clave(base48: str) -> str:
    return f"{base48}{calcular_digito_verificador_modulo11(base48)}"


def test_modulo11_clave_acceso_y_casos_borde_10_y_11() -> None:
    """Verifica calculo Modulo 11 incluyendo conversion 11->0 y 10->1 y parsing."""
    base_estandar = "101220260117932128600012001001000000101123456781"
    clave_valida = _construir_clave(base_estandar)
    assert len(clave_valida) == 49
    assert validar_clave_acceso(clave_valida) is True

    # Buscar bases de 48 digitos que produzcan residuo 0 (dv=0 -> 11->0) y residuo 1 (dv=1 -> 10->1)
    base_residuo_0 = next(
        f"1012202601179321286000120010010000001{i:02d}123456781"
        for i in range(100)
        if sum(
            int(ch) * (2 + (idx % 6))
            for idx, ch in enumerate(reversed(f"1012202601179321286000120010010000001{i:02d}123456781"))
        )
        % 11
        == 0
    )
    assert calcular_digito_verificador_modulo11(base_residuo_0) == 0

    base_residuo_1 = next(
        f"1012202601179321286000120010010000001{i:02d}123456781"
        for i in range(100)
        if sum(
            int(ch) * (2 + (idx % 6))
            for idx, ch in enumerate(reversed(f"1012202601179321286000120010010000001{i:02d}123456781"))
        )
        % 11
        == 1
    )
    assert calcular_digito_verificador_modulo11(base_residuo_1) == 1

    # Alterar ultimo digito invalida la clave
    ultimo_alt = "0" if clave_valida[-1] != "0" else "1"
    assert validar_clave_acceso(clave_valida[:-1] + ultimo_alt) is False
    assert validar_clave_acceso("123") is False
    assert validar_clave_acceso("99992026" + base_estandar[8:] + clave_valida[-1]) is False

    parseada = parsear_clave_acceso(clave_valida)
    assert parseada.valida is True
    assert parseada.fecha_emision == "2026-12-10"
    assert parseada.tipo_comprobante == "01"
    assert parseada.tipo_comprobante_nombre == "Factura"
    assert parseada.ruc_emisor == "1793212860001"
    assert parseada.ambiente == 2
    assert parseada.ambiente_nombre == "PRODUCCION"
    assert parseada.serie == "001-001"
    assert parseada.numero_comprobante == "001-001-000000101"


def test_validar_identificacion_ecuador_incluye_nuro_sas() -> None:
    """Confirma que RUC S.A.S. real 1793212860001 es valido y mantiene checks estrictos."""
    nuro = validar_identificacion_ecuador("1793212860001")
    assert nuro.valida is True
    assert nuro.tipo == "RUC_PRIVADA"
    assert nuro.validacion_local is True
    assert nuro.modulo11_legado_valido is False

    # RUC sociedad privada clasico que cumple Modulo 11 legado (1790016919001: Banco Pichincha)
    privada_clasica = validar_identificacion_ecuador("1790016919001")
    assert privada_clasica.valida is True
    assert privada_clasica.tipo == "RUC_PRIVADA"
    assert privada_clasica.modulo11_legado_valido is True

    # RUC sector publico valido (tercer digito 6)
    publico = validar_identificacion_ecuador("1760001550001")
    assert publico.valida is True
    assert publico.tipo == "RUC_PUBLICO"

    # Cedula ecuatoriana valida (1710034065) y RUC natural (1710034065001)
    cedula = validar_identificacion_ecuador("1710034065")
    assert cedula.valida is True
    assert cedula.tipo == "CEDULA"

    ruc_natural = validar_identificacion_ecuador("1710034065001")
    assert ruc_natural.valida is True
    assert ruc_natural.tipo == "RUC_NATURAL"

    # Consumidor final
    cf = validar_identificacion_ecuador("9999999999999")
    assert cf.valida is True
    assert cf.tipo == "CONSUMIDOR_FINAL"

    # Rechazos reales
    assert validar_identificacion_ecuador("9993212860001").valida is False  # provincia 99
    assert validar_identificacion_ecuador("1793212860000").valida is False  # est 000
    assert validar_identificacion_ecuador("1760001550000").valida is False  # est 0000
    assert validar_identificacion_ecuador("1111111111").valida is False  # todos iguales
    assert validar_identificacion_ecuador("1710034069").valida is False  # cedula DV malo
    assert validar_identificacion_ecuador("12345ABC").valida is False  # longitud/caracteres


def test_redondear_sri_half_up_decimal() -> None:
    """Valida ROUND_HALF_UP exacto con Decimal a 2 y 6 decimales."""
    assert redondear_sri("1.005", 2) == Decimal("1.01")
    assert redondear_sri("1.015", 2) == Decimal("1.02")
    assert redondear_sri("12.3456785", 6) == Decimal("12.345679")
    assert redondear_sri("-0.0001", 2) == Decimal("0.00")

    with pytest.raises(ValueError):
        redondear_sri("NaN", 2)
