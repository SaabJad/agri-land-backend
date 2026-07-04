"""
Backend wrapper for agri_ai_system voice helpers.

Provides:
- audio bytes -> transcript
- AI text -> synthesized audio bytes
"""

from __future__ import annotations

import base64
import importlib
import sys
from pathlib import Path
from typing import Optional, Tuple

from app.core.ml_lock import ml_inference_lock
from app.schemas.ai import VoiceLanguage

_AI_SYSTEM_DIR = Path(__file__).resolve().parents[2] / "ml_models" / "agri_ai_system"

if str(_AI_SYSTEM_DIR) not in sys.path:
    sys.path.insert(0, str(_AI_SYSTEM_DIR))

from core.voice import VoiceAssistant


def voice_language_to_transcription_hint(voice_language: VoiceLanguage | str | None) -> str:
    if voice_language is None:
        return VoiceLanguage.EN.value

    normalized = voice_language.value if isinstance(voice_language, VoiceLanguage) else str(voice_language).lower()
    if normalized == VoiceLanguage.LEB.value:
        return VoiceLanguage.AR.value
    if normalized in {VoiceLanguage.EN.value, VoiceLanguage.AR.value}:
        return normalized
    return VoiceLanguage.EN.value


def _missing_transcription_dependencies() -> list[str]:
    missing = []
    # speech_recognition is the required backend; faster_whisper is optional/removed
    for module_name in ("speech_recognition",):
        try:
            importlib.import_module(module_name)
        except Exception:
            missing.append(module_name)
    return missing


def validate_transcription_setup() -> Optional[str]:
    missing = _missing_transcription_dependencies()
    if missing:
        return (
            "Voice transcription dependency missing: "
            + ", ".join(missing)
            + ". Install 'SpeechRecognition'."
        )
    return None


def transcribe_audio_bytes(
    audio_bytes: bytes,
    filename: str,
    language_hint: Optional[str] = None,
) -> str:
    setup_error = validate_transcription_setup()
    if setup_error:
        raise RuntimeError(setup_error)

    assistant = VoiceAssistant()
    # Serialize with any concurrent image-detection/classification call — see app/core/ml_lock.py
    # for why: it's the *overlap* of two heavy ML calls in memory, not either alone, that's been
    # crashing the container.
    with ml_inference_lock:
        transcript = assistant.transcribe_audio_bytes(
            audio_bytes=audio_bytes,
            filename=filename,
            language_hint=language_hint,
        )
    if not transcript.strip():
        raise RuntimeError(
            "Audio transcription returned empty text. Check microphone clarity, spoken language hint, "
            "and whether the configured speech engine can decode this audio."
        )
    return transcript


def synthesize_text_to_base64(
    text: str,
    language_hint: Optional[str] = None,
) -> Tuple[str, str, str]:
    assistant = VoiceAssistant()
    audio_bytes, mime_type, filename = assistant.synthesize_speech_bytes(
        text=text,
        language_hint=language_hint,
    )
    return base64.b64encode(audio_bytes).decode("utf-8"), mime_type, filename


def synthesize_text_to_bytes(
    text: str,
    language_hint: Optional[str] = None,
) -> Tuple[bytes, str, str]:
    assistant = VoiceAssistant()
    return assistant.synthesize_speech_bytes(
        text=text,
        language_hint=language_hint,
    )
