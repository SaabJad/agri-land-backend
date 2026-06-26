"""
app/services/llm_provider.py — Phase 3D

Provider abstraction for the AI Farm Advisor assistant.

Supported providers (set via LLM_PROVIDER in .env):
  - deterministic  — no LLM call; returns None so assistant_service uses its
                     grounded deterministic reply (default, safe)
  - mock           — backward-compatible alias for deterministic
  - gemini         — Google Generative AI (google-genai package,
                     lazy import; gracefully falls back if missing/key absent)

INVARIANT: This module never raises an exception to the caller.
           On any failure it returns None and the assistant uses the
           deterministic fallback.
"""
from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass
from typing import Any, Dict, List, Optional

from app.core.config import settings

log = logging.getLogger(__name__)

try:
    from google import genai
    from google.genai import types as gentypes
except ImportError:
    genai = None
    gentypes = None



# ---------------------------------------------------------------------------
# Result type
# ---------------------------------------------------------------------------

@dataclass
class LLMProviderResult:
    answer: str
    provider: str           # "deterministic" | "gemini"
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
# Gemini path  (google-genai, lazy import)
# ---------------------------------------------------------------------------

async def _call_gemini(
    messages: List[Dict[str, str]],
    context: Dict[str, Any],
) -> Optional[LLMProviderResult]:
    log.info("[llm_provider] Gemini provider path reached")
    api_key = settings.GEMINI_API_KEY
    if not api_key:
        log.warning("[llm_provider] gemini selected but GEMINI_API_KEY not set — falling back to deterministic")
        return None

    if genai is None or gentypes is None:
        log.warning(
            "[llm_provider] google-genai not installed "
            "(pip install google-genai) — falling back to deterministic"
        )
        return None

    model_name = settings.GEMINI_MODEL or "gemini-2.0-flash"
    log.info("[llm_provider] Calling Gemini provider with model '%s'", model_name)

    try:
        client = genai.Client(api_key=api_key)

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

        # Gemini's free/shared-capacity models occasionally return a transient 503
        # ("currently experiencing high demand... try again later") — retry a couple of times
        # with a short backoff before giving up, since the error itself says it's temporary.
        # Non-transient failures (bad key, bad request, etc.) won't match this and fail fast.
        max_attempts = 3
        last_exc: Optional[Exception] = None
        for attempt in range(1, max_attempts + 1):
            try:
                response = await client.aio.models.generate_content(
                    model=model_name,
                    contents=contents,
                    config=gentypes.GenerateContentConfig(
                        temperature=0.2,
                        max_output_tokens=1200,
                    ),
                )

                answer = response.text.strip() if response.text else ""
                if not answer:
                    log.warning("[llm_provider] Gemini returned empty response — falling back to deterministic")
                    return None

                log.info("[llm_provider] Gemini provider returned a response (attempt %d)", attempt)
                return LLMProviderResult(
                    answer=answer,
                    provider="gemini",
                    model=model_name,
                    mocked=False,
                )
            except Exception as exc:
                last_exc = exc
                is_transient = "503" in str(exc) or "UNAVAILABLE" in str(exc) or "429" in str(exc) or "RESOURCE_EXHAUSTED" in str(exc)
                if is_transient and attempt < max_attempts:
                    log.warning(
                        "[llm_provider] Gemini call failed (attempt %d/%d, transient): %s — retrying",
                        attempt, max_attempts, exc,
                    )
                    await asyncio.sleep(1.5 * attempt)
                    continue
                break

        log.warning("[llm_provider] Gemini call failed: %s — falling back to deterministic", last_exc)
        return None

    except Exception as exc:
        log.warning("[llm_provider] Gemini call failed: %s — falling back to deterministic", exc)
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

    if provider == "gemini":
        return await _call_gemini(messages, context)

    log.warning("[llm_provider] Unknown provider '%s' — falling back to deterministic", provider)
    return None