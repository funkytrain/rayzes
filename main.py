import streamlit as st
import requests as _requests
from translations import t, set_lang, get_lang, SUPPORTED_LANGS

st.set_page_config(page_title="Rayzes — Genealogía", layout="wide")
from modules.shared.theme import inject_theme_css
inject_theme_css()

if "_lang" not in st.session_state:
    st.session_state["_lang"] = "es"

_lang_display = st.sidebar.selectbox(
    t("lang_selector_label"),
    SUPPORTED_LANGS,
    index=SUPPORTED_LANGS.index("Español" if st.session_state["_lang"] == "es" else "English"),
    key="_lang_selector",
)
set_lang("es" if _lang_display == "Español" else "en")
# Hueco para el panel de estado: se rellena al final de la ejecución (sección 7),
# cuando ya se sabe qué ha cargado la página y si ha habido avisos.
_status_slot = st.sidebar.container()
st.sidebar.markdown("---")

SECTION_KEYS = ["general", "testigos", "consanguinidad", "adn", "migration", "family_completion", "investigacion", "export", "rag_assistant", "media_linker"]
SECTION_LABELS = [t("section_general"), t("section_testigos"), t("section_consanguinidad"), t("section_adn"), t("section_migration"), t("section_family_completion"), t("section_investigacion"), t("section_export"), t("section_rag_assistant"), t("section_media_linker")]

if "active_section_key" not in st.session_state:
    st.session_state["active_section_key"] = SECTION_KEYS[0]

_section_idx = SECTION_KEYS.index(st.session_state.get("active_section_key", SECTION_KEYS[0]))

active_section = st.session_state.get("active_section_key", SECTION_KEYS[0])

if active_section == "testigos":
    from modules.testigos import render_sidebar_upload, render_sidebar, render_page
elif active_section == "consanguinidad":
    from modules.consanguinidad import render_sidebar_upload, render_sidebar, render_page
elif active_section == "general":
    from modules.general import render_sidebar_upload, render_sidebar, render_page
elif active_section == "adn":
    from modules.adn import render_sidebar_upload, render_sidebar, render_page
elif active_section == "migration":
    from modules.migration import render_sidebar_upload, render_sidebar, render_page
elif active_section == "family_completion":
    from modules.family_completion import render_sidebar_upload, render_sidebar, render_page
elif active_section == "investigacion":
    from modules.investigacion import render_sidebar_upload, render_sidebar, render_page
elif active_section == "export":
    from modules.export import render_sidebar_upload, render_sidebar, render_page
elif active_section == "rag_assistant":
    from modules.rag_assistant import render_sidebar_upload, render_sidebar, render_page
elif active_section == "media_linker":
    from modules.media_linker import render_sidebar_upload, render_sidebar, render_page

# ── 0. Renovar el token de Gramps Web antes de que caduque ───────────────────
# (antes de cualquier módulo: Testigos puede descargar el árbol en el paso 1)
_GWEB_SESSION_KEYS = ("gramps_web_token", "gramps_web_refresh_token", "gramps_web_connected",
                      "gramps_web_db_cache", "_gramps_web_db_override", "tst_gramps_xml_path",
                      "gramps_web_url_saved")
_GWEB_REFRESH_MARGIN_S = 300

if st.session_state.get("gramps_web_connected"):
    from modules.shared.gramps_api_client import (
        refresh_access_token as _refresh_access_token, token_seconds_left as _token_seconds_left,
    )
    _left = _token_seconds_left(st.session_state.get("gramps_web_token", ""))
    if _left is not None and _left < _GWEB_REFRESH_MARGIN_S:
        _refresh = st.session_state.get("gramps_web_refresh_token", "")
        _api_url_r = st.session_state.get("gramps_web_url_saved", "")
        try:
            if not _refresh:
                raise RuntimeError("sin refresh_token")
            st.session_state["gramps_web_token"] = _refresh_access_token(_api_url_r, _refresh)
        except Exception:
            # Sin renovación posible: desconectar limpiamente y avisar,
            # en lugar de dejar que cada módulo falle con un 401.
            for _k in _GWEB_SESSION_KEYS:
                st.session_state.pop(_k, None)
            st.session_state["_gweb_session_expired"] = True

# 1. File upload del módulo activo
render_sidebar_upload()

# ── 2. Gramps Web API — widget de conexión ───────────────────────────────────
from modules.shared.gramps_api_client import get_tokens as _get_tokens, fetch_gramps_db as _fetch_gramps_db

st.sidebar.markdown("---")
_is_connected = bool(st.session_state.get("gramps_web_connected"))
with st.sidebar.expander(t("gramps_web_expander_label"),
                         expanded=bool(st.session_state.get("_gweb_session_expired"))):
    if st.session_state.get("_gweb_session_expired") and not _is_connected:
        st.warning(t("gramps_web_session_expired"))
    if _is_connected:
        st.success(t("gramps_web_status_connected",
                     url=st.session_state.get("gramps_web_url_saved", st.session_state.get("gramps_web_url", ""))))
        _disconnect_clicked = st.button(t("gramps_web_disconnect_btn"),
                                        key="_gweb_disconnect", type="primary")
        _connect_clicked = False
        _pwd = ""
    else:
        st.text_input(t("gramps_web_url_label"), key="gramps_web_url",
                      placeholder="http://192.168.1.x:5000")
        st.text_input(t("gramps_web_user_label"), key="_gramps_web_username_input")
        _pwd = st.text_input(t("gramps_web_pwd_label"), type="password",
                             key="_gramps_web_pwd_input")
        _connect_clicked = st.button(t("gramps_web_connect_btn"),
                                     key="_gweb_connect", type="primary")
        _disconnect_clicked = False

    if _connect_clicked:
        _url = (st.session_state.get("gramps_web_url") or "").strip()
        _usr = (st.session_state.get("_gramps_web_username_input") or "").strip()
        _pw  = _pwd
        if _url and _usr and _pw:
            try:
                with st.spinner(t("gramps_web_connecting")):
                    _token, _refresh_tok = _get_tokens(_url, _usr, _pw)
                st.session_state["gramps_web_token"] = _token
                st.session_state["gramps_web_refresh_token"] = _refresh_tok
                st.session_state.pop("_gweb_session_expired", None)
                st.session_state["gramps_web_connected"] = True
                st.session_state["gramps_web_db_cache"] = None
                st.session_state["gramps_web_url_saved"] = _url
                if "_gramps_web_pwd_input" in st.session_state:
                    del st.session_state["_gramps_web_pwd_input"]
                st.rerun()
            except _requests.HTTPError as _e:
                st.error(t("gramps_web_auth_error", e=_e))
            except (_requests.ConnectionError, _requests.Timeout):
                st.error(t("gramps_web_conn_error"))
        else:
            st.warning(t("gramps_web_fill_all"))

    if _disconnect_clicked:
        for _k in _GWEB_SESSION_KEYS:
            st.session_state.pop(_k, None)
        st.rerun()

# ── Cargar GrampsDB desde API si hay conexión activa ─────────────────────────
if st.session_state.get("gramps_web_connected"):
    _cached_db = st.session_state.get("gramps_web_db_cache")
    if _cached_db is None:
        _api_url   = st.session_state.get("gramps_web_url_saved", st.session_state.get("gramps_web_url", ""))
        _api_token = st.session_state.get("gramps_web_token", "")
        if _api_url and _api_token:
            try:
                with st.spinner(t("gramps_web_connecting")):
                    _cached_db = _fetch_gramps_db(_api_url, _api_token)
                st.session_state["gramps_web_db_cache"] = _cached_db
            except Exception as _fetch_err:
                st.error(t("gramps_web_fetch_error"))
                st.exception(_fetch_err)
    if _cached_db is not None:
        st.session_state["_gramps_web_db_override"] = _cached_db
else:
    st.session_state.pop("_gramps_web_db_override", None)

# ── 2b. Configuración LLM — panel único compartido por todos los módulos ─────
from modules.shared.llm_settings import render_llm_settings_sidebar
render_llm_settings_sidebar()

# ── 3. Selector de sección ────────────────────────────────────────────────────
st.sidebar.markdown("---")

# Solo corregir el valor del radio si el texto guardado no pertenece a la lista actual
# (ocurre tras cambio de idioma). En navegación normal no tocamos el session_state del widget.
_current_radio_val = st.session_state.get("_section_radio", "")
if _current_radio_val not in SECTION_LABELS:
    st.session_state["_section_radio"] = SECTION_LABELS[_section_idx]

selected_label = st.sidebar.radio(
    t("sidebar_section_label"),
    SECTION_LABELS,
    index=_section_idx,
    key="_section_radio",
)
_new_active = SECTION_KEYS[SECTION_LABELS.index(selected_label)] if selected_label in SECTION_LABELS else SECTION_KEYS[_section_idx]
if _new_active != active_section:
    st.session_state["active_section_key"] = _new_active
    st.rerun()

# ── 4. Controles de subsección del módulo activo ──────────────────────────────
render_sidebar()

# ── 5. Backup / Restore de datos de usuario ──────────────────────────────────
import datetime as _dt
from modules.shared import backup as _backup
from modules.shared import paths as _paths

st.sidebar.markdown("---")
with st.sidebar.expander(t("backup_expander_label"), expanded=False):
    # ── Exportar ──────────────────────────────────────────────────────────────
    # El ZIP se prepara bajo demanda: construirlo en cada recarga releía y
    # comprimía varios MB de JSON en cada interacción con cualquier página.
    st.caption(t("backup_export_caption"))
    if st.button(t("backup_prepare_btn"), key="_backup_prepare"):
        _zip_bytes, _zip_names = _backup.build_backup_zip(_paths.DATA_DIR)
        st.session_state["_backup_zip"] = {
            "bytes": _zip_bytes, "names": _zip_names,
            "file_name": f"rayzes_backup_{_dt.datetime.now().strftime('%Y%m%d-%H%M')}.zip",
        }
    _prepared = st.session_state.get("_backup_zip")
    if _prepared:
        st.caption(t("backup_prepared_info", n=len(_prepared["names"]),
                     size=f"{len(_prepared['bytes']) / 1024 / 1024:.1f}"))
        st.download_button(
            label=t("backup_download_btn"),
            data=_prepared["bytes"],
            file_name=_prepared["file_name"],
            mime="application/zip",
            key="_backup_download",
            on_click="ignore",
        )

    st.markdown("---")

    # ── Importar ──────────────────────────────────────────────────────────────
    st.caption(t("backup_import_caption"))
    _uploaded_backup = st.file_uploader(t("backup_upload_label"), type=["zip"], key="_backup_upload")
    if _uploaded_backup is not None and st.button(t("backup_restore_btn"), key="_backup_restore", type="primary"):
        try:
            _rep = _backup.restore_backup_zip(_uploaded_backup.getvalue(), _paths.DATA_DIR, _paths.BACKUPS_DIR)
            st.session_state["_backup_restore_report"] = _rep
            st.session_state.pop("_backup_zip", None)   # el ZIP preparado ya no refleja el estado
            st.rerun()   # para que todos los módulos relean los datos restaurados
        except Exception as _e:
            st.error(t("backup_restore_error", e=_e))

    # El informe se guarda en session_state para que sobreviva al st.rerun()
    _rep = st.session_state.get("_backup_restore_report")
    if _rep is not None:
        if _rep.restored:
            st.success(t("backup_restored", n=len(_rep.restored), names=", ".join(_rep.restored)))
        else:
            st.warning(t("backup_nothing_restored"))
        if _rep.safety_copy:
            st.caption(t("backup_safety_copy", path=_rep.safety_copy))
        if _rep.invalid:
            st.error(t("backup_restore_invalid_json", names=", ".join(_rep.invalid)))
        if _rep.skipped:
            st.warning(t("backup_skipped", names=", ".join(_rep.skipped)))
        if st.button(t("json_corrupt_dismiss"), key="_backup_report_dismiss"):
            st.session_state.pop("_backup_restore_report", None)
            st.rerun()

from modules.shared.app_context import build_app_context
from modules.shared.diagnostics import get_events as _diag_events, clear_events as _diag_clear
from modules.shared.json_store import pop_corruption_events as _pop_corruption_events
from modules.shared.status_panel import render_status as _render_status


def _render_sidebar_footer() -> None:
    # ── 6. Avisos de ficheros JSON ilegibles (apartados por json_store) ──────
    _new_corruption = _pop_corruption_events()
    if _new_corruption:
        st.session_state.setdefault("_json_corruption_events", []).extend(_new_corruption)
    if st.session_state.get("_json_corruption_events"):
        with st.sidebar:
            st.markdown("---")
            st.markdown(f"**{t('json_corrupt_title')}**")
            for _ev in st.session_state["_json_corruption_events"]:
                if _ev.get("backup"):
                    st.error(t("json_corrupt_detail", path=_ev["path"], error=_ev["error"], backup=_ev["backup"]))
                else:
                    st.error(t("json_corrupt_detail_nobackup", path=_ev["path"], error=_ev["error"]))
            if st.button(t("json_corrupt_dismiss"), key="_json_corrupt_dismiss"):
                st.session_state.pop("_json_corruption_events", None)
                st.rerun()

    # ── 6b. Funciones que fallaron sin romper la página (diagnostics) ────────
    _events = _diag_events()
    if _events:
        with st.sidebar:
            st.markdown("---")
            with st.expander(t("diag_title", n=len(_events)), expanded=False):
                st.caption(t("diag_caption"))
                for _ev in reversed(_events):
                    _times = t("diag_times", n=_ev["count"]) if _ev["count"] > 1 else ""
                    st.markdown(t("diag_item", feature=_ev["feature"], ts=_ev["ts"],
                                  times=_times, error=_ev["error"]))
                st.button(t("json_corrupt_dismiss"), key="_diag_dismiss", on_click=_diag_clear)

    # ── 7. Panel de estado (arriba de la barra lateral) ──────────────────────
    _n_warn = len(_events) + len(st.session_state.get("_json_corruption_events") or [])
    _render_status(_status_slot, _n_warn)


# try/finally: muchos módulos llaman a st.stop() cuando falta el árbol, lo que
# antes impedía mostrar los avisos de abajo y ahora además el panel de estado.
try:
    render_page(build_app_context())
finally:
    _render_sidebar_footer()
