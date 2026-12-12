"""
Lectura/escritura segura de los ficheros JSON de data/.

Problema que resuelve: antes cada almacén hacía `path.write_text(json.dumps(...))`
(no atómico: un corte a mitad deja el fichero truncado) y, al leer, cualquier
error de parseo se convertía en "vacío". El siguiente guardado sobrescribía
entonces el fichero con datos vacíos y se perdían todas las decisiones del
usuario sin aviso.

Ahora:
- write_json() escribe en un temporal del mismo directorio y lo sustituye con
  os.replace (atómico): el fichero queda o como estaba o completo.
- read_json() no destruye nada: si el fichero existe pero no se puede leer, lo
  renombra a `<nombre>.corrupt-AAAAMMDD-HHMMSS` (para poder recuperarlo) y
  registra el incidente; el guardado posterior ya no pisa los datos originales.
  main.py muestra los incidentes al usuario (pop_corruption_events()).

Funciones puras — sin imports de Streamlit.
"""

from __future__ import annotations

import json
import logging
import os
import tempfile
import time
from datetime import datetime
from pathlib import Path
from typing import Any

log = logging.getLogger(__name__)

_corruption_events: list[dict] = []


def atomic_write_text(path: Path | str, text: str, encoding: str = "utf-8") -> None:
    """Escribe `text` en `path` de forma atómica. Lanza OSError si falla."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding=encoding, newline="") as f:
            f.write(text)
            f.flush()
            os.fsync(f.fileno())
        _replace_with_retry(tmp, path)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def atomic_write_bytes(path: Path | str, data: bytes) -> None:
    """Variante binaria de atomic_write_text."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.", suffix=".tmp")
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        _replace_with_retry(tmp, path)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def _replace_with_retry(src: str, dst: Path, attempts: int = 10, delay: float = 0.05) -> None:
    # En Windows os.replace falla con PermissionError si otro proceso (antivirus,
    # indexador, otra pestaña leyendo) tiene el destino abierto en ese instante.
    for i in range(attempts):
        try:
            os.replace(src, dst)
            return
        except PermissionError:
            if i == attempts - 1:
                raise
            time.sleep(delay)


def write_json(path: Path | str, data: Any, *, indent: int | None = 2) -> None:
    """Serializa `data` y lo escribe de forma atómica. Lanza si falla."""
    text = json.dumps(data, ensure_ascii=False, indent=indent)
    atomic_write_text(path, text)


def read_json(path: Path | str, default: Any, expected_type: type | tuple | None = None) -> Any:
    """
    Lee un JSON. Devuelve `default` si el fichero no existe.

    Si existe pero está corrupto (o su raíz no es `expected_type`), lo aparta
    como `<nombre>.corrupt-<timestamp>`, registra el incidente y devuelve
    `default`. Así un guardado posterior no destruye los datos originales.
    """
    path = Path(path)
    if not path.exists():
        return default
    try:
        data = json.loads(_read_text_with_retry(path))
        if expected_type is not None and not isinstance(data, expected_type):
            raise ValueError(
                f"tipo raíz inesperado: {type(data).__name__}"
            )
        return data
    except (ValueError, UnicodeDecodeError) as e:
        _quarantine(path, e)
        return default
    except OSError as e:
        # Error de E/S transitorio (fichero bloqueado...): no apartar el fichero,
        # pero tampoco fingir que está vacío sin dejar rastro.
        log.warning("No se pudo leer %s: %s", path, e)
        _corruption_events.append({"path": str(path), "backup": None, "error": str(e)})
        return default


def _read_text_with_retry(path: Path, attempts: int = 10, delay: float = 0.05) -> str:
    for i in range(attempts):
        try:
            return path.read_text(encoding="utf-8-sig")
        except PermissionError:
            if i == attempts - 1:
                raise
            time.sleep(delay)
    raise AssertionError("unreachable")


def _quarantine(path: Path, err: Exception) -> None:
    ts = datetime.now().strftime("%Y%m%d-%H%M%S")
    backup = path.with_name(f"{path.name}.corrupt-{ts}")
    try:
        os.replace(path, backup)
        backup_str: str | None = str(backup)
    except OSError:
        backup_str = None
    log.error("JSON corrupto en %s (%s). Copia apartada en %s", path, err, backup_str)
    _corruption_events.append({"path": str(path), "backup": backup_str, "error": str(err)})


def pop_corruption_events() -> list[dict]:
    """Devuelve y vacía la lista de incidentes de lectura registrados."""
    events = list(_corruption_events)
    _corruption_events.clear()
    return events
