"""
Almacén de candidatos de Family Completion explícitamente rechazados por el
usuario — data/rejected_candidates.json.

Motivación (idea 5, autocalibración local de pesos bayesianos): antes de
este store, Family Completion solo persistía casos confirmados
(family_completion_results.json), y el candidato confirmado es siempre el
de mayor probabilidad (el usuario no elige entre alternativas, solo guarda
o no el caso mostrado). Sin ejemplos negativos no hay señal real para medir
qué factor discrimina mejor un candidato correcto de uno incorrecto —
calibrar contra solo positivos "confirmaría" trivialmente los pesos ya
usados para rankearlos. Este store da al usuario una forma explícita de
decir "este candidato NO es la persona correcta", generando así negativos
reales that se pueden acumular con el tiempo y usarse en el futuro como
base de calibración (no implementada aún — este módulo solo captura y
persiste los rechazos).

Funciones puras — sin imports de Streamlit.
"""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

from modules.shared.json_store import read_json, write_json


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def load_rejected(path: Path) -> list[dict]:
    """Lee data/rejected_candidates.json. Devuelve [] si no existe o hay error de parse."""
    return read_json(path, default=[], expected_type=list)


def save_rejected(rejected: list[dict], path: Path) -> bool:
    try:
        write_json(path, rejected)
        return True
    except Exception:
        return False


def _match_key(entry: dict, orphan_pid: str, marriage_fid: str, role_needed: str, candidate_name: str) -> bool:
    return (
        entry.get("orphan_pid") == orphan_pid
        and entry.get("marriage_fid") == marriage_fid
        and entry.get("role_needed") == role_needed
        and entry.get("candidate_name") == candidate_name
    )


def add_rejection(
    rejected: list[dict],
    *,
    orphan_pid: str,
    marriage_fid: str,
    role_needed: str,
    candidate_name: str,
    candidate_result: dict,
    region: str = "",
    user: str = "admin",
) -> list[dict]:
    """
    Añade un rechazo si no existe ya uno idéntico (idempotente). Devuelve la
    lista actualizada (no muta la lista de entrada, para facilitar pruebas
    que comparen antes/después).

    candidate_result: el dict de scoring completo del candidato tal como
    aparece en case['results'] (incluye f1_score..f7_score), para poder usar
    esos factor_scores como ejemplo negativo en una calibración futura.
    """
    if any(_match_key(e, orphan_pid, marriage_fid, role_needed, candidate_name) for e in rejected):
        return rejected

    factor_scores = {
        k: v for k, v in candidate_result.items()
        if k.endswith("_score") and v is not None
    }

    entry = {
        "orphan_pid": orphan_pid,
        "marriage_fid": marriage_fid,
        "role_needed": role_needed,
        "candidate_name": candidate_name,
        "factor_scores": factor_scores,
        "prob_at_rejection": candidate_result.get("prob"),
        "region": region,
        "user": user,
        "timestamp": _now_iso(),
    }
    return rejected + [entry]


def remove_rejection(
    rejected: list[dict],
    *,
    orphan_pid: str,
    marriage_fid: str,
    role_needed: str,
    candidate_name: str,
) -> list[dict]:
    return [
        e for e in rejected
        if not _match_key(e, orphan_pid, marriage_fid, role_needed, candidate_name)
    ]


def is_rejected(
    rejected: list[dict],
    *,
    orphan_pid: str,
    marriage_fid: str,
    role_needed: str,
    candidate_name: str,
) -> bool:
    return any(_match_key(e, orphan_pid, marriage_fid, role_needed, candidate_name) for e in rejected)
