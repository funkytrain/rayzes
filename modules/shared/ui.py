"""Componentes de interfaz reutilizables (estilo editorial de Rayzes).

- ``section_header``: título de página/sección con icono y subtítulo opcionales.
- ``card``: bloque con borde (context manager) con cabecera opcional.

Son envoltorios finos sobre ``st.header/subheader/caption/container`` para que
todos los módulos compartan jerarquía y aspecto. El color y el borde salen del
tema (``.streamlit/config.toml``) y de ``modules/shared/theme.py``.
"""
from __future__ import annotations

from contextlib import contextmanager
from typing import Iterator

import streamlit as st

from modules.shared.theme import GRID, INK


# Iconos Material de cada módulo (menú lateral y título de su página principal).
SECTION_ICONS = {
    "general": ":material/dashboard:",
    "testigos": ":material/groups:",
    "consanguinidad": ":material/account_tree:",
    "adn": ":material/biotech:",
    "migration": ":material/public:",
    "family_completion": ":material/family_restroom:",
    "investigacion": ":material/manage_search:",
    "export": ":material/ios_share:",
    "rag_assistant": ":material/auto_awesome:",
    "media_linker": ":material/add_photo_alternate:",
}


def _label(title: str, icon: str | None) -> str:
    """Antepone un icono (``:material/nombre:`` o emoji) al título."""
    return f"{icon} {title}" if icon else title


def section_header(
    title: str,
    subtitle: str | None = None,
    *,
    icon: str | None = None,
    level: int = 1,
    help: str | None = None,
) -> None:
    """Cabecera de sección.

    ``level=0`` título de página (``st.title``), ``level=1`` sección
    (``st.header``) y ``level=2`` sub-sección (``st.subheader``).
    ``subtitle`` se muestra como texto secundario debajo.
    """
    text = _label(title, icon)
    if level <= 0:
        st.title(text, help=help)
    elif level == 1:
        st.header(text, help=help)
    else:
        st.subheader(text, help=help)
    if subtitle:
        st.caption(subtitle)


@contextmanager
def card(
    title: str | None = None,
    subtitle: str | None = None,
    *,
    icon: str | None = None,
    key: str | None = None,
) -> Iterator[None]:
    """Bloque con borde. Uso::

        with card(t("sub_reciprocidad"), icon=":material/swap_horiz:"):
            st.dataframe(df)

    La cabecera (si hay ``title``) es de nivel 2.
    """
    with st.container(border=True, key=key):
        if title:
            section_header(title, subtitle, icon=icon, level=2)
        elif subtitle:
            st.caption(subtitle)
        yield


def plotly_chart(fig, **kwargs) -> None:
    """``st.plotly_chart`` con colores de texto/ejes legibles sobre el tema crema.

    El tema "streamlit" de Plotly aplica un gris claro a ejes y leyendas; aquí se
    fuerza tinta oscura y rejilla suave. Respeta lo que el gráfico ya fije
    explícitamente en sus trazos (colores de marca).
    """
    fig.update_layout(font=dict(color=INK))
    fig.update_xaxes(tickfont=dict(color=INK), title_font=dict(color=INK),
                     gridcolor=GRID, linecolor=GRID, zerolinecolor=GRID)
    fig.update_yaxes(tickfont=dict(color=INK), title_font=dict(color=INK),
                     gridcolor=GRID, linecolor=GRID, zerolinecolor=GRID)
    kwargs.setdefault("use_container_width", True)
    st.plotly_chart(fig, **kwargs)
