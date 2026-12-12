"""
diagnostics.py — Avisos de funciones que han fallado sin romper la página.

Muchas partes de la app capturan excepciones para que un fallo parcial no
tumbe toda la página (p. ej. si falla la generación de tareas de un módulo,
las demás siguen). Antes esos fallos se tragaban con ``except: pass`` y el
usuario veía simplemente "menos resultados" sin saber por qué.

Uso:
    from modules.shared.diagnostics import report_degraded
    try:
        ...
    except Exception as e:
        report_degraded("Tareas de Testigos", e)

El fallo se registra en el log (con traza completa) y se guarda en la sesión;
main.py lo muestra en la barra lateral hasta que el usuario lo descarta.
Fallos repetidos (misma función y mismo error) se agrupan con un contador.
"""
from __future__ import annotations

import logging
import time

_log = logging.getLogger("rayzes")

SESSION_KEY = "_diag_events"
MAX_EVENTS = 30

# Fuera de una sesión de Streamlit (tests, scripts) los avisos van aquí.
_fallback_events: list[dict] = []


def _events_list() -> list[dict]:
    try:
        import streamlit as st
        from streamlit.runtime.scriptrunner import get_script_run_ctx
        if get_script_run_ctx() is None:
            return _fallback_events
        return st.session_state.setdefault(SESSION_KEY, [])
    except Exception:
        return _fallback_events


def report_degraded(feature: str, exc: BaseException, *, detail: str = "") -> None:
    """Registra que `feature` no ha funcionado (la página sigue con lo demás)."""
    error = f"{type(exc).__name__}: {exc}".strip()
    if len(error) > 300:
        error = error[:297] + "…"
    _log.warning("[%s] %s %s", feature, error, detail, exc_info=exc)

    events = _events_list()
    now = time.strftime("%H:%M:%S")
    for ev in events:
        if ev["feature"] == feature and ev["error"] == error:
            ev["count"] += 1
            ev["ts"] = now
            return
    events.append({"feature": feature, "error": error, "detail": detail,
                   "ts": now, "count": 1})
    del events[:-MAX_EVENTS]


def get_events() -> list[dict]:
    return list(_events_list())


def clear_events() -> None:
    _events_list().clear()
