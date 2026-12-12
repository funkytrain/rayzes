"""
Bitácora de investigación — agrega en una línea temporal única las decisiones
y hallazgos ya registrados por otros módulos, sin introducir ningún cálculo
o modelo nuevo.

Fuentes con fecha real por entrada (aparecen ordenadas en el timeline):
  - confirmed_links.json → decisions_log (confirm_same, reject_pair,
    link_to_gramps, discard_gramps_link) — ver modules/shared/confirmed_links_store.py
  - research_tasks.json (created_at / updated_at) — ver
    modules/investigacion/task_engine.py

Fuentes sin fecha por entrada (se listan aparte, no se inventa una fecha):
  - family_completion_results.json (save_confirmed_results no añade timestamp)
  - identity_resolution_results.json (save_resolution_results no añade timestamp)
  - archive_findings.json (WitnessArchiveResult no tiene campo de fecha)

Funciones puras — sin imports de Streamlit ni acceso a disco propio; reciben
las estructuras ya cargadas por el módulo llamante (mismo patrón que
task_engine.py).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Optional


@dataclass
class DiaryEntry:
    timestamp: Optional[str]   # ISO 8601 UTC, o None si la fuente no lo registra
    source_module: str         # testigos | family_completion | identity_resolution | investigacion | archive_search
    action: str                # confirm_same | reject_pair | link_to_gramps | discard_gramps_link |
                               # confirmed_parent_candidate | confirmed_identity_link | task_status_change | archive_finding
    summary: str                # frase corta en español, lista para mostrar
    related_name: str = ""      # persona/testigo principal relacionado, para filtrar


# ─────────────────────────────────────────────────────────────────────────────
# confirmed_links.json → decisions_log
# ─────────────────────────────────────────────────────────────────────────────

_ACTION_SUMMARIES = {
    'confirm_same': lambda e: f"Se confirmó que \"{e.get('raw', '')}\" es la misma persona que \"{e.get('canon', '')}\".",
    'reject_pair': lambda e: f"Se descartó que \"{e.get('a', '')}\" y \"{e.get('b', '')}\" sean la misma persona.",
    'link_to_gramps': lambda e: f"Se vinculó al testigo \"{e.get('name', '')}\" con {e.get('pname', '')} ({e.get('pid', '')}) del árbol.",
    'discard_gramps_link': lambda e: f"Se descartó el vínculo del testigo \"{e.get('name', '')}\" con el árbol.",
}

_ACTION_RELATED_NAME_FIELDS = {
    'confirm_same': 'canon',
    'reject_pair': 'a',
    'link_to_gramps': 'name',
    'discard_gramps_link': 'name',
}


def entries_from_decisions_log(decisions_log: list[dict]) -> list[DiaryEntry]:
    """Convierte confirmed_links.json['decisions_log'] en entradas de bitácora."""
    entries = []
    for e in decisions_log:
        action = e.get('action', '')
        summarizer = _ACTION_SUMMARIES.get(action)
        if summarizer is None:
            continue
        related_field = _ACTION_RELATED_NAME_FIELDS.get(action, '')
        entries.append(DiaryEntry(
            timestamp=e.get('timestamp'),
            source_module='testigos',
            action=action,
            summary=summarizer(e),
            related_name=e.get(related_field, ''),
        ))
    return entries


# ─────────────────────────────────────────────────────────────────────────────
# research_tasks.json
# ─────────────────────────────────────────────────────────────────────────────

_TASK_TYPE_LABELS = {
    'find_parents': 'búsqueda de padres',
    'confirm_parent_candidate': 'confirmación de candidato a padre/madre',
    'resolve_inconsistency': 'resolución de inconsistencia',
    'confirm_witness_identity': 'confirmación de identidad de testigo',
    'resolve_tree_link': 'vínculo testigo-árbol',
}


def entries_from_research_tasks(tasks: list[dict]) -> list[DiaryEntry]:
    """
    Convierte research_tasks.json en entradas de bitácora, una por tarea
    cuyo estado ya no es 'pending' (in_progress/done/discarded), usando su
    updated_at como fecha del cambio de estado más reciente.

    Las tareas todavía 'pending' no representan una decisión tomada, así
    que no generan entrada de bitácora (evita ruido: la bitácora narra lo
    que se hizo, no lo que queda por hacer — eso ya lo cubre el propio
    módulo de Investigación).
    """
    entries = []
    for task in tasks:
        status = task.get('status', 'pending')
        if status == 'pending':
            continue
        task_type = task.get('task_type', '')
        label = _TASK_TYPE_LABELS.get(task_type, task_type)
        status_verb = {
            'in_progress': 'se puso en curso',
            'done': 'se completó',
            'discarded': 'se descartó',
        }.get(status, status)
        summary = f"Tarea de {label} sobre \"{task.get('person_name', '')}\" {status_verb}."
        notes = task.get('notes', '')
        if notes:
            summary += f" Nota: {notes}"
        found_source = task.get('found_source', '')
        if found_source:
            summary += f" Fuente: {found_source}."
        entries.append(DiaryEntry(
            timestamp=task.get('updated_at'),
            source_module='investigacion',
            action='task_status_change',
            summary=summary,
            related_name=task.get('person_name', ''),
        ))
    return entries


# ─────────────────────────────────────────────────────────────────────────────
# family_completion_results.json (sin fecha por entrada)
# ─────────────────────────────────────────────────────────────────────────────

def entries_from_family_completion(results: list[dict]) -> list[DiaryEntry]:
    """
    Cada elemento de family_completion_results.json ya es, por construcción,
    un caso confirmado manualmente (save_confirmed_results solo persiste
    confirmaciones, ver modules/family_completion/app.py). No lleva fecha,
    así que estas entradas se devuelven con timestamp=None y se agrupan
    aparte en el renderizado, en vez de asumir una fecha arbitraria.
    """
    entries = []
    for case in results:
        role = case.get('role_needed', '')
        role_label = 'padre' if role == 'father' else 'madre' if role == 'mother' else role
        top_candidate = case.get('top_candidate')
        top_prob = case.get('top_prob')
        prob_txt = f" (probabilidad {top_prob:.0%})" if isinstance(top_prob, (int, float)) else ""
        if top_candidate:
            summary = (
                f"Se confirmó a {top_candidate} como {role_label} de "
                f"{case.get('orphan_name', '')}{prob_txt}."
            )
        else:
            summary = (
                f"Se revisó el caso de {case.get('orphan_name', '')} "
                f"({role_label} desconocido/a) sin encontrar ningún candidato plausible."
            )
        entries.append(DiaryEntry(
            timestamp=None,
            source_module='family_completion',
            action='confirmed_parent_candidate',
            summary=summary,
            related_name=case.get('orphan_name', ''),
        ))
    return entries


# ─────────────────────────────────────────────────────────────────────────────
# identity_resolution_results.json (sin fecha por entrada)
# ─────────────────────────────────────────────────────────────────────────────

def entries_from_identity_resolution(results: list[dict], only_confirmed: bool = True) -> list[DiaryEntry]:
    """
    identity_resolution_results.json guarda todos los pares puntuados, no
    solo los confirmados por el usuario (a diferencia de
    family_completion_results.json). Por eso, por defecto solo se narran
    los de recommendation='auto_merge' (evidencia fuerte, tratada como
    aceptada) — pasar only_confirmed=False para incluir también 'review'.
    """
    entries = []
    for r in results:
        recommendation = r.get('recommendation', '')
        if only_confirmed and recommendation != 'auto_merge':
            continue
        if recommendation == 'different':
            continue
        prob = r.get('probability', 0.0)
        summary = (
            f"Se vinculó al testigo \"{r.get('witness_name', '')}\" con "
            f"{r.get('person_name', '')} ({r.get('gramps_id', '')}) — probabilidad {prob:.0%}."
        )
        entries.append(DiaryEntry(
            timestamp=None,
            source_module='identity_resolution',
            action='confirmed_identity_link',
            summary=summary,
            related_name=r.get('witness_name', ''),
        ))
    return entries


# ─────────────────────────────────────────────────────────────────────────────
# Ensamblado final
# ─────────────────────────────────────────────────────────────────────────────

def build_timeline(
    decisions_log: Optional[list[dict]] = None,
    research_tasks: Optional[list[dict]] = None,
    family_completion_results: Optional[list[dict]] = None,
    identity_resolution_results: Optional[list[dict]] = None,
) -> dict[str, list[DiaryEntry]]:
    """
    Construye la bitácora completa a partir de las fuentes ya cargadas.

    Devuelve {'dated': [...], 'undated': [...]}:
      - 'dated': entradas con timestamp real, ordenadas cronológicamente asc.
      - 'undated': entradas sin fecha registrada (confirmaciones anteriores
        a la introducción de decisions_log, o de módulos que aún no
        registran fecha por entrada) — se listan aparte para no sugerir una
        cronología falsa.
    """
    dated: list[DiaryEntry] = []
    undated: list[DiaryEntry] = []

    for entry in entries_from_decisions_log(decisions_log or []):
        (dated if entry.timestamp else undated).append(entry)

    for entry in entries_from_research_tasks(research_tasks or []):
        (dated if entry.timestamp else undated).append(entry)

    undated.extend(entries_from_family_completion(family_completion_results or []))
    undated.extend(entries_from_identity_resolution(identity_resolution_results or []))

    dated.sort(key=lambda e: e.timestamp)

    return {'dated': dated, 'undated': undated}


def filter_timeline_by_name(timeline: dict[str, list[DiaryEntry]], name_fragment: str) -> dict[str, list[DiaryEntry]]:
    """Filtra ambas listas por coincidencia parcial (case-insensitive) en related_name."""
    needle = name_fragment.strip().lower()
    if not needle:
        return timeline
    return {
        key: [e for e in entries if needle in e.related_name.lower()]
        for key, entries in timeline.items()
    }
