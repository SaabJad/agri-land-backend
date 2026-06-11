from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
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
