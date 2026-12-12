"""
Copias temporales en disco del árbol GRAMPS (algunas páginas de Testigos
necesitan una ruta de fichero, no bytes).

Antes se escribían como temp_<nombre>.gramps en la raíz del proyecto, nunca se
borraban, y la ruta solo se fijaba la primera vez: si se subía otro árbol en
la misma sesión, esas páginas seguían leyendo el anterior.

Ahora el nombre incluye un hash del contenido (un árbol distinto → ruta
distinta), se guardan en data/tmp/ y se conservan solo las más recientes.
"""

from __future__ import annotations

import hashlib
import re
from pathlib import Path

from modules.shared.json_store import atomic_write_bytes
from modules.shared.paths import TMP_DIR

KEEP_TMP_FILES = 5


def materialize_gramps_bytes(data: bytes, name: str, tmp_dir: Path = TMP_DIR) -> str:
    """Escribe `data` en tmp_dir/<hash>_<nombre> (si no existe ya) y devuelve la ruta."""
    digest = hashlib.sha1(data).hexdigest()[:12]
    safe_name = re.sub(r"[^\w\-.]", "_", Path(name or "").name) or "arbol.gramps"
    dest = tmp_dir / f"{digest}_{safe_name}"
    if not dest.exists():
        atomic_write_bytes(dest, data)
    else:
        dest.touch()  # marca como usada recientemente para la poda
    _prune(tmp_dir, keep_path=dest)
    return str(dest)


def _prune(tmp_dir: Path, keep_path: Path) -> None:
    files = sorted((p for p in tmp_dir.iterdir() if p.is_file()),
                   key=lambda p: p.stat().st_mtime, reverse=True)
    for p in files[KEEP_TMP_FILES:]:
        if p != keep_path:
            try:
                p.unlink()
            except OSError:
                pass
