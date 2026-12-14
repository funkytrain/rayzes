"""CSS global de Rayzes (estilo sobrio/editorial).

El grueso del aspecto (colores, tipografías, radios) vive en
``.streamlit/config.toml``. Aquí solo van los retoques que el tema no cubre.
Se mantiene corto a propósito: depende de selectores estables (data-testid).
"""
import streamlit as st

# ── Paleta para gráficos sobre el papel crema (#FBF8F1) ──────────────────────
# Todos los colores de marca (barras, líneas, puntos) tienen contraste >= 3:1
# con el fondo; las escalas continuas NO empiezan en blanco/pastel.
INK = "#2B2620"
GRID = "#E4D9C0"
SEQUENTIAL = [[0.0, "#A9742F"], [0.5, "#8C2F1B"], [1.0, "#3A0F0F"]]   # arena → teja → granate
DIVERGING = [[0.0, "#2E7D32"], [0.5, "#B7791F"], [1.0, "#B3261E"]]    # verde → ámbar → rojo
QUALITATIVE = ["#7A2E2E", "#2F5D8A", "#3F7D58", "#B7791F",
               "#6B4E9B", "#A5472F", "#2B7A78", "#6B6B2E"]

_CSS = """
<style>
/* Títulos: filete fino bajo el h1/h2, aire editorial */
h1 { letter-spacing: -0.01em; padding-bottom: .35rem; border-bottom: 1px solid #D9CFBA; }
h2, h3 { letter-spacing: -0.005em; }

/* Contenedor principal algo más estrecho de márgenes y con respiro arriba */
[data-testid="stMainBlockContainer"] { padding-top: 2.5rem; }

/* Métricas como fichas de archivo */
[data-testid="stMetric"] {
    background: #F6F0E2; border: 1px solid #D9CFBA; border-left: 3px solid #7A2E2E;
    border-radius: 4px; padding: .7rem .9rem;
}
/* Valor de métrica: más compacto y sin recortar con "…" (fechas, textos largos) */
[data-testid="stMetricValue"] { font-size: 1.8rem; line-height: 1.25; }
[data-testid="stMetricValue"] > div { overflow: visible; text-overflow: clip; white-space: normal; overflow-wrap: anywhere; }
[data-testid="stMetricLabel"] { text-transform: uppercase; letter-spacing: .06em; font-size: .72rem; }

/* Expanders y contenedores con borde: papel ligeramente más oscuro, sin sombra */
[data-testid="stExpander"] details { background: #F6F0E2; border-color: #D9CFBA; }
[data-testid="stVerticalBlockBorderWrapper"] { border-color: #D9CFBA; }

/* Pestañas: subrayado granate en la activa */
button[data-baseweb="tab"][aria-selected="true"] { color: #7A2E2E; }

/* Botones: sin degradados, borde fino */
.stButton > button, .stDownloadButton > button { border-radius: 4px; font-weight: 500; }
.stButton > button p, .stDownloadButton > button p { white-space: nowrap; }

/* Barra lateral: separadores más discretos */
[data-testid="stSidebar"] hr { border-color: #D2C6AB; margin: .8rem 0; }

/* Menú de secciones (st.page_link): ítem activo con barra granate */
[data-testid="stSidebar"] [data-testid="stPageLink-NavLink"] { border-radius: 4px; }
[data-testid="stSidebar"] [data-testid="stPageLink-NavLink"][aria-current="page"] {
    background: #E4D9C0; border-left: 3px solid #7A2E2E; font-weight: 600;
}

/* Tablas / dataframes con borde fino */
[data-testid="stDataFrame"] { border: 1px solid #D9CFBA; border-radius: 4px; }
</style>
"""


def inject_theme_css() -> None:
    st.markdown(_CSS, unsafe_allow_html=True)
