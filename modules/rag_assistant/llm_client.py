from __future__ import annotations

import requests


def _chat_completion_local(
    messages: list[dict],
    base_url: str,
    model: str,
    max_tokens: int,
    temperature: float,
    timeout: int,
) -> str:
    url = base_url.rstrip("/") + "/chat/completions"
    payload = {
        "model": model,
        "messages": messages,
        "max_tokens": max_tokens,
        "temperature": temperature,
        "stream": False,
    }
    try:
        resp = requests.post(url, json=payload, timeout=timeout)
        resp.raise_for_status()
        data = resp.json()
        return data["choices"][0]["message"]["content"] or ""
    except requests.exceptions.ConnectionError:
        raise RuntimeError(f"No se pudo conectar al servidor LLM en {base_url}. ¿Está llama-swap activo?")
    except requests.exceptions.Timeout:
        raise RuntimeError(f"El servidor LLM tardó más de {timeout}s en responder.")
    except requests.exceptions.HTTPError as e:
        raise RuntimeError(f"Error HTTP {e.response.status_code}: {e.response.text[:200]}")
    except (KeyError, IndexError) as e:
        raise RuntimeError(f"Respuesta inesperada del LLM: {e}")


# Los modelos actuales de Claude piensan antes de responder y ese razonamiento
# cuenta dentro de max_tokens: con límites bajos (p. ej. 800) la respuesta puede
# quedarse vacía. Solo se factura lo generado, así que un tope alto no encarece.
_CLAUDE_MIN_MAX_TOKENS = 16000

# Reintento automático en el servidor con otro modelo si el solicitado declina
# la petición por política (beta). Haiku 5.5 no admite fallback.
_CLAUDE_FALLBACK_BETA = "server-side-fallback-2026-06-01"
_CLAUDE_FALLBACKS = {
    "claude-opus-5-5": "claude-opus-4-8",
    "claude-sonnet-5-5": "claude-sonnet-5",
}


def _chat_completion_claude(
    messages: list[dict],
    model: str,
    api_key: str,
    max_tokens: int,
    temperature: float,
    timeout: int,
) -> str:
    """
    Llamada a la Messages API de Anthropic.

    `temperature` se acepta por compatibilidad con los demás proveedores pero no
    se envía: los modelos actuales de Claude la rechazan con un error 400.
    """
    try:
        import anthropic
    except ImportError:
        raise RuntimeError("El paquete 'anthropic' no está instalado. Ejecuta: pip install anthropic")

    # La API recibe el system prompt aparte; se concatenan todos los mensajes system.
    system_parts = [
        str(m.get("content", "")) for m in messages
        if m.get("role") == "system" and m.get("content")
    ]
    conversation = [m for m in messages if m.get("role") != "system"]

    kwargs: dict = {
        "model": model,
        "max_tokens": max(int(max_tokens or 0), _CLAUDE_MIN_MAX_TOKENS),
        "messages": conversation,
    }
    if system_parts:
        kwargs["system"] = "\n\n".join(system_parts)

    client = anthropic.Anthropic(api_key=api_key, timeout=float(timeout))
    fallback_model = _CLAUDE_FALLBACKS.get(model)
    try:
        if fallback_model:
            response = client.beta.messages.create(
                betas=[_CLAUDE_FALLBACK_BETA],
                fallbacks=[{"model": fallback_model}],
                **kwargs,
            )
        else:
            response = client.messages.create(**kwargs)
    except anthropic.AuthenticationError:
        raise RuntimeError("API key de Anthropic inválida o expirada.")
    except anthropic.PermissionDeniedError:
        raise RuntimeError("La API key de Anthropic no tiene permiso para usar este modelo.")
    except anthropic.NotFoundError:
        raise RuntimeError(f"Modelo de Claude no encontrado: {model}")
    except anthropic.RateLimitError:
        raise RuntimeError("Límite de tasa de Anthropic alcanzado. Espera un momento y reintenta.")
    except anthropic.BadRequestError as e:
        raise RuntimeError(f"Petición rechazada por la API de Anthropic: {e.message}")
    except anthropic.APIStatusError as e:
        raise RuntimeError(f"Error de API Anthropic {e.status_code}: {e.message}")
    except anthropic.APITimeoutError:
        raise RuntimeError(f"Claude tardó más de {timeout}s en responder.")
    except anthropic.APIConnectionError:
        raise RuntimeError("No se pudo conectar con la API de Anthropic. Revisa la conexión a Internet.")

    if response.stop_reason == "refusal":
        raise RuntimeError("Claude ha declinado responder a esta petición.")

    # La respuesta puede incluir bloques de razonamiento u otros tipos: solo texto.
    text = "".join(getattr(b, "text", "") for b in response.content if getattr(b, "type", "") == "text")
    if not text.strip() and response.stop_reason == "max_tokens":
        raise RuntimeError("La respuesta de Claude se cortó por el límite de tokens antes de producir texto.")
    return text


def _chat_completion_openai_remote(
    messages: list[dict],
    model: str,
    api_key: str,
    max_tokens: int,
    temperature: float,
    timeout: int,
) -> str:
    url = "https://api.openai.com/v1/chat/completions"
    payload = {
        "model": model,
        "messages": messages,
        "max_tokens": max_tokens,
        "temperature": temperature,
        "stream": False,
    }
    headers = {"Authorization": f"Bearer {api_key}"}
    try:
        resp = requests.post(url, json=payload, headers=headers, timeout=timeout)
        resp.raise_for_status()
        data = resp.json()
        return data["choices"][0]["message"]["content"] or ""
    except requests.exceptions.ConnectionError:
        raise RuntimeError("No se pudo conectar a la API de OpenAI.")
    except requests.exceptions.Timeout:
        raise RuntimeError(f"La API de OpenAI tardó más de {timeout}s en responder.")
    except requests.exceptions.HTTPError as e:
        status = e.response.status_code
        if status == 401:
            raise RuntimeError("API key de OpenAI inválida o expirada.")
        elif status == 429:
            raise RuntimeError("Límite de tasa de OpenAI alcanzado. Espera un momento y reintenta.")
        raise RuntimeError(f"Error HTTP {status}: {e.response.text[:200]}")
    except (KeyError, IndexError) as e:
        raise RuntimeError(f"Respuesta inesperada de OpenAI: {e}")


def chat_completion(
    messages: list[dict],
    base_url: str,
    model: str,
    max_tokens: int = 1024,
    temperature: float = 0.3,
    timeout: int = 120,
    provider: str = "local",
    api_key: str | None = None,
) -> str:
    if provider == "claude":
        if not api_key:
            raise RuntimeError("Se requiere una API key para usar Claude API.")
        return _chat_completion_claude(messages, model, api_key, max_tokens, temperature, timeout)
    elif provider == "openai_remote":
        if not api_key:
            raise RuntimeError("Se requiere una API key para usar OpenAI API.")
        return _chat_completion_openai_remote(messages, model, api_key, max_tokens, temperature, timeout)
    else:
        return _chat_completion_local(messages, base_url, model, max_tokens, temperature, timeout)


def chat_completion_with_config(
    messages: list[dict],
    llm_cfg,
    max_tokens: int = 1024,
    temperature: float = 0.3,
) -> str:
    """Variante que acepta un LLMConfig en lugar de parámetros sueltos."""
    return chat_completion(
        messages,
        base_url=llm_cfg.base_url,
        model=llm_cfg.model,
        max_tokens=max_tokens,
        temperature=temperature,
        timeout=llm_cfg.timeout,
        provider=llm_cfg.provider,
        api_key=llm_cfg.api_key,
    )
