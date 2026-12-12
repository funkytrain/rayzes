"""
status_panel.py — Resumen de estado en la barra lateral.

De un vistazo: de dónde salen los datos (archivo o Gramps Web), cuántas
personas tiene el árbol, qué IA está configurada y si hay avisos pendientes.

main.py reserva el hueco arriba de la barra lateral (``st.sidebar.container()``)
y lo rellena al final de la ejecución, cuando ya se conocen los avisos que
haya generado la página.
"""
from __future__ import annotations

import gzip
import re
from urllib.parse import urlparse

import streamlit as st

from translations import t

_PERSON_TAG = re.compile(rb"<person\b")


@st.cache_data(show_spinner=False, max_entries=4)
def _count_people_in_gramps(data: bytes) -> int | None:
    """Cuenta <person> en un .gramps (gzip o XML plano). Cacheado por contenido."""
    try:
        xml = gzip.decompress(data) if data[:2] == b"\x1f\x8b" else data
        return len(_PERSON_TAG.findall(xml))
    except Exception:
        return None


def _fmt_size(n: int) -> str:
    return f"{n / 1_048_576:.1f} MB" if n >= 1_048_576 else f"{max(1, n // 1024)} KB"


def source_line() -> str:
    ss = st.session_state
    if ss.get("gramps_web_connected"):
        url = ss.get("gramps_web_url_saved", "")
        host = urlparse(url).netloc or url or "?"
        parts = [t("status_source_api", host=host)]
        db = ss.get("_gramps_web_db_override")
        if db is not None and getattr(db, "persons", None) is not None:
            parts.append(t("status_people", n=len(db.persons)))
        from modules.shared.gramps_api_client import token_seconds_left
        left = token_seconds_left(ss.get("gramps_web_token", ""))
        if left is not None:
            parts.append(t("status_token_min", m=max(0, int(left // 60))))
        return " · ".join(parts)

    data = ss.get("shared_gramps_bytes")
    if data:
        name = ss.get("shared_gramps_name") or "árbol.gramps"
        line = t("status_source_file", name=name, size=_fmt_size(len(data)))
        n = _count_people_in_gramps(data)
        if n:
            line += " · " + t("status_people", n=n)
        return line
    return t("status_source_none")


def render_status(container, n_warnings: int) -> None:
    from modules.shared.llm_settings import llm_status_line
    with container:
        st.caption(f"**{t('status_title')}**  \n" + source_line() + "  \n" + llm_status_line()
                   + (f"  \n{t('status_warnings', n=n_warnings)}" if n_warnings else ""))
