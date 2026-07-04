"""
app/services/llm_provider.py — Phase 3D

Provider abstraction for the AI Farm Advisor assistant.

Supported providers (set via LLM_PROVIDER in .env):
  - deterministic  — no LLM call; returns None so assistant_service uses its
                     grounded deterministic reply (default, safe)
  - mock           — backward-compatible alias for deterministic
  - gemini         — DISABLED (free-tier quota exhausted). Code preserved
                     below, commented out, for later restoration.
  - groq           — Groq via the OpenAI-compatible client (openai package
                     pointed at Groq's base_url); lazy import, gracefully
                     falls back if missing/key absent.

INVARIANT: This module never raises an exception to the caller.
           On any failure it returns None and the assistant uses the
           deterministic fallback.
"""
from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from app.core.config import settings

log = logging.getLogger(__name__)

# --- Gemini imports (disabled — see _call_gemini below) ---
# try:
#     from google import genai
#     from google.genai import types as gentypes
# except ImportError:
#     genai = None
#     gentypes = None

GROQ_BASE_URL = "https://api.groq.com/openai/v1"
_groq_client = None  # singleton, created on first use


# ---------------------------------------------------------------------------
# Result type
# ---------------------------------------------------------------------------

@dataclass
class LLMProviderResult:
    answer: str
    provider: str           # "deterministic" | "gemini" | "groq"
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
# Gemini path — DISABLED (free-tier quota exhausted, all calls returned
# 429 RESOURCE_EXHAUSTED with limit:0). Implementation preserved below,
# fully commented out, so it can be restored by uncommenting when the
# quota/billing situation is resolved.
# ---------------------------------------------------------------------------

# async def _call_gemini(
#     messages: List[Dict[str, str]],
#     context: Dict[str, Any],
#     *,
#     intent: Optional[str] = None,
#     prior_turns: int = 0,
# ) -> Optional[LLMProviderResult]:
#     log.info("[llm_provider] Gemini provider is disabled (commented out) — falling back to deterministic")
#     return None
#
#     # --- Original implementation, disabled ---
#     log.info("[llm_provider] Gemini provider path reached")
    # api_key = settings.GEMINI_API_KEY
    # if not api_key:
    #     log.warning("[llm_provider] gemini selected but GEMINI_API_KEY not set — falling back to deterministic")
    #     return None
    #
    # if genai is None or gentypes is None:
    #     log.warning(
    #         "[llm_provider] google-genai not installed "
    #         "(pip install google-genai) — falling back to deterministic"
    #     )
    #     return None
    #
    # model_name = settings.GEMINI_MODEL or "gemini-2.0-flash"
    # log.info("[llm_provider] Calling Gemini provider with model '%s'", model_name)
    #
    # try:
    #     client = genai.Client(api_key=api_key)
    #
    #     # Convert messages to Gemini format:
    #     # system → prepend to first user message; others → contents list
    #     system_parts: List[str] = []
    #     contents: List[Dict[str, Any]] = []
    #
    #     for msg in messages:
    #         role = msg.get("role", "user")
    #         content = msg.get("content", "")
    #         if role == "system":
    #             system_parts.append(content)
    #         elif role == "assistant":
    #             contents.append({"role": "model", "parts": [{"text": content}]})
    #         else:
    #             contents.append({"role": "user", "parts": [{"text": content}]})
    #
    #     # Prepend system content to the first user message (Gemini pattern)
    #     if system_parts and contents:
    #         system_text = "\n\n".join(system_parts)
    #         first = contents[0]
    #         if first.get("role") == "user":
    #             first["parts"][0]["text"] = system_text + "\n\n" + first["parts"][0]["text"]
    #     elif system_parts:
    #         # No user message yet — create one carrying the system prompt
    #         contents = [{"role": "user", "parts": [{"text": "\n\n".join(system_parts)}]}]
    #
    #     # Gemini's free/shared-capacity models occasionally return a transient 503
    #     # ("currently experiencing high demand... try again later") — retry a couple of times
    #     # with a short backoff before giving up, since the error itself says it's temporary.
    #     # Non-transient failures (bad key, bad request, etc.) won't match this and fail fast.
    #     max_attempts = 3
    #     last_exc: Optional[Exception] = None
    #     for attempt in range(1, max_attempts + 1):
    #         try:
    #             log.info(
    #                 "[llm_provider] Gemini API call | timestamp=%s intent=%s prior_turns=%d retry=%s attempt=%d/%d",
    #                 datetime.now(timezone.utc).isoformat(),
    #                 intent or "unknown",
    #                 prior_turns,
    #                 attempt > 1,
    #                 attempt,
    #                 max_attempts,
    #             )
    #             response = await client.aio.models.generate_content(
    #                 model=model_name,
    #                 contents=contents,
    #                 config=gentypes.GenerateContentConfig(
    #                     temperature=0.2,
    #                     max_output_tokens=1200,
    #                 ),
    #             )
    #
    #             answer = response.text.strip() if response.text else ""
    #             if not answer:
    #                 log.warning("[llm_provider] Gemini returned empty response — falling back to deterministic")
    #                 return None
    #
    #             log.info("[llm_provider] Gemini provider returned a response (attempt %d)", attempt)
    #             return LLMProviderResult(
    #                 answer=answer,
    #                 provider="gemini",
    #                 model=model_name,
    #                 mocked=False,
    #             )
    #         except Exception as exc:
    #             last_exc = exc
    #             is_transient = "503" in str(exc) or "UNAVAILABLE" in str(exc) or "429" in str(exc) or "RESOURCE_EXHAUSTED" in str(exc)
    #             if is_transient and attempt < max_attempts:
    #                 log.warning(
    #                     "[llm_provider] Gemini call failed (attempt %d/%d, transient): %s — retrying",
    #                     attempt, max_attempts, exc,
    #                 )
    #                 await asyncio.sleep(1.5 * attempt)
    #                 continue
    #             # Non-transient or final attempt — log full details before giving up
    #             log.error(
    #                 "[llm_provider] Gemini call failed (attempt %d/%d, non-retrying): [%s] %r",
    #                 attempt, max_attempts, type(exc).__name__, exc,
    #             )
    #             break
    #
    #     log.warning("[llm_provider] Gemini call failed: [%s] %s — falling back to deterministic",
    #                 type(last_exc).__name__ if last_exc else "NoneType", last_exc)
    #     return None
    #
    # except Exception as exc:
    #     log.error("[llm_provider] Gemini setup failed: [%s] %r — falling back to deterministic",
    #               type(exc).__name__, exc)
    #     return None


# ---------------------------------------------------------------------------
# Groq path  (OpenAI-compatible client, lazy import)
# ---------------------------------------------------------------------------

async def _call_groq(
    messages: List[Dict[str, str]],
    context: Dict[str, Any],
    *,
    intent: Optional[str] = None,
    prior_turns: int = 0,
) -> Optional[LLMProviderResult]:
    global _groq_client
    log.info("[llm_provider] Groq provider path reached")
    api_key = settings.GROQ_API_KEY
    if not api_key:
        log.warning("[llm_provider] groq selected but GROQ_API_KEY not set — falling back to deterministic")
        return None

    try:
        from openai import AsyncOpenAI
    except ImportError:
        log.warning("[llm_provider] openai package not installed — falling back to deterministic")
        return None

    model_name = settings.GROQ_MODEL or "llama-3.3-70b-versatile"
    log.info("[llm_provider] Calling Groq provider with model '%s'", model_name)

    if _groq_client is None:
        _groq_client = AsyncOpenAI(api_key=api_key, base_url=GROQ_BASE_URL)
    client = _groq_client

    def _log_call(attempt: int, status: str) -> None:
        log.info(
            "[llm_provider] Groq API call | timestamp=%s intent=%s prior_turns=%d retry=%s attempt=%d/%d status=%s",
            datetime.now(timezone.utc).isoformat(),
            intent or "unknown",
            prior_turns,
            attempt > 1,
            attempt,
            max_attempts,
            status,
        )

    # Groq speaks the OpenAI chat-completions wire format directly, so `messages`
    # (already role/content dicts: system, user, assistant) needs no conversion —
    # unlike Gemini, which required remapping roles into its own `contents` shape.
    max_attempts = 3
    last_exc: Optional[Exception] = None
    for attempt in range(1, max_attempts + 1):
        try:
            response = await client.chat.completions.create(
                model=model_name,
                messages=messages,
                temperature=0.2,
                max_tokens=1200,
            )

            answer = (response.choices[0].message.content or "").strip()
            if not answer:
                _log_call(attempt, "empty_response")
                log.warning("[llm_provider] Groq returned empty response — falling back to deterministic")
                return None

            _log_call(attempt, "success")
            return LLMProviderResult(
                answer=answer,
                provider="groq",
                model=model_name,
                mocked=False,
            )
        except Exception as exc:
            last_exc = exc
            is_transient = "429" in str(exc) or "503" in str(exc) or "rate_limit" in str(exc).lower()
            if is_transient and attempt < max_attempts:
                _log_call(attempt, "failed_retrying")
                log.warning(
                    "[llm_provider] Groq call failed (attempt %d/%d, transient): %s — retrying",
                    attempt, max_attempts, exc,
                )
                await asyncio.sleep(1.5 * attempt)
                continue
            _log_call(attempt, "failed_final")
            log.error(
                "[llm_provider] Groq call failed (attempt %d/%d, non-retrying): [%s] %r",
                attempt, max_attempts, type(exc).__name__, exc,
            )
            break

    log.warning("[llm_provider] Groq call failed: [%s] %s — falling back to deterministic",
                type(last_exc).__name__ if last_exc else "NoneType", last_exc)
    return None


# ---------------------------------------------------------------------------
# Public entry point
# ---------------------------------------------------------------------------

async def generate_farm_response(
    system_prompt: str,
    conversation_history: List[Dict[str, str]],
    user_message: str,
    context: Dict[str, Any],
    intent: Optional[str] = None,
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

    # if provider == "gemini":
    #     return await _call_gemini(
    #         messages,
    #         context,
    #         intent=intent,
    #         prior_turns=len(conversation_history),
    #     )

    if provider == "groq":
        return await _call_groq(
            messages,
            context,
            intent=intent,
            prior_turns=len(conversation_history),
        )

    log.warning("[llm_provider] Unknown provider '%s' — falling back to deterministic", provider)
    return None