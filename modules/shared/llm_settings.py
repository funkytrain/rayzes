"""
Configuración LLM unificada — un único panel en la barra lateral (main.py)
compartido por todos los módulos.

Problemas que resuelve:
- Antes cada módulo dibujaba su propio panel (o ninguno) usando como `key`
  de widget las mismas claves que leían los demás (`rag_llm_provider`,
  `rag_llm_model`, `rag_llm_api_key`...). Streamlit borra el estado de un
  widget que no se dibuja en una ejecución, así que al cambiar de módulo la
  configuración volvía a "local" y había que reintroducir la API key.
- Al cambiar de proveedor se conservaba el modelo anterior (p. ej. se podía
  enviar un modelo de Claude al servidor local).

Diseño:
- Las claves `rag_llm_*` (las que leen todos los módulos y AppContext) son
  ahora claves "persistentes" que NUNCA se usan como key de widget.
- Los widgets usan claves propias (`_w_llm_*`) y copian su valor a las
  persistentes en on_change.
- Modelo y API key se recuerdan por proveedor (`llm_model__<prov>`,
  `llm_api_key__<prov>`); `rag_llm_model` / `rag_llm_api_key` reflejan
  siempre el proveedor activo.
- Las API keys pueden venir de variables de entorno (ANTHROPIC_API_KEY,
  OPENAI_API_KEY) o de .streamlit/secrets.toml, y nunca se escriben a disco.
- Proveedor, modelos, URL y timeout (sin claves) se guardan en
  data/llm_settings.json para sobrevivir a reinicios.
"""

from __future__ import annotations

import os
import time
from pathlib import Path

import streamlit as st

from translations import t

# ── Claves persistentes leídas por los módulos ───────────────────────────────
K_PROVIDER = "rag_llm_provider"
K_BASE_URL = "rag_llm_base_url"
K_MODEL = "rag_llm_model"
K_API_KEY = "rag_llm_api_key"
K_TIMEOUT = "rag_llm_timeout"

PROVIDERS = ["local", "claude", "openai_remote"]
CLAUDE_MODELS = ["claude-opus-5-5", "claude-sonnet-5-5", "claude-haiku-5-5"]
DEFAULT_MODELS = {
    "local": "qwen3-14b",
    "claude": CLAUDE_MODELS[0],
    "openai_remote": "gpt-4o",
}
DEFAULT_BASE_URL = "http://127.0.0.1:9292/v1"
DEFAULT_TIMEOUT = 300
ENV_API_KEYS = {"claude": "ANTHROPIC_API_KEY", "openai_remote": "OPENAI_API_KEY"}

from modules.shared.paths import LLM_SETTINGS_FILE as SETTINGS_FILE
_PERSISTED_KEYS = [K_PROVIDER, K_BASE_URL, K_TIMEOUT] + [f"llm_model__{p}" for p in PROVIDERS]


def _model_key(provider: str) -> str:
    return f"llm_model__{provider}"


def _api_key_key(provider: str) -> str:
    return f"llm_api_key__{provider}"


def _external_api_key(provider: str) -> str:
    """API key desde variable de entorno o st.secrets (vacío si no hay)."""
    env_name = ENV_API_KEYS.get(provider)
    if not env_name:
        return ""
    val = os.environ.get(env_name, "")
    if val:
        return val
    try:
        return str(st.secrets.get(env_name, "") or "")
    except Exception:  # sin secrets.toml, Streamlit lanza al acceder
        return ""


# ── Inicialización y sincronización ───────────────────────────────────────────

def ensure_llm_defaults() -> None:
    """Rellena la configuración (disco → defaults) y sincroniza las claves activas."""
    ss = st.session_state
    if not ss.get("_llm_settings_loaded"):
        from modules.shared.json_store import read_json
        saved = read_json(SETTINGS_FILE, default={}, expected_type=dict)
        for k in _PERSISTED_KEYS:
            if k in saved and k not in ss:
                ss[k] = saved[k]
        # Compatibilidad: sesiones con el modelo antiguo guardado en rag_llm_model
        prov_old = ss.get(K_PROVIDER)
        if prov_old in PROVIDERS and ss.get(K_MODEL) and _model_key(prov_old) not in ss:
            ss[_model_key(prov_old)] = ss[K_MODEL]
        if prov_old in ENV_API_KEYS and ss.get(K_API_KEY) and _api_key_key(prov_old) not in ss:
            ss[_api_key_key(prov_old)] = ss[K_API_KEY]
        ss["_llm_settings_loaded"] = True

    if ss.get(K_PROVIDER) not in PROVIDERS:
        ss[K_PROVIDER] = "local"
    ss.setdefault(K_BASE_URL, DEFAULT_BASE_URL)
    try:
        ss[K_TIMEOUT] = min(600, max(60, int(ss.get(K_TIMEOUT, DEFAULT_TIMEOUT))))
    except (TypeError, ValueError):
        ss[K_TIMEOUT] = DEFAULT_TIMEOUT
    for p in PROVIDERS:
        if not ss.get(_model_key(p)):
            ss[_model_key(p)] = DEFAULT_MODELS[p]
    # Modelos de Claude retirados del selector → modelo por defecto actual
    if ss[_model_key("claude")] not in CLAUDE_MODELS:
        ss[_model_key("claude")] = DEFAULT_MODELS["claude"]
    _sync_active()


def _sync_active() -> None:
    ss = st.session_state
    prov = ss[K_PROVIDER]
    ss[K_MODEL] = ss[_model_key(prov)]
    if prov in ENV_API_KEYS:
        ss[K_API_KEY] = ss.get(_api_key_key(prov)) or _external_api_key(prov)
    else:
        ss[K_API_KEY] = ""


def _save_settings() -> None:
    from modules.shared.json_store import write_json
    ss = st.session_state
    try:
        write_json(SETTINGS_FILE, {k: ss[k] for k in _PERSISTED_KEYS if k in ss})
    except OSError:
        pass  # no es crítico: solo se pierde la preferencia entre reinicios


def _on_widget_change(widget_key: str, target_key: str) -> None:
    st.session_state[target_key] = st.session_state[widget_key]
    st.session_state.pop("_llm_last_test", None)
    _sync_active()
    _save_settings()


def _bind(widget_key: str, target_key: str) -> dict:
    """Inicializa el widget desde la clave persistente y devuelve kwargs on_change."""
    if widget_key not in st.session_state:
        st.session_state[widget_key] = st.session_state.get(target_key)
    return {"key": widget_key, "on_change": _on_widget_change, "args": (widget_key, target_key)}


# ── Lectura para módulos ──────────────────────────────────────────────────────

def provider_label(provider: str) -> str:
    return {
        "local": t("rag_provider_local"),
        "claude": t("rag_provider_claude"),
        "openai_remote": t("rag_provider_openai"),
    }.get(provider, provider)


def is_llm_configured() -> bool:
    """True si el proveedor activo tiene lo necesario (URL o API key)."""
    ss = st.session_state
    if ss.get(K_PROVIDER, "local") == "local":
        return bool(ss.get(K_BASE_URL))
    return bool(ss.get(K_API_KEY))


# ── Panel ─────────────────────────────────────────────────────────────────────

def render_llm_settings_sidebar() -> None:
    """Panel único de configuración LLM (expander en la barra lateral)."""
    ensure_llm_defaults()
    ss = st.session_state

    with st.sidebar.expander(t("llm_expander_label"), expanded=False):
        st.selectbox(
            t("rag_sidebar_provider"), PROVIDERS, format_func=provider_label,
            **_bind("_w_llm_provider", K_PROVIDER),
        )
        prov = ss[K_PROVIDER]

        if prov == "local":
            st.text_input(t("rag_sidebar_llm_url"), **_bind("_w_llm_base_url", K_BASE_URL))
            st.text_input(t("rag_sidebar_model"), **_bind("_w_llm_model__local", _model_key("local")))
        else:
            env_name = ENV_API_KEYS[prov]
            st.text_input(
                t("rag_sidebar_api_key"), type="password",
                help=t("llm_api_key_help", env=env_name),
                **_bind(f"_w_llm_api_key__{prov}", _api_key_key(prov)),
            )
            if not ss.get(_api_key_key(prov)) and _external_api_key(prov):
                st.caption(t("llm_api_key_from_env", env=env_name))
            if prov == "claude":
                st.selectbox(t("rag_sidebar_model"), CLAUDE_MODELS,
                             **_bind("_w_llm_model__claude", _model_key("claude")))
            else:
                st.text_input(t("rag_sidebar_model"),
                              **_bind("_w_llm_model__openai_remote", _model_key("openai_remote")))

        st.slider(t("rag_sidebar_timeout"), 60, 600, step=30, **_bind("_w_llm_timeout", K_TIMEOUT))

        if st.button(t("llm_test_btn"), key="_llm_test_btn"):
            ss["_llm_last_test"] = test_connection()

        last = ss.get("_llm_last_test")
        if last:
            if last["ok"]:
                st.success(t("llm_test_ok", secs=last["secs"]))
            else:
                st.error(t("llm_test_fail", e=last["error"]))

    _sync_active()


def llm_status_line() -> str:
    """Una línea con el proveedor y modelo activos (para el panel de estado)."""
    ensure_llm_defaults()
    ss = st.session_state
    status = "🟢" if is_llm_configured() else "⚪"
    return t("llm_status_caption", status=status,
             provider=provider_label(ss[K_PROVIDER]), model=ss[K_MODEL])


def test_connection() -> dict:
    """Envía un mensaje mínimo al proveedor activo. Devuelve {ok, secs, error}."""
    from modules.rag_assistant.llm_client import chat_completion
    ss = st.session_state
    start = time.monotonic()
    try:
        chat_completion(
            [{"role": "user", "content": "Responde únicamente: OK"}],
            base_url=ss[K_BASE_URL], model=ss[K_MODEL], max_tokens=16,
            timeout=min(int(ss[K_TIMEOUT]), 60),
            provider=ss[K_PROVIDER], api_key=ss.get(K_API_KEY) or None,
        )
        return {"ok": True, "secs": round(time.monotonic() - start, 1), "error": ""}
    except Exception as e:
        return {"ok": False, "secs": None, "error": str(e)[:300]}
