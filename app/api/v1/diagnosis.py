import asyncio
from typing import Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Response, UploadFile, status
from sqlalchemy import desc
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload
from sqlalchemy.orm.attributes import flag_modified

from app.core.database import get_db
from app.models.diagnosis import DiagnosisMessage, DiagnosisSession, MessageRole, SessionStatus
from app.models.plot import Plot
from app.schemas.diagnosis import (
    DiagnosisChatTurnResponse,
    DiagnosisMessageCreate,
    DiagnosisSessionResponse,
    DiagnosisVoiceTurnResponse,
    VoiceArtifactResponse,
)
from app.services.chatbot_service import advance_chat_session, initialize_chat_session, normalize_language
from app.services.cache_service import invalidate_farm_context_cache
from app.services.stage_plausibility import apply_stage_plausibility
from app.services.voice_service import (
    synthesize_text_to_base64,
    synthesize_text_to_bytes,
    transcribe_audio_bytes,
)

router = APIRouter(tags=["Diagnosis"])


from app.services.assistant_tools import try_run_diagnosis as _try_run_diagnosis


async def _get_session_and_plot(
    session_id: int,
    db: AsyncSession,
) -> tuple[DiagnosisSession, Plot]:
    result = await db.execute(
        select(DiagnosisSession).where(DiagnosisSession.id == session_id)
    )
    session = result.scalar_one_or_none()
    if not session:
        raise HTTPException(status_code=404, detail="Diagnosis session not found")

    result = await db.execute(
        select(Plot).options(selectinload(Plot.farm)).where(Plot.id == session.plot_id)
    )
    plot = result.scalar_one_or_none()
    if not plot:
        raise HTTPException(status_code=404, detail="Plot not found for this diagnosis session")

    chatbot_state = ((session.metadata_json or {}).get("chatbot_state") or {})
    if chatbot_state.get("phase") in {"failed", "awaiting_better_image"}:
        raise HTTPException(
            status_code=400,
            detail="This session does not have an active chatbot flow. Start a new diagnosis with a clearer valid image.",
        )

    return session, plot


async def _advance_voice_turn(
    session: DiagnosisSession,
    plot: Plot,
    audio_upload: UploadFile,
    language: Optional[str],
    db: AsyncSession,
) -> dict:
    chatbot_state = ((session.metadata_json or {}).get("chatbot_state") or {})
    audio_bytes = await audio_upload.read()
    effective_language = language or chatbot_state.get("language") or "en"

    try:
        transcript = transcribe_audio_bytes(
            audio_bytes=audio_bytes,
            filename=audio_upload.filename or "voice.wav",
            language_hint=effective_language,
        ).strip()
    except RuntimeError as exc:
        raise HTTPException(status_code=422, detail=str(exc))

    user_db_message = DiagnosisMessage(
        session_id=session.id,
        role=MessageRole.USER,
        content=transcript,
        language=effective_language,
    )
    db.add(user_db_message)
    await db.flush()

    try:
        session, plot, ai_text, pending_question, plot_memory_updated = advance_chat_session(
            session=session,
            plot=plot,
            user_message=transcript,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    chatbot_state = ((session.metadata_json or {}).get("chatbot_state") or {})
    phase = chatbot_state.get("phase", "questionnaire")
    if phase == "advisory":
        session.status = SessionStatus.COMPLETED

    ai_db_message = DiagnosisMessage(
        session_id=session.id,
        role=MessageRole.AI,
        content=ai_text,
        language=effective_language,
    )
    db.add(ai_db_message)
    await db.flush()

    return {
        "session": session,
        "plot": plot,
        "phase": phase,
        "transcript": transcript,
        "effective_language": effective_language,
        "user_db_message": user_db_message,
        "ai_db_message": ai_db_message,
        "ai_text": ai_text,
        "pending_question": pending_question,
        "diagnosis_summary": chatbot_state.get("summary"),
        "plot_memory_updated": plot_memory_updated,
    }


async def _synthesize_voice_artifact_base64(
    text: str,
    language_hint: Optional[str],
) -> tuple[str, str, str]:
    loop = asyncio.get_running_loop()
    return await loop.run_in_executor(
        None,
        synthesize_text_to_base64,
        text,
        language_hint,
    )


async def _synthesize_voice_artifact_bytes(
    text: str,
    language_hint: Optional[str],
) -> tuple[bytes, str, str]:
    loop = asyncio.get_running_loop()
    return await loop.run_in_executor(
        None,
        synthesize_text_to_bytes,
        text,
        language_hint,
    )


def _build_audio_response(
    audio_bytes: bytes,
    mime_type: str,
    filename: str,
    session_id: int,
    phase: str,
) -> Response:
    return Response(
        content=audio_bytes,
        media_type=mime_type,
        headers={
            "Content-Disposition": f'inline; filename="{filename}"',
            "Content-Length": str(len(audio_bytes)),
            "Accept-Ranges": "bytes",
            "X-Diagnosis-Session-Id": str(session_id),
            "X-Diagnosis-Phase": phase,
            "X-Transcript-Available": "true",
        },
    )


@router.post(
    "/plots/{plot_id}/diagnosis",
    response_model=DiagnosisSessionResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_diagnosis_session(
    plot_id: int,
    image: UploadFile = File(...),
    diagnosis_type: str = Form(default="symptom"),
    language: Optional[str] = Form(default="en"),
    include_ai_audio: bool = Form(default=False),
    db: AsyncSession = Depends(get_db),
):
    """
    Upload a plant image to start a diagnosis session.
    Runs corn detection, classification, then seeds the chatbot with
    the first AI messages and first pending question.
    Pass include_ai_audio=true to receive synthesized audio for the intro
    messages in the response (same TTS path as subsequent diagnosis replies).
    """
    result = await db.execute(
        select(Plot).options(selectinload(Plot.farm)).where(Plot.id == plot_id)
    )
    plot = result.scalar_one_or_none()
    if not plot:
        raise HTTPException(status_code=404, detail="Plot not found")

    if diagnosis_type not in {"symptom", "insect"}:
        raise HTTPException(
            status_code=422,
            detail="diagnosis_type must be 'symptom' or 'insect'",
        )

    image_bytes = await image.read()

    loop = asyncio.get_event_loop()
    ml_result = await loop.run_in_executor(
        None,
        _try_run_diagnosis,
        image_bytes,
        image.filename or "upload.jpg",
        diagnosis_type,
        str(plot_id),
    )

    plot_ai_data = (plot.plot_metadata or {}).get("ai") or {}
    plot_stage_code = (plot_ai_data.get("growth") or {}).get("stageCode")
    ml_result = apply_stage_plausibility(ml_result, plot_stage_code)

    session_status = (
        SessionStatus.IN_PROGRESS
        if ml_result["status"] in {"success", "need_closer_image"}
        else SessionStatus.FAILED
    )

    session = DiagnosisSession(
        plot_id=plot_id,
        status=session_status,
        initial_prediction=f"{ml_result.get('type', diagnosis_type)}:{ml_result.get('label', 'unknown')}",
        initial_confidence=ml_result.get("confidence", 0.0),
        metadata_json={
            "diagnosis_type": diagnosis_type,
            "language": language,
            "ml_status": ml_result["status"],
            "ml_message": ml_result.get("message", ""),
            "top3": ml_result.get("top3", []),
            "source": ml_result.get("source", ""),
            "note": ml_result.get("note", ""),
            "detection": ml_result.get("detection", {}),
            "mocked": "[MOCK" in ml_result.get("message", ""),
        },
    )
    db.add(session)
    await db.flush()

    ai_messages = []
    if ml_result["status"] == "success":
        session, ai_messages = initialize_chat_session(
            session=session,
            plot=plot,
            diagnosis_type=diagnosis_type,
            language=language or "en",
            ml_result=ml_result,
        )
    else:
        session.metadata_json["chatbot_state"] = {
            "phase": "awaiting_better_image"
            if ml_result["status"] == "need_closer_image"
            else "failed",
            "language": language or "en",
            "pending_question": None,
            "summary": None,
        }
        _lang = normalize_language(language or "en")
        _status = ml_result.get("status", "")
        if _lang == "arabic":
            if _status == "not_corn":
                _msg = "لم يتم اكتشاف نبات ذرة في الصورة المحملة."
            elif _status == "need_closer_image":
                if diagnosis_type == "insect":
                    _msg = "دقة تشخيص الحشرة منخفضة جدًا. يُرجى تحميل صورة أوضح وأقرب للحشرة أو المنطقة المتضررة."
                else:
                    _msg = "دقة تشخيص الأعراض منخفضة جدًا. يُرجى تحميل صورة أوضح وأقرب للورقة أو المنطقة المتضررة."
            else:
                _msg = "تعذّر إتمام التشخيص."
        else:
            if _status == "not_corn":
                _msg = "No corn was detected in the uploaded image. Please upload a clear photo of a maize plant."
            elif _status == "need_closer_image":
                if diagnosis_type == "insect":
                    _msg = "Insect diagnosis confidence too low. Please upload a closer, clearer photo of the insect or affected area."
                else:
                    _msg = "Symptom diagnosis confidence too low. Please upload a closer, clearer photo of the affected leaf."
            else:
                _msg = ml_result.get("message", "Diagnosis could not be completed.")
        ai_messages = [_msg]

    for text in ai_messages:
        db.add(
            DiagnosisMessage(
                session_id=session.id,
                role=MessageRole.AI,
                content=text,
                language=language,
            )
        )

    phase = ((session.metadata_json or {}).get("chatbot_state") or {}).get("phase")
    if phase == "advisory":
        session.status = SessionStatus.COMPLETED

    await db.commit()
    await invalidate_farm_context_cache(
        user_id=getattr(plot.farm, "user_id", None),
        farm_id=getattr(plot, "farm_id", None),
        plot_id=plot.id,
    )

    result = await db.execute(
        select(DiagnosisSession)
        .options(selectinload(DiagnosisSession.messages))
        .where(DiagnosisSession.id == session.id)
    )
    loaded = result.scalar_one()

    # Synthesize Q1 audio using ONLY the pending question text — NOT the full intro paragraph.
    # The intro paragraph (diagnosis result + confidence) is shown on screen; the TTS
    # should only speak the question so Q1's prosody matches Q2+ (both are short question phrases
    # spoken by the same ar-EG-SalmaNeural voice — synthesizing a long paragraph for Q1 makes
    # the rhythm sound different and the user perceives it as "two different voices").
    ai_audio = None
    if include_ai_audio and ai_messages:
        chatbot_state_for_tts = (loaded.metadata_json or {}).get("chatbot_state") or {}
        pending_q = chatbot_state_for_tts.get("pending_question")
        # Use the question text when available, fall back to last AI message otherwise
        tts_text = (pending_q.get("text") if pending_q else None) or ai_messages[-1]
        effective_lang = normalize_language(language or "en")
        lang_hint = "ar" if effective_lang == "arabic" else "en"
        try:
            audio_b64, mime_type, filename = await _synthesize_voice_artifact_base64(
                text=tts_text,
                language_hint=lang_hint,
            )
            ai_audio = VoiceArtifactResponse(
                filename=filename,
                mime_type=mime_type,
                base64_audio=audio_b64,
            )
        except RuntimeError:
            pass  # TTS failure is non-fatal; frontend shows text fallback

    from app.schemas.diagnosis import DiagnosisSessionResponse as _DSR
    response = _DSR.model_validate(loaded)
    if ai_audio is not None:
        response.ai_audio = ai_audio
    return response


@router.post(
    "/diagnosis-sessions/{session_id}/messages",
    response_model=DiagnosisChatTurnResponse,
)
async def send_diagnosis_message(
    session_id: int,
    message: DiagnosisMessageCreate,
    db: AsyncSession = Depends(get_db),
):
    """
    Advance a diagnosis conversation by one user turn.

    During the first phase, user messages are treated as answers to the
    model-guided question flow. Once diagnosis is finalized, the same endpoint
    becomes an advisory follow-up chat grounded in stored plot/session context.
    """
    if message.role != MessageRole.USER:
        raise HTTPException(
            status_code=422,
            detail="Only user messages can be submitted to this endpoint",
        )

    result = await db.execute(
        select(DiagnosisSession).where(DiagnosisSession.id == session_id)
    )
    session = result.scalar_one_or_none()
    if not session:
        raise HTTPException(status_code=404, detail="Diagnosis session not found")

    result = await db.execute(
        select(Plot).options(selectinload(Plot.farm)).where(Plot.id == session.plot_id)
    )
    plot = result.scalar_one_or_none()
    if not plot:
        raise HTTPException(status_code=404, detail="Plot not found for this diagnosis session")

    chatbot_state = ((session.metadata_json or {}).get("chatbot_state") or {})
    if chatbot_state.get("phase") in {"failed", "awaiting_better_image"}:
        raise HTTPException(
            status_code=400,
            detail="This session does not have an active chatbot flow. Start a new diagnosis with a clearer valid image.",
        )

    # If the request provides a language that differs from the stored session language, update it
    # now so advance_chat_session returns the next question in the newly chosen language.
    if message.language:
        _cs = session.metadata_json.get("chatbot_state") or {}
        _norm = normalize_language(message.language)
        if _cs.get("language") != _norm:
            _cs["language"] = _norm
            session.metadata_json["chatbot_state"] = _cs
            flag_modified(session, "metadata_json")

    user_db_message = DiagnosisMessage(
        session_id=session_id,
        role=MessageRole.USER,
        content=message.content,
        language=message.language,
    )
    db.add(user_db_message)
    await db.flush()

    try:
        session, plot, ai_text, pending_question, plot_memory_updated = advance_chat_session(
            session=session,
            plot=plot,
            user_message=message.content,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    chatbot_state = ((session.metadata_json or {}).get("chatbot_state") or {})
    phase = chatbot_state.get("phase", "questionnaire")
    if phase == "advisory":
        session.status = SessionStatus.COMPLETED

    ai_db_message = DiagnosisMessage(
        session_id=session_id,
        role=MessageRole.AI,
        content=ai_text,
        language=message.language,
    )
    db.add(ai_db_message)

    # A typed answer shouldn't permanently drop the farmer back to text-only replies if they
    # asked for voice output - synthesize audio here too, same as the voice-input endpoint does,
    # so the response mode follows the farmer's stated preference regardless of how they answered.
    ai_audio = None
    if message.include_ai_audio:
        effective_language = message.language or chatbot_state.get("language") or "en"
        try:
            audio_base64, mime_type, filename = await _synthesize_voice_artifact_base64(
                text=ai_text,
                language_hint=effective_language,
            )
            ai_audio = VoiceArtifactResponse(
                filename=filename,
                mime_type=mime_type,
                base64_audio=audio_base64,
            )
        except RuntimeError as exc:
            if not isinstance(session.metadata_json, dict):
                session.metadata_json = {}
            session.metadata_json.setdefault("voice", {})
            session.metadata_json["voice"]["last_synthesis_error"] = str(exc)
            flag_modified(session, "metadata_json")

    await db.commit()
    await db.refresh(user_db_message)
    await db.refresh(ai_db_message)
    await invalidate_farm_context_cache(
        user_id=getattr(plot.farm, "user_id", None),
        farm_id=getattr(plot, "farm_id", None),
        plot_id=plot.id,
    )

    return DiagnosisChatTurnResponse(
        session_id=session.id,
        status=session.status,
        phase=phase,
        user_message=user_db_message,
        ai_message=ai_db_message,
        pending_question=pending_question,
        diagnosis_summary=chatbot_state.get("summary"),
        plot_memory_updated=plot_memory_updated,
        ai_audio=ai_audio,
    )


@router.post(
    "/diagnosis-sessions/{session_id}/voice-message",
    response_model=DiagnosisVoiceTurnResponse,
)
async def send_diagnosis_voice_message(
    session_id: int,
    audio: UploadFile = File(...),
    language: Optional[str] = Form(default=None),
    include_ai_audio: bool = Form(default=True),
    db: AsyncSession = Depends(get_db),
):
    """
    Advance a diagnosis conversation using voice input.

    The uploaded audio is transcribed first, then routed through the same
    diagnosis/advisory chat flow as the text endpoint.
    """
    session, plot = await _get_session_and_plot(session_id, db)
    turn_data = await _advance_voice_turn(
        session=session,
        plot=plot,
        audio_upload=audio,
        language=language,
        db=db,
    )

    ai_audio = None
    if include_ai_audio:
        try:
            audio_base64, mime_type, filename = await _synthesize_voice_artifact_base64(
                text=turn_data["ai_text"],
                language_hint=turn_data["effective_language"],
            )
            ai_audio = VoiceArtifactResponse(
                filename=filename,
                mime_type=mime_type,
                base64_audio=audio_base64,
            )
        except RuntimeError as exc:
            if not isinstance(turn_data["session"].metadata_json, dict):
                turn_data["session"].metadata_json = {}
            turn_data["session"].metadata_json.setdefault("voice", {})
            turn_data["session"].metadata_json["voice"]["last_synthesis_error"] = str(exc)
            flag_modified(turn_data["session"], "metadata_json")

    await db.commit()
    await db.refresh(turn_data["user_db_message"])
    await db.refresh(turn_data["ai_db_message"])
    await invalidate_farm_context_cache(
        user_id=getattr(turn_data["plot"].farm, "user_id", None),
        farm_id=getattr(turn_data["plot"], "farm_id", None),
        plot_id=turn_data["plot"].id,
    )

    return DiagnosisVoiceTurnResponse(
        session_id=turn_data["session"].id,
        status=turn_data["session"].status,
        phase=turn_data["phase"],
        transcript=turn_data["transcript"],
        user_message=turn_data["user_db_message"],
        ai_message=turn_data["ai_db_message"],
        pending_question=turn_data["pending_question"],
        diagnosis_summary=turn_data["diagnosis_summary"],
        plot_memory_updated=turn_data["plot_memory_updated"],
        ai_audio=ai_audio,
    )


@router.post(
    "/diagnosis-sessions/{session_id}/voice-message-audio",
    response_class=Response,
    responses={
        200: {
            "content": {"audio/mpeg": {}},
            "description": "Synthesized AI reply audio.",
        }
    },
)
async def send_diagnosis_voice_message_audio(
    session_id: int,
    audio: UploadFile = File(...),
    language: Optional[str] = Form(default=None),
    db: AsyncSession = Depends(get_db),
):
    """
    Advance a diagnosis conversation using voice input and return the AI reply
    directly as playable audio/mpeg.

    The conversation turn is still saved in the backend session history.
    """
    session, plot = await _get_session_and_plot(session_id, db)
    turn_data = await _advance_voice_turn(
        session=session,
        plot=plot,
        audio_upload=audio,
        language=language,
        db=db,
    )

    try:
        audio_bytes, mime_type, filename = await _synthesize_voice_artifact_bytes(
            text=turn_data["ai_text"],
            language_hint=turn_data["effective_language"],
        )
    except RuntimeError as exc:
        if not isinstance(turn_data["session"].metadata_json, dict):
            turn_data["session"].metadata_json = {}
        turn_data["session"].metadata_json.setdefault("voice", {})
        turn_data["session"].metadata_json["voice"]["last_synthesis_error"] = str(exc)
        flag_modified(turn_data["session"], "metadata_json")
        await db.commit()
        raise HTTPException(status_code=422, detail=str(exc))

    await db.commit()
    await invalidate_farm_context_cache(
        user_id=getattr(turn_data["plot"].farm, "user_id", None),
        farm_id=getattr(turn_data["plot"], "farm_id", None),
        plot_id=turn_data["plot"].id,
    )

    return _build_audio_response(
        audio_bytes=audio_bytes,
        mime_type=mime_type,
        filename=filename,
        session_id=turn_data["session"].id,
        phase=turn_data["phase"],
    )


@router.get(
    "/diagnosis-sessions/{session_id}/latest-ai-audio",
    response_class=Response,
    responses={
        200: {
            "content": {"audio/mpeg": {}},
            "description": "Latest AI reply synthesized as playable audio.",
        }
    },
)
async def get_latest_ai_audio(
    session_id: int,
    language: Optional[str] = None,
    db: AsyncSession = Depends(get_db),
):
    """
    Synthesize the most recent AI message in a diagnosis session and return it
    as playable audio/mpeg.

    This is useful when Swagger/browser playback for POST binary responses is
    unreliable.
    """
    result = await db.execute(
        select(DiagnosisSession).where(DiagnosisSession.id == session_id)
    )
    session = result.scalar_one_or_none()
    if not session:
        raise HTTPException(status_code=404, detail="Diagnosis session not found")

    result = await db.execute(
        select(DiagnosisMessage)
        .where(
            DiagnosisMessage.session_id == session_id,
            DiagnosisMessage.role == MessageRole.AI,
        )
        .order_by(desc(DiagnosisMessage.created_at), desc(DiagnosisMessage.id))
    )
    ai_message = result.scalars().first()
    if not ai_message or not ai_message.content.strip():
        raise HTTPException(status_code=404, detail="No AI message found for this diagnosis session")

    chatbot_state = ((session.metadata_json or {}).get("chatbot_state") or {})
    effective_language = language or ai_message.language or chatbot_state.get("language") or "en"
    phase = chatbot_state.get("phase", "questionnaire")

    try:
        audio_bytes, mime_type, filename = await _synthesize_voice_artifact_bytes(
            text=ai_message.content,
            language_hint=effective_language,
        )
    except RuntimeError as exc:
        if not isinstance(session.metadata_json, dict):
            session.metadata_json = {}
        session.metadata_json.setdefault("voice", {})
        session.metadata_json["voice"]["last_synthesis_error"] = str(exc)
        flag_modified(session, "metadata_json")
        await db.commit()
        raise HTTPException(status_code=422, detail=str(exc))

    return _build_audio_response(
        audio_bytes=audio_bytes,
        mime_type=mime_type,
        filename=filename,
        session_id=session.id,
        phase=phase,
    )


@router.get("/diagnosis-sessions/{session_id}", response_model=DiagnosisSessionResponse)
async def get_diagnosis_session(
    session_id: int,
    db: AsyncSession = Depends(get_db),
):
    """
    Get the full state of a diagnosis session including all messages.
    """
    result = await db.execute(
        select(DiagnosisSession)
        .options(selectinload(DiagnosisSession.messages))
        .where(DiagnosisSession.id == session_id)
    )
    session = result.scalar_one_or_none()
    if not session:
        raise HTTPException(status_code=404, detail="Diagnosis session not found")
    return session


@router.delete(
    "/plots/{plot_id}/diagnosis/active",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def dismiss_active_diagnosis(
    plot_id: int,
    db: AsyncSession = Depends(get_db),
):
    """
    Dismiss (clear) the active/latest diagnosis for a plot.
    Called when the farmer marks the alert as resolved from the scheduler or alerts panel.
    Only removes the latestDiagnosis entry; the full session history is retained in DB.
    """
    result = await db.execute(select(Plot).where(Plot.id == plot_id))
    plot = result.scalar_one_or_none()
    if not plot:
        raise HTTPException(status_code=404, detail="Plot not found")

    if not isinstance(plot.plot_metadata, dict):
        return  # nothing to clear

    ai_section = plot.plot_metadata.get("ai") or {}
    if "latestDiagnosis" not in ai_section:
        return  # already clear

    ai_section.pop("latestDiagnosis", None)
    ai_section.pop("activeTreatmentTask", None)
    plot.plot_metadata["ai"] = ai_section
    flag_modified(plot, "plot_metadata")
    await db.commit()
    if plot.farm_id:
        await invalidate_farm_context_cache(plot_id=plot.id, farm_id=plot.farm_id)
