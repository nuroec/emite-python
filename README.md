# emite-ec

SDK oficial en Python (sincrono y asincrono) para la **API B2B de Facturacion Electronica SRI Ecuador** de [EMITE.EC](https://emite.ec/) (NURO S.A.S.).

Cumplimiento normativo SRI Ecuador 2026:
- **Ficha Tecnica SRI v2.34** (esquemas XML v1.1.0 / v2.0.0 / v2.1.0 y validacion XSD).
- **Resolucion NAC-DGERCGC25-00000017**: transmision en tiempo real por defecto al emitir.
- **Resolucion NAC-DGERCGC26-00000027**: trazabilidad de proveedor tecnologico (NURO S.A.S., RUC `1793212860001`, Establecimiento `002`).

Documentacion de referencia:
- Portal de desarrolladores: [https://developers.emite.ec/](https://developers.emite.ec/)
- Especificacion OpenAPI 3.1: [https://developers.emite.ec/openapi.json](https://developers.emite.ec/openapi.json)
- Planes y Sandbox: [https://emite.ec/planes](https://emite.ec/planes)
- Repositorio fuente: [https://github.com/nuroec/emite-python](https://github.com/nuroec/emite-python)

## Caracteristicas clave

- **Python >= 3.9** con tipado estricto (`py.typed` PEP 561).
- **Unica dependencia ligera de runtime:** `httpx>=0.25.0,<1.0.0` (cero librerias pesadas como Pydantic en el SDK cliente).
- **Clientes duales:** `EmiteClient` (sincrono) y `AsyncEmiteClient` (`asyncio`).
- **Cobertura completa OpenAPI:** los 22 paths (29 operaciones HTTP) de la API B2B, incluyendo los **6 comprobantes SRI** (`01`, `03`, `04`, `05`, `06`, `07`), consulta tributaria SRI/Supercias por RUC o cedula, clientes, productos, catalogos y estado de cuenta.
- **Auto-idempotencia segura (`Idempotency-Key`):** genera UUID v4 automaticamente en emisiones cuando no especificas una llave; reintenta `429` y `5xx` transitorios unicamente cuando existe `Idempotency-Key` activa (regla anti-duplicados).
- **Verificacion HMAC-SHA256 anti-replay (`emite_ec.webhooks`):** comparacion en tiempo constante (`hmac.compare_digest`) compatible con `X-Facturador-Signature-V2` y fallback opt-in a V1.
- **Utilidades locales SRI (`emite_ec.sri`):** Modulo 11 de clave de acceso (49 digitos), parser de clave de acceso, validacion de cedula/RUC Ecuador (incluidos RUCs modernos S.A.S. como `1793212860001`) y redondeo bancario `ROUND_HALF_UP` con `Decimal`.

## Instalacion

```bash
pip install emite-ec
```

## Inicio rapido (30 segundos en Sandbox)

Emision JSON stateless (no requiere pre-registrar el cliente ni el producto en catalogo):

```python
import os
from emite_ec import EmiteClient

with EmiteClient(
    api_key=os.environ["EMITE_API_KEY"],
    ambiente=1,  # 1 = Pruebas SRI (Sandbox), 2 = Produccion
    auto_idempotency=True,
) as emite:
    factura = emite.facturas.emitir(
        {
            "cliente": {
                "identificacion": "1793212860001",
                "razon_social": "NURO S.A.S.",
                "email": "facturas@nuro.ec",
                "direccion": "Av. Amazonas N34-120, Quito",
            },
            "detalles": [
                {
                    "codigo_principal": "SERV-01",
                    "descripcion": "Suscripcion mensual plataforma",
                    "cantidad": 1,
                    "precio_con_iva": "11.50",
                    "impuesto_porcentaje": "15",
                }
            ],
            "forma_pago": "20",
            "tiempo_espera_sri": 10,
            "referencia_externa": "ORD-2026-0001",
        }
    )

    print("Clave de acceso:", factura["clave_acceso"])
    print("Estado SRI:", factura["estado"])

    # Descargar RIDE en formato termico (80mm, 58mm o a4) y XML autorizado
    pdf_bytes = emite.comprobantes.descargar_ride(factura["id"], formato="80mm")
    xml_texto = emite.comprobantes.descargar_xml(factura["id"])
```

## Cliente asincrono (`AsyncEmiteClient`)

```python
import asyncio
import os
from emite_ec import AsyncEmiteClient

async def main() -> None:
    async with AsyncEmiteClient(api_key=os.environ["EMITE_API_KEY"], ambiente=1) as emite:
        cuenta = await emite.cuenta.obtener()
        print("Plan activo:", cuenta.get("plan"))

asyncio.run(main())
```

## Cobertura de los 6 comprobantes SRI

| Codigo | Comprobante | Metodo del SDK |
| --- | --- | --- |
| `01` | Factura electronica | `emite.facturas.emitir(payload)` |
| `03` | Liquidacion de compra | `emite.liquidaciones.emitir(payload)` |
| `04` | Nota de credito | `emite.notas_credito.emitir(payload)` |
| `05` | Nota de debito | `emite.notas_debito.emitir(payload)` |
| `06` | Guia de remision | `emite.guias_remision.emitir(payload)` |
| `07` | Comprobante de retencion | `emite.retenciones.emitir(payload)` |

Adicionalmente:
- `emite.comprobantes`: `listar`, `obtener`, `consultar_validez`, `descargar_xml`, `descargar_ride`, `descargar_pdf`, `reenviar_correo`, `enviar_whatsapp` (1.2.0), `eliminar`, `anular`, `esperar_autorizacion`.
- `emite.clientes`: `crear`, `listar`, `obtener`, `actualizar`, `eliminar`.
- `emite.productos`: `crear`, `listar`, `obtener`, `actualizar`, `eliminar`.
- `emite.catalogos`: `obtener`, `obtener_retenciones`.
- `emite.consultas`: `identificacion(numero)` (consulta RUC SRI + Supercias en sociedades `'9'` o cedula con minimizacion LOPDP).
- `emite.cuenta`: `obtener`, `obtener_estado_suscripcion`.

### Aviso opcional por WhatsApp (API 1.2.0)

Los 6 payloads de emision aceptan `enviar_whatsapp` (`None` mantiene el envio automatico, `False` lo omite, `True` aplica los mismos guardas) y `whatsapp_telefono` (solo produccion y receptor distinto de consumidor final). El detalle del comprobante devuelve `whatsapp_estado` y `whatsapp_motivo`, y `cuenta.obtener()` incluye el bloque `whatsapp`. El canal WhatsApp nunca bloquea la emision SRI.

```python
res = emite.comprobantes.enviar_whatsapp(496)  # 202: aviso en cola (maximo 2 reenvios)
print(res["estado"], res["destinatario_mascara"], res["reenvios_restantes"])
```

## POS: espera sincrona opcional y polling

Para puntos de venta, envia `tiempo_espera_sri` (ej. `10` o `15` segundos) en la emision y utiliza `esperar_autorizacion(...)` si el SRI demora en autorizar:

```python
comp = emite.facturas.emitir({..., "tiempo_espera_sri": 10})
if comp.get("estado") != "AUTORIZADA":
    comp = emite.comprobantes.esperar_autorizacion(
        comp["id"],
        timeout_seconds=30.0,
        interval_seconds=1.5,
        lanzar_en_rechazo=True,
    )
```

## Manejo de errores tipados y trazabilidad

```python
from emite_ec import (
    EmiteAuthError,
    EmiteError,
    EmiteIdempotencyError,
    EmiteRateLimitError,
    EmiteValidationError,
)

try:
    res = emite.facturas.emitir(payload, con_respuesta=True)
    print("Request ID:", res.request_id, "Restantes:", res.rate_limit)
except EmiteIdempotencyError as exc:
    print("Conflicto Idempotency-Key:", exc.error_code, exc.request_id)
except EmiteRateLimitError as exc:
    print("Rate limit excedido. Reintentar en:", exc.retry_after_seconds, "s")
except EmiteValidationError as exc:
    print("Datos invalidos:", exc.detail)
except EmiteAuthError as exc:
    print("Error de autenticacion:", exc.status, exc.detail)
except EmiteError as exc:
    print("Error EMITE:", exc.status, exc.error_code, exc.request_id)
```

## Verificacion de Webhooks (FastAPI / Django / Flask)

```python
from fastapi import FastAPI, Header, HTTPException, Request
from emite_ec import EmiteWebhookError
from emite_ec.webhooks import parse_webhook_event

app = FastAPI()
WEBHOOK_SECRET = "tu_secreto_webhook"

@app.post("/webhooks/emite")
async def recibir_webhook(request: Request):
    raw_body = await request.body()
    try:
        evento = parse_webhook_event(
            raw_body,
            headers=request.headers,
            secret=WEBHOOK_SECRET,
            tolerance_seconds=300,
        )
    except EmiteWebhookError as exc:
        raise HTTPException(status_code=400, detail=f"Firma invalida ({exc.reason})")

    print("Entrega:", evento.delivery_id, "Evento:", evento.event, "Estado:", evento.payload.get("estado"))
    return {"ok": True}
```

## Utilidades locales SRI (`emite_ec.sri`)

```python
from emite_ec.sri import (
    parsear_clave_acceso,
    redondear_sri,
    validar_clave_acceso,
    validar_identificacion_ecuador,
)

# Acepta RUCs modernos S.A.S. (ej. NURO S.A.S.) ademas de Modulo 11 clasico y cedulas
res_ruc = validar_identificacion_ecuador("1793212860001")
# ValidacionIdentificacionResult(valida=True, tipo='RUC_PRIVADA', modulo11_legado_valido=False, ...)

ok_clave = validar_clave_acceso("1012202601179321286000120010010000001011234567811")
info = parsear_clave_acceso("1012202601179321286000120010010000001011234567811")
total = redondear_sri("10.005", decimales=2)  # Decimal('10.01')
```

Nota sobre RUCs modernos del SRI: el SRI emite RUCs de sociedades privadas (especialmente S.A.S., tercer digito `9`) y del sector publico (tercer digito `6`) cuyo digito verificador ya no sigue el algoritmo Modulo 11 tradicional. `validar_identificacion_ecuador` aplica validacion estructural estricta y devuelve `valida=True` junto con el indicador informativo `modulo11_legado_valido`.

## Licencia

MIT Copyright (c) 2026 NURO S.A.S. ([emite.ec](https://emite.ec))
