"""
Cache persistente de resultados de búsqueda de archivo.

Almacena los resultados en data/archive_findings.json para no repetir
búsquedas ya realizadas.
"""

from __future__ import annotations

import json
from dataclasses import asdict
from pathlib import Path
from typing import Optional

from modules.testigos.archive_search import WitnessArchiveResult, ArchiveDocument


from modules.shared.paths import ARCHIVE_FINDINGS_FILE as _STORE_FILE


def _result_key(r: WitnessArchiveResult) -> str:
    return f"{r.witness_norm}::{r.note}"


def _result_to_dict(r: WitnessArchiveResult) -> dict:
    d = asdict(r)
    return d


def _result_from_dict(d: dict) -> WitnessArchiveResult:
    documents = [
        ArchiveDocument(**doc) for doc in d.pop("documents", [])
    ]
    r = WitnessArchiveResult(**d)
    r.documents = documents
    return r


def load_store() -> dict[str, WitnessArchiveResult]:
    """Carga el store desde disco. Devuelve dict keyed por witness_norm::note."""
    from modules.shared.json_store import read_json
    raw = read_json(_STORE_FILE, default={}, expected_type=dict)
    store: dict[str, WitnessArchiveResult] = {}
    for k, v in raw.items():
        try:
            store[k] = _result_from_dict(dict(v))
        except Exception:
            continue  # entrada con esquema incompatible: se ignora, no se borra el resto
    return store


def save_store(store: dict[str, WitnessArchiveResult]) -> None:
    """Persiste el store en disco."""
    from modules.shared.json_store import write_json
    write_json(_STORE_FILE, {k: _result_to_dict(v) for k, v in store.items()})


def get_cached(
    store: dict[str, WitnessArchiveResult],
    result: WitnessArchiveResult,
) -> Optional[WitnessArchiveResult]:
    key = _result_key(result)
    cached = store.get(key)
    if cached and cached.search_status == "searched":
        return cached
    return None


def put_result(
    store: dict[str, WitnessArchiveResult],
    result: WitnessArchiveResult,
) -> None:
    key = _result_key(result)
    store[key] = result


def clear_result(
    store: dict[str, WitnessArchiveResult],
    result: WitnessArchiveResult,
) -> None:
    key = _result_key(result)
    store.pop(key, None)
