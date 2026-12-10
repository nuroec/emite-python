"""Sincroniza el snapshot OpenAPI B2B local desde el monorepo o desde la API en vivo."""

from __future__ import annotations

import json
import os
from pathlib import Path
import urllib.request

SDK_ROOT = Path(__file__).resolve().parent.parent
REPO_OPENAPI = SDK_ROOT.parent.parent / "web" / "public" / "openapi.json"
LOCAL_SNAPSHOT = SDK_ROOT / "openapi" / "openapi-b2b.snapshot.json"


def main() -> None:
    if REPO_OPENAPI.exists():
        raw_spec = REPO_OPENAPI.read_text(encoding="utf-8")
        print(f"[sync-openapi] Usando especificacion local verificada: {REPO_OPENAPI}")
    else:
        url = os.environ.get("EMITE_OPENAPI_URL", "https://api.emite.ec/openapi-b2b.json")
        print(f"[sync-openapi] Descargando especificacion desde {url}")
        with urllib.request.urlopen(url, timeout=15) as resp:
            if resp.status != 200:
                raise RuntimeError(f"No se pudo descargar OpenAPI ({resp.status})")
            raw_spec = resp.read().decode("utf-8")

    parsed = json.loads(raw_spec)
    LOCAL_SNAPSHOT.parent.mkdir(parents=True, exist_ok=True)
    LOCAL_SNAPSHOT.write_text(
        json.dumps(parsed, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    print(f"[sync-openapi] Snapshot actualizado en {LOCAL_SNAPSHOT}")


if __name__ == "__main__":
    main()
