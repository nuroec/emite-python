"""Utilidades locales puras para Ecuador SRI (Modulo 11, identificaciones y redondeo HALF_UP)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from typing import Literal, Optional, Union

NOMBRES_COMPROBANTE: dict[str, str] = {
    "01": "Factura",
    "03": "Liquidacion de Compra",
    "04": "Nota de Credito",
    "05": "Nota de Debito",
    "06": "Guia de Remision",
    "07": "Comprobante de Retencion",
}

TipoIdentificacionEcuador = Literal[
    "CEDULA",
    "RUC_NATURAL",
    "RUC_PRIVADA",
    "RUC_PUBLICO",
    "CONSUMIDOR_FINAL",
    "DESCONOCIDA",
]


@dataclass(frozen=True)
class ClaveAccesoParseada:
    """Componentes decodificados de una clave de acceso SRI de 49 digitos."""

    clave_acceso: str
    valida: bool
    fecha_emision: str
    fecha_emision_raw: str
    tipo_comprobante: str
    tipo_comprobante_nombre: str
    ruc_emisor: str
    ambiente: Literal[1, 2]
    ambiente_nombre: Literal["PRUEBAS", "PRODUCCION"]
    establecimiento: str
    punto_emision: str
    serie: str
    secuencial: str
    numero_comprobante: str
    codigo_numerico: str
    tipo_emision: str
    digito_verificador: int


@dataclass(frozen=True)
class ValidacionIdentificacionResult:
    """Resultado de validacion estructural y de digito verificador local."""

    valida: bool
    tipo: TipoIdentificacionEcuador
    motivo: Optional[str] = None
    modulo11_legado_valido: Optional[bool] = None
    validacion_local: bool = True


def _es_provincia_ecuador(provincia_str: str) -> bool:
    prov = int(provincia_str)
    return (1 <= prov <= 24) or prov == 30


def _todos_digitos_iguales(valor: str) -> bool:
    return len(valor) > 0 and len(set(valor)) == 1


def _es_fecha_calendario_valida(ddmmyyyy: str) -> bool:
    try:
        dia = int(ddmmyyyy[0:2])
        mes = int(ddmmyyyy[2:4])
        anio = int(ddmmyyyy[4:8])
        if anio < 1900:
            return False
        datetime(anio, mes, dia, tzinfo=timezone.utc)
        return True
    except ValueError:
        return False


def calcular_digito_verificador_modulo11(clave_base48: str) -> int:
    """Calcula el digito verificador Modulo 11 oficial del SRI sobre 48 digitos."""
    limpia = str(clave_base48 or "").strip()
    if len(limpia) != 48 or not limpia.isdigit():
        raise ValueError("La base de clave de acceso debe contener exactamente 48 digitos numericos.")

    factor = 2
    suma = 0
    for ch in reversed(limpia):
        suma += int(ch) * factor
        factor = 2 if factor == 7 else factor + 1

    residuo = suma % 11
    dv = 11 - residuo
    if dv == 11:
        return 0
    if dv == 10:
        return 1
    return dv


def validar_clave_acceso(clave: str) -> bool:
    """Valida localmente longitud (49 digitos), fecha calendario, ambiente y Modulo 11."""
    limpia = str(clave or "").strip()
    if len(limpia) != 49 or not limpia.isdigit():
        return False
    if not _es_fecha_calendario_valida(limpia[0:8]):
        return False
    if limpia[23] not in ("1", "2"):
        return False
    esperado = calcular_digito_verificador_modulo11(limpia[:48])
    return esperado == int(limpia[48])


def parsear_clave_acceso(clave: str) -> ClaveAccesoParseada:
    """Decodifica los segmentos estructurales de una clave de acceso SRI de 49 digitos."""
    limpia = str(clave or "").strip()
    if len(limpia) != 49 or not limpia.isdigit():
        raise ValueError("La clave de acceso debe tener exactamente 49 digitos numericos.")

    fecha_raw = limpia[0:8]
    if not _es_fecha_calendario_valida(fecha_raw):
        raise ValueError("La fecha codificada en la clave de acceso no es una fecha calendario valida.")

    ambiente_raw = limpia[23]
    if ambiente_raw not in ("1", "2"):
        raise ValueError(f"Ambiente SRI invalido en clave de acceso: '{ambiente_raw}'.")

    ambiente: Literal[1, 2] = 2 if ambiente_raw == "2" else 1
    ambiente_nombre: Literal["PRUEBAS", "PRODUCCION"] = "PRODUCCION" if ambiente == 2 else "PRUEBAS"
    dia, mes, anio = fecha_raw[0:2], fecha_raw[2:4], fecha_raw[4:8]
    tipo_comprobante = limpia[8:10]
    establecimiento = limpia[24:27]
    punto_emision = limpia[27:30]
    secuencial = limpia[30:39]

    return ClaveAccesoParseada(
        clave_acceso=limpia,
        valida=validar_clave_acceso(limpia),
        fecha_emision=f"{anio}-{mes}-{dia}",
        fecha_emision_raw=fecha_raw,
        tipo_comprobante=tipo_comprobante,
        tipo_comprobante_nombre=NOMBRES_COMPROBANTE.get(tipo_comprobante, "Comprobante Electronico"),
        ruc_emisor=limpia[10:23],
        ambiente=ambiente,
        ambiente_nombre=ambiente_nombre,
        establecimiento=establecimiento,
        punto_emision=punto_emision,
        serie=f"{establecimiento}-{punto_emision}",
        secuencial=secuencial,
        numero_comprobante=f"{establecimiento}-{punto_emision}-{secuencial}",
        codigo_numerico=limpia[39:47],
        tipo_emision=limpia[47],
        digito_verificador=int(limpia[48]),
    )


def _validar_cedula_modulo10(cedula: str) -> bool:
    tercer_digito = int(cedula[2])
    if tercer_digito < 0 or tercer_digito > 5:
        return False
    coeficientes = (2, 1, 2, 1, 2, 1, 2, 1, 2)
    suma = 0
    for i in range(9):
        prod = int(cedula[i]) * coeficientes[i]
        suma += prod - 9 if prod >= 10 else prod
    verificador = (10 - (suma % 10)) % 10
    return verificador == int(cedula[9])


def _validar_modulo11_clasico(digitos: str, coeficientes: tuple[int, ...], indice_verificador: int) -> bool:
    suma = sum(int(digitos[i]) * coeficientes[i] for i in range(len(coeficientes)))
    residuo = suma % 11
    esperado = 0 if residuo == 0 else 11 - residuo
    if esperado >= 10:
        return False
    return esperado == int(digitos[indice_verificador])


def validar_identificacion_ecuador(identificacion: str) -> ValidacionIdentificacionResult:
    """Valida localmente cedula, RUC natural, RUC sociedad privada/publica y Consumidor Final.

    Para ``RUC_PRIVADA`` (tercer digito ``9``) y ``RUC_PUBLICO`` (tercer digito ``6``) aplica
    validacion estructural estricta (13 digitos, provincia 01-24 o 30, establecimiento distinto
    de 000/0000) devolviendo ``valida=True`` tambien para RUCs modernos S.A.S. (ej. ``1793212860001``)
    e informando adicionalmente ``modulo11_legado_valido``.
    """
    limpia = str(identificacion or "").strip()

    if limpia == "9999999999999":
        return ValidacionIdentificacionResult(valida=True, tipo="CONSUMIDOR_FINAL")

    if not limpia.isdigit() or len(limpia) not in (10, 13):
        return ValidacionIdentificacionResult(
            valida=False,
            tipo="DESCONOCIDA",
            motivo="La identificacion debe tener 10 digitos (cedula) o 13 digitos (RUC).",
        )

    tipo_base: TipoIdentificacionEcuador = "CEDULA" if len(limpia) == 10 else "RUC_NATURAL"

    if _todos_digitos_iguales(limpia):
        return ValidacionIdentificacionResult(
            valida=False,
            tipo=tipo_base,
            motivo="La identificacion no puede tener todos los digitos iguales.",
        )

    if not _es_provincia_ecuador(limpia[:2]):
        return ValidacionIdentificacionResult(
            valida=False,
            tipo=tipo_base,
            motivo="Codigo de provincia invalido (debe estar entre 01-24 o ser 30).",
        )

    if len(limpia) == 10:
        ok = _validar_cedula_modulo10(limpia)
        if ok:
            return ValidacionIdentificacionResult(valida=True, tipo="CEDULA")
        return ValidacionIdentificacionResult(
            valida=False,
            tipo="CEDULA",
            motivo="Digito verificador Modulo 10 invalido para cedula ecuatoriana.",
        )

    tercer_digito = limpia[2]
    if tercer_digito == "9":
        if limpia[10:13] == "000":
            return ValidacionIdentificacionResult(
                valida=False,
                tipo="RUC_PRIVADA",
                motivo="El establecimiento final del RUC privado no puede ser 000.",
                modulo11_legado_valido=False,
            )
        mod11_ok = _validar_modulo11_clasico(limpia, (4, 3, 2, 7, 6, 5, 4, 3, 2), 9)
        return ValidacionIdentificacionResult(
            valida=True,
            tipo="RUC_PRIVADA",
            modulo11_legado_valido=mod11_ok,
        )

    if tercer_digito == "6":
        if limpia[9:13] == "0000" or limpia[10:13] == "000":
            return ValidacionIdentificacionResult(
                valida=False,
                tipo="RUC_PUBLICO",
                motivo="El establecimiento final del RUC publico no puede ser 0000 ni terminar en 000.",
                modulo11_legado_valido=False,
            )
        mod11_ok = _validar_modulo11_clasico(limpia, (3, 2, 7, 6, 5, 4, 3, 2), 8)
        return ValidacionIdentificacionResult(
            valida=True,
            tipo="RUC_PUBLICO",
            modulo11_legado_valido=mod11_ok,
        )

    tercer_num = int(tercer_digito)
    if 0 <= tercer_num <= 5:
        if limpia[10:13] == "000":
            return ValidacionIdentificacionResult(
                valida=False,
                tipo="RUC_NATURAL",
                motivo="El establecimiento final del RUC natural no puede ser 000.",
            )
        ok = _validar_cedula_modulo10(limpia[:10])
        if ok:
            return ValidacionIdentificacionResult(valida=True, tipo="RUC_NATURAL")
        return ValidacionIdentificacionResult(
            valida=False,
            tipo="RUC_NATURAL",
            motivo="Digito verificador Modulo 10 invalido en los primeros 10 digitos del RUC natural.",
        )

    return ValidacionIdentificacionResult(
        valida=False,
        tipo="DESCONOCIDA",
        motivo=f"Tercer digito '{tercer_digito}' no reconocido para formato local clasico.",
    )


def redondear_sri(
    valor: Union[Decimal, int, float, str],
    decimales: Literal[2, 6] = 2,
) -> Decimal:
    """Redondeo estricto ROUND_HALF_UP mediante Decimal exacto conforme al SRI."""
    if decimales not in (2, 6):
        raise ValueError("Solo se admite redondeo a 2 o 6 decimales segun ficha tecnica SRI.")
    try:
        dec = Decimal(str(valor)) if isinstance(valor, float) else Decimal(valor)
    except (InvalidOperation, ValueError, TypeError) as exc:
        raise ValueError("El valor a redondear debe ser numerico finito.") from exc

    if not dec.is_finite():
        raise ValueError("El valor a redondear debe ser numerico finito.")

    plantilla = Decimal("0.01") if decimales == 2 else Decimal("0.000001")
    resultado = dec.quantize(plantilla, rounding=ROUND_HALF_UP)
    if resultado == 0:
        return Decimal("0.00") if decimales == 2 else Decimal("0.000000")
    return resultado
