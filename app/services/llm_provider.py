"""
app/services/llm_provider.py — Phase 3D

Provider abstraction for the AI Farm Advisor assistant.

Supported providers (set via LLM_PROVIDER in .env):
  - deterministic  — no LLM call; returns None so assistant_service uses its
                     grounded deterministic reply (default, safe)
  - mock           — backward-compatible alias for deterministic
  - openai         — delegates to existing LLMClient OpenAI path
  - anthropic      — delegates to existing LLMClient Anthropic path
  - gemini         — Google Generative AI (google-generativeai package,
                     lazy import; gracefully falls back if missing/key absent)

INVARIANT: This module never raises an exception to the caller.
           On any failure it returns None and the assistant uses the
           deterministic fallback.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Any, Dict, List, Optional

from app.core.config import settings

log = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Result type
# ---------------------------------------------------------------------------

@dataclass
class LLMProviderResult:
    answer: str
    provider: str           # "deterministic" | "openai" | "anthropic" | "gemini"
    model: str
    mocked: bool = False
    fallback_reason: Optional[str] = None


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _is_deterministic(provider: str) -> bool:
    """Both 'deterministic' and 'mock' skip the LLM for the assistant path."""
    return provider.lower() in {"deterministic", "mock", ""}


def _effective_provider() -> str:
    return (settings.LLM_PROVIDER or "deterministic").lower()


# ---------------------------------------------------------------------------
# OpenAI path  (reuses existing LLMClient)
# ---------------------------------------------------------------------------

async def _call_openai(
    messages: List[Dict[str, str]],
    context: Dict[str, Any],
) -> Optional[LLMProviderResult]:
    api_key = settings.LLM_API_KEY or settings.OPENAI_API_KEY
    if not api_key:
        log.warning("[llm_provider] openai selected but no API key found — falling back to deterministic")
        return None
    try:
        from app.services.llm_client import LLMClient
        client = LLMClient(provider="openai", api_key=api_key, model=settings.LLM_MODEL)
        raw = await client._generate_openai_response(messages)
        return LLMProviderResult(
            answer=raw["text"],
            provider="openai",
            model=raw.get("model", settings.LLM_MODEL),
            mocked=False,
        )
    except Exception as exc:
        log.warning("[llm_provider] OpenAI call failed: %s — falling back", exc)
        return None


# ---------------------------------------------------------------------------
# Anthropic path  (reuses existing LLMClient)
# ---------------------------------------------------------------------------

async def _call_anthropic(
    messages: List[Dict[str, str]],
    context: Dict[str, Any],
) -> Optional[LLMProviderResult]:
    api_key = settings.LLM_API_KEY or settings.ANTHROPIC_API_KEY
    if not api_key:
        log.warning("[llm_provider] anthropic selected but no API key found — falling back to deterministic")
        return None
    try:
        from app.services.llm_client import LLMClient
        client = LLMClient(provider="anthropic", api_key=api_key, model=settings.LLM_MODEL)
        raw = await client._generate_anthropic_response(messages)
        return LLMProviderResult(
            answer=raw["text"],
            provider="anthropic",
            model=raw.get("model", settings.LLM_MODEL),
            mocked=False,
        )
    except Exception as exc:
        log.warning("[llm_provider] Anthropic call failed: %s — falling back", exc)
        return None


# ---------------------------------------------------------------------------
# Gemini path  (google-generativeai, lazy import)
# ---------------------------------------------------------------------------

async def _call_gemini(
    messages: List[Dict[str, str]],
    context: Dict[str, Any],
) -> Optional[LLMProviderResult]:
    log.info("[llm_provider] Gemini provider path reached")
    api_key = settings.GEMINI_API_KEY
    if not api_key:
        log.info("[llm_provider] Deterministic fallback will be used because Gemini API key is missing")
        log.warning("[llm_provider] gemini selected but GEMINI_API_KEY not set — falling back to deterministic")
        return None

    try:
        import google.generativeai as genai  # type: ignore[import]
    except ImportError:
        log.warning(
            "[llm_provider] google-generativeai not installed "
            "(pip install google-generativeai) — falling back to deterministic"
        )
        return None

    model_name = settings.GEMINI_MODEL or "gemini-2.0-flash"
    log.info("[llm_provider] Calling Gemini provider with model '%s'", model_name)

    try:
        genai.configure(api_key=api_key)

        # Convert messages to Gemini format:
        # system → prepend to first user message; others → contents list
        system_parts: List[str] = []
        contents: List[Dict[str, Any]] = []

        for msg in messages:
            role = msg.get("role", "user")
            content = msg.get("content", "")
            if role == "system":
                system_parts.append(content)
            elif role == "assistant":
                contents.append({"role": "model", "parts": [{"text": content}]})
            else:
                contents.append({"role": "user", "parts": [{"text": content}]})

        # Prepend system content to the first user message (Gemini pattern)
        if system_parts and contents:
            system_text = "\n\n".join(system_parts)
            first = contents[0]
            if first.get("role") == "user":
                first["parts"][0]["text"] = system_text + "\n\n" + first["parts"][0]["text"]
        elif system_parts:
            # No user message yet — create one carrying the system prompt
            contents = [{"role": "user", "parts": [{"text": "\n\n".join(system_parts)}]}]

        model = genai.GenerativeModel(model_name)
        response = await model.generate_content_async(
            contents,
            generation_config=genai.types.GenerationConfig(
                temperature=0.2,
                max_output_tokens=600,
            ),
        )
        answer = response.text.strip() if hasattr(response, "text") else ""
        if not answer:
            log.info("[llm_provider] Deterministic fallback will be used because Gemini returned an empty response")
            log.warning("[llm_provider] Gemini returned empty response — falling back")
            return None

        log.info("[llm_provider] Gemini provider returned a response")
        return LLMProviderResult(
            answer=answer,
            provider="gemini",
            model=model_name,
            mocked=False,
        )

    except Exception as exc:
        log.info("[llm_provider] Deterministic fallback will be used because Gemini call failed")
        log.warning("[llm_provider] Gemini call failed: %s — falling back", exc)
        return None


# ---------------------------------------------------------------------------
# Public entry point
# ---------------------------------------------------------------------------

async def generate_farm_response(
    system_prompt: str,
    conversation_history: List[Dict[str, str]],
    user_message: str,
    context: Dict[str, Any],
) -> Optional[LLMProviderResult]:
    """
    Call the configured LLM provider with a grounded system prompt,
    conversation history, and the latest user message.

    Returns:
        ``LLMProviderResult`` with the LLM answer, or ``None`` if the
        provider is deterministic / mock, or if the call fails for any reason.

        The caller (``assistant_service``) falls back to the grounded
        deterministic reply when this returns ``None``.
    """
    provider = _effective_provider()
    log.info("[llm_provider] Selected provider: %s", provider)

    # Deterministic / mock → skip LLM entirely
    if _is_deterministic(provider):
        log.info("[llm_provider] Deterministic fallback selected; skipping external LLM call")
        return None

    # Build the full message list: system + history + current user message
    messages: List[Dict[str, str]] = (
        [{"role": "system", "content": system_prompt}]
        + conversation_history
        + [{"role": "user", "content": user_message}]
    )

    if provider == "openai":
        return await _call_openai(messages, context)

    if provider == "anthropic":
        return await _call_anthropic(messages, context)

    if provider == "gemini":
        return await _call_gemini(messages, context)

    log.warning("[llm_provider] Unknown provider '%s' — falling back to deterministic", provider)
    return None
