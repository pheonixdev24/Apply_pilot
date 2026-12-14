import httpx

from app.models.bot import BotSettings


def generate_text(settings: BotSettings, prompt: str, *, system: str = "", timeout: float = 20.0) -> tuple[str | None, str]:
    """Generate text using an optional free/local LLM provider, returning (text_or_none, provider_used)."""
    provider = (settings.ai_provider or "local").strip().lower()
    if provider == "local":
        return None, "local"

    try:
        if provider == "ollama":
            base = (settings.ai_base_url or "http://localhost:11434").rstrip("/")
            model = settings.ai_model or "llama3.2"
            full_prompt = f"{system}\n\n{prompt}".strip() if system else prompt
            resp = httpx.post(
                f"{base}/api/generate",
                json={"model": model, "prompt": full_prompt, "stream": False},
                timeout=timeout,
            )
            resp.raise_for_status()
            text = (resp.json().get("response") or "").strip()
            return (text or None), ("ollama" if text else "local")

        if provider == "gemini":
            if not settings.ai_api_key:
                return None, "local"
            model = settings.ai_model or "gemini-2.0-flash"
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
            full_prompt = f"{system}\n\n{prompt}".strip() if system else prompt
            resp = httpx.post(
                url,
                params={"key": settings.ai_api_key},
                json={"contents": [{"parts": [{"text": full_prompt}]}]},
                timeout=timeout,
            )
            resp.raise_for_status()
            candidates = resp.json().get("candidates") or []
            parts = ((candidates[0].get("content") or {}).get("parts") or []) if candidates else []
            text = "".join(p.get("text", "") for p in parts).strip()
            return (text or None), ("gemini" if text else "local")

        if provider == "openai_compatible":
            base = (settings.ai_base_url or "").rstrip("/")
            if not base:
                return None, "local"
            model = settings.ai_model or "gpt-4o-mini"
            headers = {"Content-Type": "application/json"}
            if settings.ai_api_key:
                headers["Authorization"] = f"Bearer {settings.ai_api_key}"
            messages = []
            if system:
                messages.append({"role": "system", "content": system})
            messages.append({"role": "user", "content": prompt})
            resp = httpx.post(
                f"{base}/v1/chat/completions",
                headers=headers,
                json={"model": model, "messages": messages, "temperature": 0.3},
                timeout=timeout,
            )
            resp.raise_for_status()
            choices = resp.json().get("choices") or []
            text = ((choices[0].get("message") or {}).get("content") or "").strip() if choices else ""
            return (text or None), ("openai_compatible" if text else "local")
    except Exception:
        return None, "local"

    return None, "local"


def test_ai_connection(settings: BotSettings) -> tuple[bool, str, str]:
    """Check whether the configured AI provider responds cleanly."""
    provider = (settings.ai_provider or "local").strip().lower()
    if provider == "local":
        return True, "local", "Built-in offline engine is ready (zero cost, no API key required)."

    if provider == "gemini" and not settings.ai_api_key:
        return False, "gemini", "Gemini API key is missing. Add a free-tier key or switch to Local Offline."

    if provider == "openai_compatible" and not settings.ai_base_url:
        return False, "openai_compatible", "Base URL is required for OpenAI-compatible endpoints."

    text, used = generate_text(settings, "Reply with the single word: READY", timeout=12.0)
    if text and used == provider:
        return True, provider, f"Connected to {provider} ({settings.ai_model or 'default model'})."
    return False, provider, f"Could not reach {provider}. The bot will safely fall back to the local offline engine."
