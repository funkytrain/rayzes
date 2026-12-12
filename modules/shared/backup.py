"""
Backup / restauración de los datos de usuario (data/).

- Incluye automáticamente TODOS los .json de data/ (también subcarpetas como
  historical/), en lugar de una lista fija que se quedaba desactualizada cada
  vez que un módulo añadía un fichero nuevo.
- Excluye lo regenerable o voluminoso sin valor de usuario: el índice RAG,
  las propias copias de seguridad, ficheros apartados como corruptos y
  temporales.
- Restaurar valida cada JSON, escribe de forma atómica y, antes de tocar nada,
  guarda una copia automática del estado actual en data/backups/.

Funciones puras — sin imports de Streamlit.
"""

from __future__ import annotations

import io
import json
import zipfile
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path, PurePosixPath

from modules.shared.json_store import atomic_write_bytes

MANIFEST_NAME = "_rayzes_backup.json"
BACKUP_FORMAT_VERSION = 2
EXCLUDED_DIRS = {"rag_index", "backups", "tmp"}
MAX_ENTRY_BYTES = 500 * 1024 * 1024   # protección frente a ZIPs anómalos
KEEP_SAFETY_COPIES = 10


def _is_excluded(rel: PurePosixPath) -> bool:
    if rel.parts and rel.parts[0] in EXCLUDED_DIRS:
        return True
    name = rel.name
    return name.startswith(".") or ".corrupt-" in name or name.endswith(".tmp")


def collect_backup_files(data_dir: Path) -> list[Path]:
    """Ficheros .json de data_dir (recursivo) que forman parte del backup."""
    if not data_dir.exists():
        return []
    files = []
    for p in sorted(data_dir.rglob("*.json")):
        if not p.is_file():
            continue
        rel = PurePosixPath(p.relative_to(data_dir).as_posix())
        if not _is_excluded(rel):
            files.append(p)
    return files


def build_backup_zip(data_dir: Path) -> tuple[bytes, list[str]]:
    """Devuelve (bytes del ZIP, lista de rutas relativas incluidas)."""
    files = collect_backup_files(data_dir)
    names = [p.relative_to(data_dir).as_posix() for p in files]
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for p, name in zip(files, names):
            zf.write(p, name)
        zf.writestr(MANIFEST_NAME, json.dumps({
            "app": "Rayzes",
            "format_version": BACKUP_FORMAT_VERSION,
            "created": datetime.now().isoformat(timespec="seconds"),
            "files": names,
        }, ensure_ascii=False, indent=2))
    return buf.getvalue(), names


def _safe_member_path(name: str) -> PurePosixPath | None:
    """Ruta relativa segura dentro de data/ para un miembro del ZIP, o None."""
    norm = name.replace("\\", "/")
    rel = PurePosixPath(norm)
    if (not norm or norm.endswith("/") or not rel.parts or rel.is_absolute() or ":" in rel.parts[0]
            or any(part in ("..", "") for part in rel.parts)):
        return None
    if rel.suffix.lower() != ".json" or _is_excluded(rel):
        return None
    return rel


@dataclass
class RestoreReport:
    restored: list[str] = field(default_factory=list)
    invalid: list[str] = field(default_factory=list)   # JSON ilegible: no restaurado
    skipped: list[str] = field(default_factory=list)   # rutas no admitidas
    safety_copy: str | None = None                      # copia previa automática


def save_safety_copy(data_dir: Path, backups_dir: Path) -> Path | None:
    """Guarda el estado actual de data/ en backups_dir y poda las copias antiguas."""
    files = collect_backup_files(data_dir)
    if not files:
        return None
    zip_bytes, _ = build_backup_zip(data_dir)
    dest = backups_dir / f"pre_restore_{datetime.now().strftime('%Y%m%d-%H%M%S')}.zip"
    atomic_write_bytes(dest, zip_bytes)
    old = sorted(backups_dir.glob("pre_restore_*.zip"))[:-KEEP_SAFETY_COPIES]
    for p in old:
        try:
            p.unlink()
        except OSError:
            pass
    return dest


def restore_backup_zip(zip_bytes: bytes, data_dir: Path, backups_dir: Path) -> RestoreReport:
    """
    Restaura un backup (formato actual o el antiguo de lista fija).
    Lanza zipfile.BadZipFile si el fichero no es un ZIP.
    """
    report = RestoreReport()
    with zipfile.ZipFile(io.BytesIO(zip_bytes)) as zf:
        candidates: list[tuple[PurePosixPath, bytes]] = []
        for info in zf.infolist():
            if info.is_dir() or info.filename == MANIFEST_NAME:
                continue
            rel = _safe_member_path(info.filename)
            if rel is None or info.file_size > MAX_ENTRY_BYTES:
                report.skipped.append(info.filename)
                continue
            raw = zf.read(info)
            try:
                json.loads(raw.decode("utf-8-sig"))
            except (ValueError, UnicodeDecodeError):
                report.invalid.append(info.filename)
                continue
            candidates.append((rel, raw))

    if candidates:
        safety = save_safety_copy(data_dir, backups_dir)
        report.safety_copy = str(safety) if safety else None
        for rel, raw in candidates:
            atomic_write_bytes(data_dir.joinpath(*rel.parts), raw)
            report.restored.append(rel.as_posix())
    return report
