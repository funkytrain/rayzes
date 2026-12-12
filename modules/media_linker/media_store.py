"""
Registro persistente de imágenes ya vinculadas en ejecuciones anteriores.
Persiste en data/media_linker_registro.json.
"""

from __future__ import annotations

import datetime as _dt
from pathlib import Path

from modules.shared.json_store import read_json, write_json

from modules.shared.paths import MEDIA_LINKER_REGISTRY_FILE as _STORE_PATH


class MediaLinkerStore:
    def __init__(self, path: Path = _STORE_PATH) -> None:
        self._path = path
        self._data: dict[str, dict] = {}

    def load(self) -> None:
        self._data = read_json(self._path, default={}, expected_type=dict)

    def save(self) -> None:
        write_json(self._path, self._data)

    def get_procesados(self) -> set[str]:
        return set(self._data.keys())

    def marcar_procesados(self, links: list[dict]) -> None:
        """
        links: lista de dicts con al menos "img_name", "gramps_id", "destino"
        """
        ts = _dt.datetime.now(_dt.timezone.utc).isoformat()
        for lnk in links:
            self._data[lnk["img_name"]] = {
                "gramps_id": lnk.get("gramps_id", ""),
                "destino":   lnk.get("destino", ""),
                "fecha":     ts,
            }
        self.save()
