from __future__ import annotations

import re
import logging
from typing import Any, Dict, List, Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import (
    AssistantMessage,
    AssistantMessageRole,
    AssistantSession,
    AssistantSessionStatus,
)
from app.schemas.ai import AssistantChatRequest, VoiceLanguage
from app.services.ai_context_service import AIContextError
from app.services.assistant_tools import ToolResult, run_image_diagnosis_tool
from app.services.farm_context_service import build_farm_context


INTENT_KEYWORDS = {
    "image_diagnosis_request": {"image", "photo", "picture", "upload", "diagnose", "detect", "scan"},
    "plant_problem": {"problem", "disease", "pest", "insect", "yellow", "spots", "wilting", "leaves", "symptom"},
    "irrigation_advice": {"irrigation", "irrigate", "water", "watering", "drip", "sprinkler"},
    "fertilization_advice": {"fertilizer", "fertilization", "nitrogen", "npk", "compost"},
    "what_if_scenario": {"what if", "scenario", "switch", "replace", "change to"},
    "crop_planning": {"plant", "planning", "crop plan", "tomatoes", "potatoes", "maize", "corn"},
    "unity_visualization_request": {"unity", "visualize", "show me", "3d", "map"},
    "farm_status": {"status", "attention", "compare", "current", "have", "farm", "plot", "crops"},
}

log = logging.getLogger(__name__)


def detect_assistant_intent(message: str) -> str:
    text = (message or "").lower()
    for intent, keywords in INTENT_KEYWORDS.items():
        if any(keyword in text for keyword in keywords):
            return intent
    if text.strip():
        return "general_farm_advice"
    return "unknown"


async def handle_assistant_chat_request(
    db: AsyncSession,
    request: AssistantChatRequest,
    image_bytes: Optional[bytes] = None,
    image_filename: Optional[str] = None,
) -> Dict[str, Any]:
    voice_language = normalize_voice_language(request.voice_language)
    request_language = voice_language.value if voice_language else request.language
    context = await build_farm_context(
        db=db,
        user_id=request.user_id,
        farm_id=request.farm_id,
        plot_id=request.plot_id,
    )
    session = await _get_or_create_session(db, request)
    _remember_voice_language(session, voice_language)
    intent = detect_assistant_intent(request.message)

    # -------------------------------------------------------------------
    # Image diagnosis tool path
    # -------------------------------------------------------------------
    tool_result: Optional[ToolResult] = None
    if image_bytes is not None and intent in {"plant_problem", "image_diagnosis_request"}:
        plot_id_str = str(request.plot_id) if request.plot_id is not None else "unknown"
        tool_result = run_image_diagnosis_tool(
            image_bytes=image_bytes,
            filename=image_filename or "upload.jpg",
            diagnosis_type=request.diagnosis_type or "symptom",
            plot_id=plot_id_str,
        )

    # -------------------------------------------------------------------
    # Generate reply (optional LLM, fallback to grounded deterministic)
    # -------------------------------------------------------------------
    from app.core.config import settings
    from app.services.llm_provider import generate_farm_response
    from app.services.llm_prompt_builder import build_system_prompt, build_conversation_history_messages
    from app.services.tool_registry import get_tool_spec_for_llm

    # Fetch last LLM_HISTORY_LIMIT messages from the DB
    history_query = (
        select(AssistantMessage)
        .where(AssistantMessage.session_id == session.id)
        .order_by(AssistantMessage.id.desc())
        .limit(settings.LLM_HISTORY_LIMIT)
    )
    history_result = await db.execute(history_query)
    db_history_messages = list(history_result.scalars().all())
    db_history_messages.reverse()

    history_msgs = build_conversation_history_messages([
        {
            "role": msg.role.value if hasattr(msg.role, "value") else str(msg.role),
            "content": msg.content,
        }
        for msg in db_history_messages
    ])

    tools_spec = get_tool_spec_for_llm()
    system_prompt = build_system_prompt(context, tools_spec, request_language)

    user_msg_for_llm = request.message
    if tool_result is not None:
        tool_status = "successful" if tool_result.success else "failed"
        tool_info = f"\n\n[System note: The user uploaded an image. Tool '{tool_result.tool_name}' executed. Status: {tool_status}. Output: {tool_result.output}. Error: {tool_result.error or 'None'}]"
        user_msg_for_llm = f"{request.message}{tool_info}"

    llm_result = await generate_farm_response(
        system_prompt=system_prompt,
        conversation_history=history_msgs,
        user_message=user_msg_for_llm,
        context=context,
    )

    if llm_result is not None:
        # LLM generated a grounded response successfully
        log.info("[assistant_service] Assistant response generated by provider '%s'", llm_result.provider)
        requires_image = False
        suggested_actions = []
        if not context.get("farms"):
            suggested_actions = ["create_farm", "create_plot"]
        elif tool_result is not None:
            status = tool_result.output.get("status")
            if status in {"not_corn", "need_closer_image", "error"}:
                requires_image = True
                suggested_actions = ["upload_diagnosis_image"]
            else:
                suggested_actions = ["view_plot_records", "consult_agronomist"]
        elif intent in {"plant_problem", "image_diagnosis_request"}:
            requires_image = True
            suggested_actions = ["upload_diagnosis_image"]
        else:
            suggested_actions = ["ask_advisor"]

        reply = {
            "answer": llm_result.answer,
            "requires_image": requires_image,
            "suggested_actions": suggested_actions,
        }
    else:
        # Fallback to deterministic reply
        log.info("[assistant_service] Assistant response using deterministic fallback")
        if tool_result is not None:
            reply = generate_diagnosis_tool_reply(tool_result, context, request.plot_id)
        else:
            reply = generate_grounded_reply(request.message, intent, context)


    # -------------------------------------------------------------------
    # Persist user message
    # -------------------------------------------------------------------
    user_message = AssistantMessage(
        session_id=session.id,
        role=AssistantMessageRole.USER,
        content=request.message,
        language=request_language,
        intent=intent,
        context_snapshot_json=context,
    )
    db.add(user_message)
    await db.flush()

    # -------------------------------------------------------------------
    # Persist assistant message (with tool_calls_json when diagnosis ran)
    # -------------------------------------------------------------------
    tool_calls_json: List[Dict[str, Any]] = []
    if tool_result is not None:
        tool_calls_json = [tool_result.to_dict()]

    assistant_message = AssistantMessage(
        session_id=session.id,
        role=AssistantMessageRole.ASSISTANT,
        content=reply["answer"],
        language=request_language,
        intent=intent,
        context_snapshot_json=context,
        tool_calls_json=tool_calls_json,
    )
    db.add(assistant_message)
    await db.flush()
    await db.commit()

    return {
        "session_id": session.id,
        "message_id": assistant_message.id,
        "answer": reply["answer"],
        "intent": intent,
        "context_used": context.get("summary", {}),
        "requires_image": reply["requires_image"],
        "suggested_actions": reply["suggested_actions"],
    }


async def _get_or_create_session(db: AsyncSession, request: AssistantChatRequest) -> AssistantSession:
    if request.session_id is not None:
        result = await db.execute(
            select(AssistantSession).where(
                AssistantSession.id == request.session_id,
                AssistantSession.user_id == request.user_id,
            )
        )
        session = result.scalar_one_or_none()
        if session is None:
            raise AIContextError(
                f"Assistant session with id {request.session_id} was not found for user {request.user_id}",
                status_code=404,
            )
        return session

    voice_language = normalize_voice_language(request.voice_language)
    session = AssistantSession(
        user_id=request.user_id,
        title=_build_session_title(request.message),
        status=AssistantSessionStatus.ACTIVE,
        metadata_json={
            "farm_id": request.farm_id,
            "plot_id": request.plot_id,
            "language": request.language,
            "voice_language": voice_language.value if voice_language else None,
        },
    )
    db.add(session)
    await db.flush()
    return session


def _build_session_title(message: str) -> str:
    title = " ".join((message or "").strip().split())
    return title[:80] or "Farm advisor chat"


def normalize_voice_language(value: Optional[VoiceLanguage | str]) -> Optional[VoiceLanguage]:
    if value is None:
        return None
    if isinstance(value, VoiceLanguage):
        return value
    return VoiceLanguage(value)


def _remember_voice_language(session: AssistantSession, voice_language: Optional[VoiceLanguage]) -> None:
    if voice_language is None:
        return
    metadata = session.metadata_json if isinstance(session.metadata_json, dict) else {}
    metadata["voice_language"] = voice_language.value
    session.metadata_json = metadata


def generate_diagnosis_tool_reply(
    tool_result: ToolResult,
    context: Dict[str, Any],
    plot_id: Optional[int] = None,
) -> Dict[str, Any]:
    """Build a grounded natural-language reply from an image diagnosis ToolResult."""
    output = tool_result.output
    status = output.get("status", "error")
    label = output.get("label")
    confidence = output.get("confidence", 0.0)
    mocked = output.get("mocked", False)

    # Resolve plot context for narrative
    farms = context.get("farms", [])
    plots = [p for farm in farms for p in farm.get("plots", [])]
    plot_ctx: Optional[Dict[str, Any]] = None
    if plot_id is not None:
        plot_ctx = next((p for p in plots if p.get("id") == plot_id), None)
    if plot_ctx is None and plots:
        plot_ctx = plots[0]

    plot_label = "your plot"
    if plot_ctx:
        plot_label = (
            f"plot {plot_ctx.get('external_plot_id') or plot_ctx.get('plot_identifier') or plot_id}"
        )

    mock_note = " (Note: ML model was unavailable; this is a simulated result.)" if mocked else ""

    if status == "success" and label:
        confidence_pct = f"{confidence:.0%}"
        answer = (
            f"The image diagnosis for {plot_label} detected **{label}** with "
            f"{confidence_pct} confidence.{mock_note} "
            "I recommend checking recent crop and soil records for this plot and consulting "
            "an agronomist if symptoms persist."
        )
        return _reply(answer, suggested_actions=["view_plot_records", "consult_agronomist"])

    if status == "not_corn":
        return _reply(
            f"No maize was detected in the image submitted for {plot_label}. "
            "Please upload a clear photo of the maize plant you are concerned about.",
            requires_image=True,
            suggested_actions=["upload_diagnosis_image"],
        )

    if status == "need_closer_image":
        return _reply(
            f"The image for {plot_label} was too distant for reliable detection. "
            "Please take a closer photo of the affected leaf or stem.",
            requires_image=True,
            suggested_actions=["upload_diagnosis_image"],
        )

    # Generic failure
    error_msg = output.get("message") or "Diagnosis could not be completed."
    return _reply(
        f"The diagnosis tool could not process the image for {plot_label}: {error_msg} "
        "Please try again with a clearer image.",
        requires_image=True,
        suggested_actions=["upload_diagnosis_image"],
    )


def generate_grounded_reply(message: str, intent: str, context: Dict[str, Any]) -> Dict[str, Any]:
    farms = context.get("farms", [])
    plots = [plot for farm in farms for plot in farm.get("plots", [])]

    if not farms:
        return _reply(
            "I don't have any farms for this user yet. Create a farm and at least one plot first, then I can advise using that live farm data.",
            suggested_actions=["create_farm", "create_plot"],
        )

    missing_answer = _answer_missing_requested_data(message, plots)
    if missing_answer:
        return _reply(missing_answer)

    if intent in {"plant_problem", "image_diagnosis_request"}:
        return _reply(
            "I can help with this plant problem using your farm records, but I need an image to run diagnosis. Upload a plant image for the affected plot and I can explain the result.",
            requires_image=True,
            suggested_actions=["upload_diagnosis_image"],
        )

    selected_plot = _find_plot_in_message(message, plots)
    if selected_plot:
        return _reply(_describe_plot(selected_plot))

    if _asks_for_current_crops(message, intent):
        return _reply(_describe_current_crops(plots))

    if intent == "irrigation_advice":
        return _reply(_describe_irrigation(plots))

    if intent == "fertilization_advice":
        return _reply(_describe_fertilization(plots))

    if intent == "what_if_scenario":
        return _reply(
            "I can discuss what-if scenarios using your current farm layout and crop records. I do not have a simulation model connected yet, so I can compare against stored plot soil, crop, irrigation, and computed data only."
        )

    if intent == "unity_visualization_request":
        return _reply(
            "The Unity-ready farm layout is available from the backend using the current farm and plot records. Computed agronomy data stays separate from the structural Unity payload."
        )

    return _reply(_describe_farm_status(farms, plots))


def _reply(answer: str, requires_image: bool = False, suggested_actions: Optional[List[str]] = None) -> Dict[str, Any]:
    return {
        "answer": answer,
        "requires_image": requires_image,
        "suggested_actions": suggested_actions or [],
    }


def _asks_for_current_crops(message: str, intent: str) -> bool:
    text = message.lower()
    return intent == "farm_status" and ("crop" in text or "crops" in text or "what do i have" in text)


def _answer_missing_requested_data(message: str, plots: List[Dict[str, Any]]) -> Optional[str]:
    text = message.lower()
    if "ph" not in text:
        return None

    has_ph = any(_dict_get(plot.get("soil_details", {}), "ph") is not None for plot in plots)
    if not has_ph:
        return "I don't have soil pH data in the current farm records yet."
    return None


def _find_plot_in_message(message: str, plots: List[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    text = message.lower()
    for plot in plots:
        identifiers = [
            plot.get("external_plot_id"),
            plot.get("plot_identifier"),
            str(plot.get("id")) if plot.get("id") is not None else None,
        ]
        if any(identifier and re.search(rf"\b{re.escape(str(identifier).lower())}\b", text) for identifier in identifiers):
            return plot
    return plots[0] if len(plots) == 1 and ("plot" in text or "field" in text) else None


def _describe_current_crops(plots: List[Dict[str, Any]]) -> str:
    crop_lines = []
    for plot in plots:
        crop = plot.get("crop_details") or {}
        crop_type = crop.get("type")
        if crop_type:
            plot_id = plot.get("external_plot_id") or plot.get("plot_identifier") or plot.get("id")
            crop_lines.append(f"{crop_type} in plot {plot_id}")

    if not crop_lines:
        return "I don't have crop type data stored for your plots yet."

    return "Your current crops from the farm records are: " + "; ".join(crop_lines) + "."


def _describe_plot(plot: Dict[str, Any]) -> str:
    plot_id = plot.get("external_plot_id") or plot.get("plot_identifier") or plot.get("id")
    crop = plot.get("crop_details") or {}
    soil = plot.get("soil_details") or {}
    computed = plot.get("computed") or {}
    parts = [f"Plot {plot_id} is marked as {plot.get('status') or 'status unavailable'}."]

    if crop.get("type"):
        parts.append(f"Crop: {crop.get('type')}.")
    else:
        parts.append("Crop data is not available for this plot.")

    if soil:
        parts.append(f"Soil data: {soil}.")
    else:
        parts.append("Soil data is not available for this plot.")

    growth = computed.get("growth") or {}
    if growth:
        parts.append(f"Growth data: {growth}.")

    return " ".join(parts)


def _describe_irrigation(plots: List[Dict[str, Any]]) -> str:
    lines = []
    for plot in plots:
        crop = plot.get("crop_details") or {}
        irrigation = crop.get("irrigation") or {}
        if irrigation:
            plot_id = plot.get("external_plot_id") or plot.get("plot_identifier") or plot.get("id")
            lines.append(f"plot {plot_id}: {irrigation}")
    if not lines:
        return "I don't have irrigation data stored for these plots yet."
    return "Stored irrigation data: " + "; ".join(lines) + "."


def _describe_fertilization(plots: List[Dict[str, Any]]) -> str:
    lines = []
    for plot in plots:
        crop = plot.get("crop_details") or {}
        fertilization = crop.get("fertilization") or {}
        if fertilization:
            plot_id = plot.get("external_plot_id") or plot.get("plot_identifier") or plot.get("id")
            lines.append(f"plot {plot_id}: {fertilization}")
    if not lines:
        return "I don't have fertilization data stored for these plots yet."
    return "Stored fertilization data: " + "; ".join(lines) + "."


def _describe_farm_status(farms: List[Dict[str, Any]], plots: List[Dict[str, Any]]) -> str:
    farm_ids = [farm.get("farm_identifier") or farm.get("id") for farm in farms]
    return (
        f"I found {len(farms)} farm(s) and {len(plots)} plot(s) in the live database context. "
        f"Farm IDs: {', '.join(str(farm_id) for farm_id in farm_ids)}. "
        "Ask about crops, plots, irrigation, fertilization, or a what-if scenario and I will stay grounded in these records."
    )


def _dict_get(payload: Dict[str, Any], key: str) -> Any:
    for current_key, value in payload.items():
        if str(current_key).lower() == key.lower():
            return value
    return None
