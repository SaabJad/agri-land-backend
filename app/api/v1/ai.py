from __future__ import annotations

import io
import logging
import os
import tempfile
from typing import Optional
from urllib.parse import quote as _urlquote

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.schemas.ai import (
    AssistantChatRequest,
    AssistantChatResponse,
    AssistantVoiceChatRequest,
    AssistantVoiceAudioChatResponse,
    FarmChatRequest,
    FarmChatResponse,
    VoiceLanguage,
)
from app.services.ai_context_service import AIContextError
from app.services.ai_router_service import handle_farm_chat_request
from app.services.assistant_service import handle_assistant_chat_request
from app.services.voice_service import transcribe_audio_bytes, voice_language_to_transcription_hint

router = APIRouter(prefix="/ai", tags=["AI"])
logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# POST /ai/chat — JSON body (unchanged, all existing tests pass against this)
# ---------------------------------------------------------------------------

@router.post("/chat", response_model=AssistantChatResponse)
async def assistant_chat(
    request: AssistantChatRequest,
    db: AsyncSession = Depends(get_db),
):
    """
    Send a text message to the AI Farm Advisor.

    If the assistant detects a plant problem but no image is attached it will
    return ``requires_image=true`` and ask the farmer to use the
    ``POST /ai/chat/image`` endpoint to upload a photo.
    """
    try:
        payload = await handle_assistant_chat_request(db=db, request=request)
    except AIContextError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail)

    return AssistantChatResponse(**payload)


# ---------------------------------------------------------------------------
# POST /ai/chat/voice — transcript-based voice foundation
# ---------------------------------------------------------------------------

@router.post("/chat/voice", response_model=AssistantChatResponse)
async def assistant_chat_voice(
    request: AssistantVoiceChatRequest,
    db: AsyncSession = Depends(get_db),
):
    """
    Send a transcribed voice message to the AI Farm Advisor.

    This is the transcript-based foundation for future real-time voice.
    Voice uses the same assistant sessions, messages, context, and LLM path
    as text chat. Lebanese voice uses Arabic transcription semantics while
    asking the assistant to respond in Lebanese dialect.
    """
    chat_request = AssistantChatRequest(
        user_id=request.user_id,
        message=request.transcript,
        language=request.voice_language.value,
        session_id=request.session_id,
        farm_id=request.farm_id,
        plot_id=request.plot_id,
        voice_language=request.voice_language,
    )

    try:
        payload = await handle_assistant_chat_request(db=db, request=chat_request)
    except AIContextError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail)

    return AssistantChatResponse(**payload)


# ---------------------------------------------------------------------------
# POST /ai/chat/voice/audio — multipart audio voice chat
# ---------------------------------------------------------------------------

@router.post("/chat/voice/audio", response_model=AssistantVoiceAudioChatResponse)
async def assistant_chat_voice_audio(
    user_id: int = Form(...),
    audio: UploadFile = File(...),
    voice_language: VoiceLanguage = Form(default=VoiceLanguage.EN),
    session_id: Optional[int] = Form(default=None),
    farm_id: Optional[int] = Form(default=None),
    plot_id: Optional[int] = Form(default=None),
    db: AsyncSession = Depends(get_db),
):
    """
    Send an audio voice message to the AI Farm Advisor.

    Audio is transcribed through the existing agri_ai_system Whisper/Speech
    Recognition adapter, then routed into the same assistant session, context,
    Gemini, and deterministic fallback path as normal text chat.
    """
    audio_bytes = await audio.read()
    if not audio_bytes:
        raise HTTPException(status_code=422, detail="Uploaded audio is empty")

    language_hint = voice_language_to_transcription_hint(voice_language)
    try:
        transcript = transcribe_audio_bytes(
            audio_bytes=audio_bytes,
            filename=audio.filename or "voice-message.wav",
            language_hint=language_hint,
        )
    except RuntimeError as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    except Exception as exc:
        raise HTTPException(status_code=422, detail=f"Audio transcription failed: {exc}")

    chat_request = AssistantChatRequest(
        user_id=user_id,
        message=transcript,
        language=voice_language.value,
        session_id=session_id,
        farm_id=farm_id,
        plot_id=plot_id,
        voice_language=voice_language,
    )

    try:
        payload = await handle_assistant_chat_request(db=db, request=chat_request)
    except AIContextError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail)

    return AssistantVoiceAudioChatResponse(
        **payload,
        transcript=transcript,
        voice_language=voice_language,
    )


# ---------------------------------------------------------------------------
# POST /ai/chat/voice/audio/speak — audio in → transcript → AI → audio out
# ---------------------------------------------------------------------------

# gTTS lang codes: en→"en", ar→"ar", leb→"ar" (Lebanese uses Arabic TTS)
_GTTS_LANG_MAP: dict[VoiceLanguage, str] = {
    VoiceLanguage.EN: "en",
    VoiceLanguage.AR: "ar",
    VoiceLanguage.LEB: "ar",
}

# edge-tts voice IDs: en→Jenny (US English), ar/leb→Salma (Egyptian Arabic — there's no
# dedicated Lebanese neural voice, so Lebanese uses the same Arabic voice as gTTS above)
_EDGE_TTS_VOICE_MAP: dict[VoiceLanguage, str] = {
    VoiceLanguage.EN: "en-US-JennyNeural",
    VoiceLanguage.AR: "ar-EG-SalmaNeural",
    VoiceLanguage.LEB: "ar-EG-SalmaNeural",
}

# HTTP headers must be latin-1 encodable.  Percent-encode everything outside
# printable ASCII so non-Latin transcripts (Arabic, etc.) are transmitted safely.
# All printable ASCII codepoints (0x20-0x7E) are kept as-is so English text
# passes through unchanged and existing tests that assert exact header values
# continue to work.
_HEADER_SAFE = "".join(chr(c) for c in range(0x20, 0x7F))


def strip_markdown(text: str) -> str:
    import re
    text = re.sub(r'#{1,6}\s*', '', text)
    text = re.sub(r'\*{1,3}([^*]+)\*{1,3}', r'\1', text)
    text = re.sub(r'`[^`]+`', '', text)
    text = re.sub(r'^\s*[\*\-]\s+', '', text, flags=re.MULTILINE)
    text = re.sub(r'\n{2,}', '. ', text)
    text = re.sub(r'\n', ', ', text)
    text = re.sub(r'\s{2,}', ' ', text)
    return text.strip()


@router.post("/chat/voice/audio/speak")
async def assistant_chat_voice_audio_speak(
    user_id: int = Form(...),
    audio: UploadFile = File(...),
    voice_language: VoiceLanguage = Form(default=VoiceLanguage.EN),
    session_id: Optional[int] = Form(default=None),
    farm_id: Optional[int] = Form(default=None),
    plot_id: Optional[int] = Form(default=None),
    db: AsyncSession = Depends(get_db),
):
    """
    Full voice round-trip: audio in → transcript → AI answer → audio out.

    Runs the identical pipeline as ``POST /chat/voice/audio`` (transcribe → AI
    assistant), then converts the answer text to speech — via edge-tts, falling
    back to gTTS if edge-tts fails — and returns an ``audio/mpeg``
    :class:`~fastapi.responses.StreamingResponse`.

    Response headers
    ----------------
    - ``X-Transcript``  — the transcribed text of the uploaded audio.
    - ``X-Session-Id``  — the assistant session ID used for this conversation.

    Language → TTS mapping
    ----------------------
    - ``en``  → ``"en"`` (English)
    - ``ar``  → ``"ar"`` (Arabic)
    - ``leb`` → ``"ar"`` (Lebanese uses Arabic TTS engine)

    Requires **gTTS** to be installed (``pip install gTTS``).  If the package
    is absent the endpoint returns ``503`` with install instructions.
    """
    # --- Verify gTTS is available before touching the audio ---
    try:
        from gtts import gTTS
    except ImportError:
        raise HTTPException(
            status_code=503,
            detail=(
                "Text-to-speech is unavailable: gTTS is not installed. "
                "Install it with: pip install gTTS"
            ),
        )

    # --- Read & transcribe audio ---
    audio_bytes = await audio.read()
    if not audio_bytes:
        raise HTTPException(status_code=422, detail="Uploaded audio is empty")

    language_hint = voice_language_to_transcription_hint(voice_language)
    try:
        transcript = transcribe_audio_bytes(
            audio_bytes=audio_bytes,
            filename=audio.filename or "voice-message.wav",
            language_hint=language_hint,
        )
    except RuntimeError as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    except Exception as exc:
        raise HTTPException(status_code=422, detail=f"Audio transcription failed: {exc}")

    # --- AI answer (same pipeline as /audio) ---
    chat_request = AssistantChatRequest(
        user_id=user_id,
        message=transcript,
        language=voice_language.value,
        session_id=session_id,
        farm_id=farm_id,
        plot_id=plot_id,
        voice_language=voice_language,
    )
    try:
        payload = await handle_assistant_chat_request(db=db, request=chat_request)
    except AIContextError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail)

    answer: str = payload["answer"]
    session_id_out: str = str(payload["session_id"])

    # --- Convert answer to speech ---
    clean_answer = strip_markdown(answer)
    audio_buffer = None

    edge_tts_voice = _EDGE_TTS_VOICE_MAP.get(voice_language, "en-US-JennyNeural")
    temp_path = None
    try:
        import edge_tts

        with tempfile.NamedTemporaryFile(delete=False, suffix=".mp3") as temp_audio:
            temp_path = temp_audio.name

        await edge_tts.Communicate(text=clean_answer, voice=edge_tts_voice).save(temp_path)

        with open(temp_path, "rb") as audio_file:
            audio_buffer = io.BytesIO(audio_file.read())
        audio_buffer.seek(0)
    except Exception as e:
        logger.warning(f"edge-tts failed, falling back to gTTS: {e}")
    finally:
        if temp_path and os.path.exists(temp_path):
            os.remove(temp_path)

    if audio_buffer is None:
        # --- Fallback: Convert answer to speech with gTTS ---
        gtts_lang = _GTTS_LANG_MAP.get(voice_language, "en")
        audio_buffer = io.BytesIO()
        tts = gTTS(text=clean_answer, lang=gtts_lang)
        tts.write_to_fp(audio_buffer)
        audio_buffer.seek(0)

    return StreamingResponse(
        audio_buffer,
        media_type="audio/mpeg",
        headers={
            # HTTP headers must be latin-1 encodable. Percent-encode everything
            # outside printable ASCII (Arabic, CJK, etc.) so non-Latin transcripts
            # are transmitted safely. ASCII text is kept as-is.
            "X-Transcript": _urlquote(transcript, safe=_HEADER_SAFE),
            "X-Session-Id": session_id_out,
        },
    )


# ---------------------------------------------------------------------------
# POST /ai/text-to-speech — synthesize already-known text directly, no audio
# input/transcription involved. Needed for farmers who type their question but
# still prefer the AI's reply read aloud (a response-mode preference, not tied
# to how the question itself was asked).
# ---------------------------------------------------------------------------

@router.post("/text-to-speech")
async def text_to_speech(
    text: str = Form(...),
    language: VoiceLanguage = Form(default=VoiceLanguage.EN),
):
    clean_text = strip_markdown(text)
    edge_tts_voice = _EDGE_TTS_VOICE_MAP.get(language, "en-US-JennyNeural")

    audio_buffer = None
    temp_path = None

    # Try edge-tts first (same neural voice as diagnosis replies for consistency)
    try:
        import edge_tts
        with tempfile.NamedTemporaryFile(delete=False, suffix=".mp3") as tmp:
            temp_path = tmp.name
        await edge_tts.Communicate(text=clean_text, voice=edge_tts_voice).save(temp_path)
        with open(temp_path, "rb") as f:
            audio_buffer = io.BytesIO(f.read())
        audio_buffer.seek(0)
    except Exception as e:
        logger.warning(f"edge-tts failed in text-to-speech, falling back to gTTS: {e}")
    finally:
        if temp_path and os.path.exists(temp_path):
            try:
                os.remove(temp_path)
            except Exception:
                pass

    # Fallback to gTTS if edge-tts is unavailable or failed
    if audio_buffer is None:
        try:
            from gtts import gTTS
        except ImportError:
            raise HTTPException(
                status_code=503,
                detail="Text-to-speech is unavailable: neither edge-tts nor gTTS is installed.",
            )
        gtts_lang = _GTTS_LANG_MAP.get(language, "en")
        audio_buffer = io.BytesIO()
        tts = gTTS(text=clean_text, lang=gtts_lang)
        tts.write_to_fp(audio_buffer)
        audio_buffer.seek(0)

    return StreamingResponse(audio_buffer, media_type="audio/mpeg")


# ---------------------------------------------------------------------------
# POST /ai/chat/image — multipart (image + form fields)
# ---------------------------------------------------------------------------

@router.post("/chat/image", response_model=AssistantChatResponse)
async def assistant_chat_image(
    user_id: int = Form(...),
    message: str = Form(...),
    image: UploadFile = File(...),
    language: Optional[str] = Form(default="en"),
    session_id: Optional[int] = Form(default=None),
    farm_id: Optional[int] = Form(default=None),
    plot_id: Optional[int] = Form(default=None),
    diagnosis_type: Optional[str] = Form(default="symptom"),
    db: AsyncSession = Depends(get_db),
):
    """
    Send a text message **plus a plant image** to the AI Farm Advisor.

    The backend runs the existing image diagnosis pipeline on the uploaded
    image and returns a grounded natural-language explanation that references
    the farmer's actual plot records.

    The diagnosis tool result is persisted in
    ``assistant_messages.tool_calls_json`` for auditability.

    Accepted ``diagnosis_type`` values: ``symptom`` (default) or ``insect``.
    """
    if diagnosis_type not in {"symptom", "insect"}:
        raise HTTPException(
            status_code=422,
            detail="diagnosis_type must be 'symptom' or 'insect'",
        )

    image_bytes = await image.read()
    if not image_bytes:
        raise HTTPException(status_code=422, detail="Uploaded image is empty")

    # Build a standard AssistantChatRequest so the service layer stays clean.
    request = AssistantChatRequest(
        user_id=user_id,
        message=message,
        language=language,
        session_id=session_id,
        farm_id=farm_id,
        plot_id=plot_id,
        diagnosis_type=diagnosis_type,
    )

    try:
        payload = await handle_assistant_chat_request(
            db=db,
            request=request,
            image_bytes=image_bytes,
            image_filename=image.filename or "upload.jpg",
        )
    except AIContextError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail)

    return AssistantChatResponse(**payload)


# ---------------------------------------------------------------------------
# POST /ai/farm-chat — legacy JSON endpoint (unchanged)
# ---------------------------------------------------------------------------

@router.post("/farm-chat", response_model=FarmChatResponse)
async def farm_chat(
    request: FarmChatRequest,
    db: AsyncSession = Depends(get_db),
):
    try:
        payload = await handle_farm_chat_request(db=db, request=request)
    except AIContextError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail)

    return FarmChatResponse(**payload)
