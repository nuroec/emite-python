# Guia de Publicacion en PyPI, OIDC Trusted Publishing y Sincronizacion Documental (`emite-ec`)

Estado verificado antes de publicar:
- Paquete `emite-ec` (`1.0.0`) construido, tipado (`mypy --strict`), probado (`pytest` + anti-drift OpenAPI + entorno limpio aislado) en `sdks/python/`.
- Verificacion en PyPI ejecutada: `curl -sI https://pypi.org/pypi/emite-ec/json` -> `HTTP/2 404` (el paquete aun no existe en PyPI).
- No hay `~/.pypirc` ni tokens de PyPI configurados en el repositorio ni en el entorno local.
- Conforme a la regla de veracidad tecnica, ni `developers.emite.ec`, ni `llms.txt`, ni `llms-full.txt`, ni `emite.ec` anuncian todavia `pip install emite-ec` como publicado.

## Opcion 1 (Recomendada): Publicacion con PyPI Trusted Publishing (OIDC, cero tokens estaticos)

1. Inicia sesion en [https://pypi.org](https://pypi.org/) (y crea el publisher pendiente en **Account -> Publishing -> Add a new pending publisher**):
   - **PyPI Project Name:** `emite-ec`
   - **Owner:** `jonavez` (para `facturador-ec`) o `nuroec` (si publicas desde `emite-python`)
   - **Repository name:** `facturador-ec` (o `emite-python`)
   - **Workflow name:** `sdk-python.yml`
   - **Environment name:** `pypi`
   - **Espejo publico oficial:** `https://github.com/nuroec/emite-python` (issues en `https://github.com/nuroec/emite-python/issues`)
2. En GitHub, crea el Environment `pypi` en **Settings -> Environments** (opcionalmente con aprobacion manual).
3. Etiqueta y publica:

```bash
git tag sdk-py-v1.0.0
git push origin sdk-py-v1.0.0
```

4. Verifica que quedo disponible en PyPI:

```bash
curl -sI https://pypi.org/pypi/emite-ec/json
```

## Opcion 2: Publicacion manual inicial con `twine` o `uv publish` (primer upload si prefieres hacerlo local)

1. Genera los artefactos limpios desde `sdks/python/`:

```bash
cd sdks/python
rm -rf dist/
uv build
```

2. Sube usando un token scoped generado temporalmente (sin guardarlo en el repositorio):

```bash
uv run --with twine twine check dist/*
uv run --with twine twine upload dist/*
```

3. Verifica en vivo:

```bash
curl -sI https://pypi.org/pypi/emite-ec/json
```

Debe responder `HTTP/2 200`.

## Paso posterior OBLIGATORIO tras confirmar HTTP 200 en PyPI

Solo cuando `curl -sI https://pypi.org/pypi/emite-ec/json` responda `200`:
1. Actualiza la pestana `Python` en `web/src/pages/public/ApiDocs/components/SharedDocs.jsx` para usar `from emite_ec import EmiteClient`.
2. Agrega el bloque visible de `emite-ec` (`pip install emite-ec` -> `https://pypi.org/project/emite-ec/`) en `web/src/pages/public/ApiDocs/index.jsx`.
3. Actualiza `web/scripts/prerender.mjs`, `web/public/llms.txt` y `web/public/llms-full.txt` incluyendo `emite-ec` en PyPI.
4. Ejecuta `cd web && npm run lint && npm test && npm run build`, haz commit/push a `main` y despliega `web` en el VPS.
5. Verifica HTTP 200 en `https://developers.emite.ec/`, `/llms.txt` y `/llms-full.txt`, y entrega el brief actualizado al agente de `emite.ec`.
