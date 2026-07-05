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


# ---------------------------------------------------------------------------
# Label humanisation — mirrors chatbot_service._humanize_label
# ---------------------------------------------------------------------------

_FRIENDLY_LABEL_MAP: Dict[str, str] = {
    "Northern_Leaf_Blight": "Northern Leaf Blight",
    "Common_Rust": "Common Rust",
    "Gray_Leaf_Spot": "Gray Leaf Spot",
    "Blight": "Blight",
    "Potassium_Deficiency": "Potassium Deficiency",
    "Phosphorus_Deficiency": "Phosphorus Deficiency",
    "Red_spider": "Red Spider Mite",
    "Leaf_Beetle": "Leaf Beetle",
    "grasshoper": "Grasshopper",
    "weevil": "Weevil",
    "aphids": "Aphids",
    "earwig": "Earwig",
    "sticky_insect": "Sticky Insect",
    "yellow_striped_flea_beetle": "Yellow Striped Flea Beetle",
}


def _humanize_label(raw_label: str) -> str:
    """Return a farmer-friendly plain-text version of a raw ML classifier label."""
    return _FRIENDLY_LABEL_MAP.get(str(raw_label), str(raw_label).replace("_", " "))


# ---------------------------------------------------------------------------
# Jargon guard — lightweight, read-only: logs a warning, never mutates text
# ---------------------------------------------------------------------------

_JARGON_PATTERNS = [
    (re.compile(r"/api/v\d+/"), "API path"),
    (re.compile(r"\bendpoint\b", re.IGNORECASE), 'technical term "endpoint"'),
    (re.compile(r"\b[A-Z][a-z]+(?:_[A-Z][a-z]+)+\b"), "raw ML label with underscores"),
]


def _check_jargon(text: str, source: str = "") -> None:
    """Log a warning if *text* contains technical jargon that should not
    reach a farmer (API paths, raw ML labels, etc.).  Never mutates *text*."""
    for pattern, label in _JARGON_PATTERNS:
        if pattern.search(text):
            log.warning(
                "[jargon_check] Response may contain %s (%s). Snippet: %.100s",
                label,
                source or "assistant_service",
                text[:100],
            )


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

# ---------------------------------------------------------------------------
# Localisation — all user-visible fallback strings, keyed by (message_key, lang)
# Supported lang codes: "en" (default), "ar" (Modern Standard Arabic), "leb" (Lebanese dialect)
# ---------------------------------------------------------------------------

_MESSAGES: Dict[str, Dict[str, str]] = {
    "session_title_default": {
        "en": "Farm advisor chat",
        "ar": "محادثة مستشار المزرعة",
        "leb": "شات مستشار الأرض",
    },
    "no_farms": {
        "en": (
            "I don't have any farms for this user yet. "
            "Create a farm and at least one plot first, then I can advise using that live farm data."
        ),
        "ar": (
            "لا توجد مزارع لهذا المستخدم بعد. "
            "أنشئ مزرعة وقطعة أرض واحدة على الأقل أولاً، "
            "ثم يمكنني تقديم المشورة باستخدام بيانات مزرعتك الفعلية."
        ),
        "leb": (
            "ما في مزارع لهالمستخدم لحتى. "
            "نشئ مزرعة وقطعة أرض أولاً، وبعدين فيني ساعدك بناءً على بيانات أرضك."
        ),
    },
    "need_image_for_diagnosis": {
        "en": (
            "I can help with this plant problem using your farm records, but I need an image to run diagnosis. "
            "Upload a plant image for the affected plot and I can explain the result."
        ),
        "ar": (
            "يمكنني المساعدة في هذه المشكلة النباتية باستخدام سجلات مزرعتك، "
            "لكنني أحتاج إلى صورة لإجراء التشخيص. "
            "ارفع صورة نبات للقطعة المتضررة وسأشرح لك النتيجة."
        ),
        "leb": (
            "فيني ساعدك بهالمشكلة النباتية بسجلات أرضك، "
            "بس محتاج صورة لإجراء التشخيص. "
            "ارفع صورة للنبتة المتضررة وبشرح لك النتيجة."
        ),
    },
    "what_if_no_simulation": {
        "en": (
            "I can discuss what-if scenarios using your current farm layout and crop records. "
            "I do not have a simulation model connected yet, so I can compare against stored plot soil, "
            "crop, irrigation, and computed data only."
        ),
        "ar": (
            "يمكنني مناقشة سيناريوهات افتراضية باستخدام تخطيط مزرعتك الحالي وسجلات المحاصيل. "
            "ليس لدي نموذج محاكاة متصل حتى الآن، "
            "لذا يمكنني المقارنة فقط بناءً على بيانات التربة والمحصول والري والبيانات المحسوبة المخزنة."
        ),
        "leb": (
            "فيني نتناقش عن سيناريوهات افتراضية بناءً على تخطيط أرضك وسجلات المحاصيل. "
            "ما في عندي نموذج محاكاة لحتى، "
            "بس فيني قارن على أساس بيانات التربة والمحصول والري المخزنة."
        ),
    },
    "unity_layout": {
        "en": (
            "The Unity-ready farm layout is available from the backend using the current farm and plot records. "
            "Computed agronomy data stays separate from the structural Unity payload."
        ),
        "ar": (
            "تخطيط المزرعة الجاهز لـ Unity متاح من الخادم الخلفي باستخدام سجلات المزرعة والقطع الحالية. "
            "تظل البيانات الزراعية المحسوبة منفصلة عن الحمولة الهيكلية لـ Unity."
        ),
        "leb": (
            "تخطيط المزرعة لـ Unity متاح من السيرفر باستخدام سجلات المزرعة والقطع الحالية. "
            "البيانات الزراعية المحسوبة بتبقى منفصلة عن الـ Unity payload."
        ),
    },
    "no_soil_ph": {
        "en": "I don't have soil pH data in the current farm records yet.",
        "ar": "لا تتوفر بيانات درجة حموضة التربة في سجلات المزرعة الحالية بعد.",
        "leb": "ما في بيانات درجة حموضة التربة بسجلات المزرعة لحتى.",
    },
    "no_crop_data": {
        "en": "I don't have crop type data stored for your plots yet.",
        "ar": "لا تتوفر بيانات نوع المحصول المخزنة لقطعك بعد.",
        "leb": "ما في بيانات نوع المحصول مخزنة لقطعك لحتى.",
    },
    "current_crops_prefix": {
        "en": "Your current crops from the farm records are: ",
        "ar": "محاصيلك الحالية من سجلات المزرعة هي: ",
        "leb": "محاصيلك الحالية من سجلات الأرض هي: ",
    },
    "crop_in_plot": {
        "en": "{crop_type} in plot {plot_id}",
        "ar": "{crop_type} في القطعة {plot_id}",
        "leb": "{crop_type} بالقطعة {plot_id}",
    },
    "no_irrigation_data": {
        "en": "I don't have irrigation data stored for these plots yet.",
        "ar": "لا تتوفر بيانات الري المخزنة لهذه القطع بعد.",
        "leb": "ما في بيانات ري مخزنة لهالقطع لحتى.",
    },
    "irrigation_data_prefix": {
        "en": "Stored irrigation data: ",
        "ar": "بيانات الري المخزنة: ",
        "leb": "بيانات الري المخزنة: ",
    },
    "no_fertilization_data": {
        "en": "I don't have fertilization data stored for these plots yet.",
        "ar": "لا تتوفر بيانات التسميد المخزنة لهذه القطع بعد.",
        "leb": "ما في بيانات تسميد مخزنة لهالقطع لحتى.",
    },
    "fertilization_data_prefix": {
        "en": "Stored fertilization data: ",
        "ar": "بيانات التسميد المخزنة: ",
        "leb": "بيانات التسميد المخزنة: ",
    },
    "plot_data_line": {
        "en": "plot {plot_id}: {data}",
        "ar": "القطعة {plot_id}: {data}",
        "leb": "القطعة {plot_id}: {data}",
    },
    "irrigation_recommendation_prefix": {
        "en": "Real irrigation recommendation, computed from current soil moisture and rainfall: ",
        "ar": "توصية الري الفعلية، محسوبة من رطوبة التربة والأمطار الحالية: ",
        "leb": "توصية الري الفعلية، محسوبة من رطوبة التربة والأمطار الحالية: ",
    },
    "irrigation_recommendation_line": {
        "en": "plot {plot_id} {status} ({urgency} urgency) - {reason}.",
        "ar": "القطعة {plot_id} {status} (أولوية {urgency}) - {reason}.",
        "leb": "القطعة {plot_id} {status} (أولوية {urgency}) - {reason}.",
    },
    "needs_water": {
        "en": "needs irrigation",
        "ar": "تحتاج ري",
        "leb": "بدها ري",
    },
    "adequate_water": {
        "en": "does not need irrigation right now",
        "ar": "لا تحتاج ري الآن",
        "leb": "ما بدها ري هلق",
    },
    "fertilization_recommendation_prefix": {
        "en": "Real fertilization recommendation, computed from nitrogen level and growth stage: ",
        "ar": "توصية التسميد الفعلية، محسوبة من مستوى النيتروجين ومرحلة النمو: ",
        "leb": "توصية التسميد الفعلية، محسوبة من مستوى النيتروجين ومرحلة النمو: ",
    },
    "fertilization_recommendation_line": {
        "en": "plot {plot_id} {status} ({urgency} urgency) - {reason}.",
        "ar": "القطعة {plot_id} {status} (أولوية {urgency}) - {reason}.",
        "leb": "القطعة {plot_id} {status} (أولوية {urgency}) - {reason}.",
    },
    "needs_fertilization": {
        "en": "needs fertilization",
        "ar": "تحتاج تسميد",
        "leb": "بدها تسميد",
    },
    "adequate_fertilization": {
        "en": "does not need fertilization right now",
        "ar": "لا تحتاج تسميد الآن",
        "leb": "ما بدها تسميد هلق",
    },
    "farm_status": {
        "en": (
            "You have {farms} {farm_word} and {plots} {plot_word} on record{farm_names_clause}. "
            "Ask about crops, plots, irrigation, fertilization, or a what-if scenario "
            "and I will stay grounded in these records."
        ),
        "ar": (
            "لديك {farms} مزرعة و{plots} قطعة أرض مسجّلة{farm_names_clause}. "
            "اسأل عن المحاصيل أو القطع أو الري أو التسميد أو سيناريو افتراضي "
            "وسأبقى ملتزماً بهذه السجلات."
        ),
        "leb": (
            "عندك {farms} مزرعة و{plots} قطعة أرض مسجّلة{farm_names_clause}. "
            "سأل عن المحاصيل أو القطع أو الري أو التسميد وبكون مبني على هالسجلات."
        ),
    },
    "farm_names_clause": {
        "en": " ({farm_names})",
        "ar": " ({farm_names})",
        "leb": " ({farm_names})",
    },
    "mock_note": {
        "en": " (Note: ML model was unavailable; this is a simulated result.)",
        "ar": " (ملاحظة: نموذج التعلم الآلي غير متاح؛ هذه نتيجة محاكاة.)",
        "leb": " (ملاحظة: نموذج الذكاء الاصطناعي مش متاح؛ هيدي نتيجة محاكاة.)",
    },
    "diagnosis_recommend": {
        "en": (
            "I recommend checking recent crop and soil records for this plot and consulting "
            "an agronomist if symptoms persist."
        ),
        "ar": (
            "أوصي بمراجعة سجلات المحصول والتربة الأخيرة لهذه القطعة واستشارة متخصص زراعي "
            "إذا استمرت الأعراض."
        ),
        "leb": (
            "نصحك تراجع سجلات المحصول والتربة لهالقطعة وتستشير متخصص زراعي "
            "إذا كملت الأعراض."
        ),
    },
    "diagnosis_success": {
        "en": (
            "The image diagnosis for {plot_label} detected **{label}** "
            "with {confidence_pct} confidence.{mock_note} {recommend}"
        ),
        "ar": (
            "كشف تشخيص الصورة لـ {plot_label} عن **{label}** "
            "بنسبة ثقة {confidence_pct}.{mock_note} {recommend}"
        ),
        "leb": (
            "تشخيص الصورة لـ {plot_label} كشف عن **{label}** "
            "بنسبة ثقة {confidence_pct}.{mock_note} {recommend}"
        ),
    },
    "diagnosis_not_corn": {
        "en": (
            "No maize was detected in the image submitted for {plot_label}. "
            "Please upload a clear photo of the maize plant you are concerned about."
        ),
        "ar": (
            "لم يتم اكتشاف ذرة في الصورة المرسلة لـ {plot_label}. "
            "يرجى رفع صورة واضحة لنبتة الذرة التي تقلقك."
        ),
        "leb": (
            "ما انكشفت ذرة بالصورة اللي ارسلتها لـ {plot_label}. "
            "ارفع صورة واضحة لنبتة الذرة اللي مهتم فيها."
        ),
    },
    "diagnosis_need_closer": {
        "en": (
            "The image for {plot_label} was too distant for reliable detection. "
            "Please take a closer photo of the affected leaf or stem."
        ),
        "ar": (
            "كانت الصورة الخاصة بـ {plot_label} بعيدة جداً للتشخيص الموثوق. "
            "يرجى التقاط صورة أقرب للورقة أو الساق المتضررة."
        ),
        "leb": (
            "الصورة لـ {plot_label} كانت بعيدة كتير للتشخيص الصح. "
            "خد صورة أقرب للورقة أو الساق المتضررة."
        ),
    },
    "diagnosis_error": {
        "en": (
            "The diagnosis tool could not process the image for {plot_label}: "
            "{error_msg} Please try again with a clearer image."
        ),
        "ar": (
            "لم تستطع أداة التشخيص معالجة الصورة لـ {plot_label}: "
            "{error_msg} يرجى المحاولة مجدداً بصورة أوضح."
        ),
        "leb": (
            "أداة التشخيص ما قدرت تعالج الصورة لـ {plot_label}: "
            "{error_msg} جرب تاني بصورة أوضح."
        ),
    },
    "plot_status_unavailable": {
        "en": "status unavailable",
        "ar": "الحالة غير متاحة",
        "leb": "الحالة مش متاحة",
    },
    "plot_header": {
        "en": "Plot {plot_id} is marked as {status}.",
        "ar": "القطعة {plot_id} مصنفة كـ {status}.",
        "leb": "القطعة {plot_id} مصنفة كـ {status}.",
    },
    "plot_crop": {
        "en": "Crop: {crop_type}.",
        "ar": "المحصول: {crop_type}.",
        "leb": "المحصول: {crop_type}.",
    },
    "plot_no_crop": {
        "en": "Crop data is not available for this plot.",
        "ar": "بيانات المحصول غير متاحة لهذه القطعة.",
        "leb": "بيانات المحصول مش متاحة لهالقطعة.",
    },
    "plot_soil": {
        "en": "Soil data: {soil}.",
        "ar": "بيانات التربة: {soil}.",
        "leb": "بيانات التربة: {soil}.",
    },
    "plot_no_soil": {
        "en": "Soil data is not available for this plot.",
        "ar": "بيانات التربة غير متاحة لهذه القطعة.",
        "leb": "بيانات التربة مش متاحة لهالقطعة.",
    },
    "plot_growth": {
        "en": "Growth data: {growth}.",
        "ar": "بيانات النمو: {growth}.",
        "leb": "بيانات النمو: {growth}.",
    },
}


def _fb(key: str, language: str, **kwargs: Any) -> str:
    """Return a localized fallback message for *key* in *language*.

    Falls back to English for unrecognised language codes or missing keys.
    ``**kwargs`` are applied as :meth:`str.format` placeholders.
    """
    lang = language if language in ("ar", "leb") else "en"
    bucket = _MESSAGES.get(key, {})
    template = bucket.get(lang) or bucket.get("en", f"[missing message: {key}]")
    return template.format(**kwargs) if kwargs else template


# ---------------------------------------------------------------------------
# Intent detection
# ---------------------------------------------------------------------------

def detect_assistant_intent(message: str) -> str:
    text = (message or "").lower()
    for intent, keywords in INTENT_KEYWORDS.items():
        if any(keyword in text for keyword in keywords):
            return intent
    if text.strip():
        return "general_farm_advice"
    return "unknown"


# ---------------------------------------------------------------------------
# Main assistant entry point
# ---------------------------------------------------------------------------

async def handle_assistant_chat_request(
    db: AsyncSession,
    request: AssistantChatRequest,
    image_bytes: Optional[bytes] = None,
    image_filename: Optional[str] = None,
) -> Dict[str, Any]:
    voice_language = normalize_voice_language(request.voice_language)
    request_language: str = (voice_language.value if voice_language else request.language) or "en"
    context = await build_farm_context(
        db=db,
        user_id=request.user_id,
        farm_id=request.farm_id,
        plot_id=request.plot_id,
    )
    session = await _get_or_create_session(db, request, language=request_language)
    _remember_voice_language(session, voice_language)
    intent = detect_assistant_intent(request.message)

    # -------------------------------------------------------------------
    # Image diagnosis tool path
    # -------------------------------------------------------------------
    tool_result: Optional[ToolResult] = None
    if image_bytes is not None:
        # Run the ML diagnosis tool whenever an image is provided — don't gate on intent
        # keyword matching. The user explicitly uploaded a photo; that is intent enough.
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
        tool_info = (
            f"\n\n[System note: The user uploaded an image. Tool '{tool_result.tool_name}' executed. "
            f"Status: {tool_status}. Output: {tool_result.output}. Error: {tool_result.error or 'None'}]"
        )
        user_msg_for_llm = f"{request.message}{tool_info}"

    # Tool outcomes like "not_corn" / "need_closer_image" / "error" are simple, fixed bot
    # replies (e.g. "please upload a clearer photo") — not real farming questions. Sending
    # these to the LLM bought nothing but risk: the model would pad the short answer with
    # unrelated farm context it was handed (reciting other plots, raw IDs, etc.) and add a
    # slow round trip for a message that's identical every time anyway. Skip straight to the
    # clean deterministic reply for these statuses; still let the LLM handle a *successful*
    # diagnosis (real, varying content) and every non-image question.
    tool_status_value = tool_result.output.get("status") if tool_result is not None else None
    skip_llm_for_tool_status = tool_status_value in {"not_corn", "need_closer_image", "error"}

    llm_result = None
    if not skip_llm_for_tool_status:
        llm_result = await generate_farm_response(
            system_prompt=system_prompt,
            conversation_history=history_msgs,
            user_message=user_msg_for_llm,
            context=context,
            intent=intent,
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
        # Fallback to deterministic reply — use request_language for localisation
        log.info("[assistant_service] Assistant response using deterministic fallback")
        if tool_result is not None:
            reply = generate_diagnosis_tool_reply(
                tool_result, context, request.plot_id, language=request_language
            )
        else:
            reply = generate_grounded_reply(
                request.message, intent, context, language=request_language
            )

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

    _check_jargon(reply["answer"], "handle_assistant_chat_request")
    return {
        "session_id": session.id,
        "message_id": assistant_message.id,
        "answer": reply["answer"],
        "intent": intent,
        "context_used": context.get("summary", {}),
        "requires_image": reply["requires_image"],
        "suggested_actions": reply["suggested_actions"],
    }


# ---------------------------------------------------------------------------
# Session helpers
# ---------------------------------------------------------------------------

async def _get_or_create_session(
    db: AsyncSession,
    request: AssistantChatRequest,
    language: str = "en",
) -> AssistantSession:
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
        title=_build_session_title(request.message, language=language),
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


def _build_session_title(message: str, language: str = "en") -> str:
    title = " ".join((message or "").strip().split())
    return title[:80] or _fb("session_title_default", language)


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


# ---------------------------------------------------------------------------
# Deterministic reply builders
# ---------------------------------------------------------------------------

def generate_diagnosis_tool_reply(
    tool_result: ToolResult,
    context: Dict[str, Any],
    plot_id: Optional[int] = None,
    language: str = "en",
) -> Dict[str, Any]:
    """Build a grounded natural-language reply from an image diagnosis ToolResult."""
    output = tool_result.output
    status = output.get("status", "error")
    label = output.get("label")
    confidence = output.get("confidence", 0.0)
    mocked = output.get("mocked", False)

    # Resolve plot context for narrative. Only reference a specific plot when the caller
    # actually identified one (a real per-plot diagnosis session) — defaulting to "the first
    # plot in the farm" when none was specified would falsely imply the photo was matched to
    # a plot the farmer never picked. And when we do reference a plot, use its farm name / crop
    # type, never the raw auto-generated plot_identifier/external_plot_id code — those are
    # internal database codes, not something a farmer recognizes or wants read aloud.
    farms = context.get("farms", [])
    plots = [p for farm in farms for p in farm.get("plots", [])]
    plot_ctx: Optional[Dict[str, Any]] = None
    if plot_id is not None:
        plot_ctx = next((p for p in plots if p.get("id") == plot_id), None)

    plot_label = "your plot"
    if plot_ctx:
        crop_type = (plot_ctx.get("crop_details") or {}).get("type")
        farm_name = next(
            (f.get("name") for f in farms if plot_ctx in f.get("plots", [])), None
        )
        if crop_type and farm_name:
            plot_label = f"your {crop_type} plot on {farm_name}"
        elif farm_name:
            plot_label = f"your plot on {farm_name}"
        else:
            plot_label = "your plot"

    mock_note = _fb("mock_note", language) if mocked else ""

    if status == "success" and label:
        confidence_pct = f"{confidence:.0%}"
        friendly_label = _humanize_label(label)
        recommend = _fb("diagnosis_recommend", language)
        answer = _fb(
            "diagnosis_success",
            language,
            plot_label=plot_label,
            label=friendly_label,
            confidence_pct=confidence_pct,
            mock_note=mock_note,
            recommend=recommend,
        )
        return _reply(answer, suggested_actions=["view_plot_records", "consult_agronomist"])

    if status == "not_corn":
        return _reply(
            _fb("diagnosis_not_corn", language, plot_label=plot_label),
            requires_image=True,
            suggested_actions=["upload_diagnosis_image"],
        )

    if status == "need_closer_image":
        return _reply(
            _fb("diagnosis_need_closer", language, plot_label=plot_label),
            requires_image=True,
            suggested_actions=["upload_diagnosis_image"],
        )

    # Generic failure
    error_msg = output.get("message") or "Diagnosis could not be completed."
    return _reply(
        _fb("diagnosis_error", language, plot_label=plot_label, error_msg=error_msg),
        requires_image=True,
        suggested_actions=["upload_diagnosis_image"],
    )


def generate_grounded_reply(
    message: str,
    intent: str,
    context: Dict[str, Any],
    language: str = "en",
) -> Dict[str, Any]:
    farms = context.get("farms", [])
    plots = [plot for farm in farms for plot in farm.get("plots", [])]

    if not farms:
        return _reply(
            _fb("no_farms", language),
            suggested_actions=["create_farm", "create_plot"],
        )

    missing_answer = _answer_missing_requested_data(message, plots, language=language)
    if missing_answer:
        return _reply(missing_answer)

    if intent in {"plant_problem", "image_diagnosis_request"}:
        return _reply(
            _fb("need_image_for_diagnosis", language),
            requires_image=True,
            suggested_actions=["upload_diagnosis_image"],
        )

    selected_plot = _find_plot_in_message(message, plots)
    if selected_plot:
        return _reply(_describe_plot(selected_plot, language=language))

    if _asks_for_current_crops(message, intent):
        return _reply(_describe_current_crops(plots, language=language))

    if intent == "irrigation_advice":
        return _reply(_describe_irrigation(plots, language=language))

    if intent == "fertilization_advice":
        return _reply(_describe_fertilization(plots, language=language))

    if intent == "what_if_scenario":
        return _reply(_fb("what_if_no_simulation", language))

    if intent == "unity_visualization_request":
        return _reply(_fb("unity_layout", language))

    return _reply(_describe_farm_status(farms, plots, language=language))


def _reply(answer: str, requires_image: bool = False, suggested_actions: Optional[List[str]] = None) -> Dict[str, Any]:
    return {
        "answer": answer,
        "requires_image": requires_image,
        "suggested_actions": suggested_actions or [],
    }


# ---------------------------------------------------------------------------
# Predicate helpers
# ---------------------------------------------------------------------------

def _asks_for_current_crops(message: str, intent: str) -> bool:
    text = message.lower()
    return intent == "farm_status" and ("crop" in text or "crops" in text or "what do i have" in text)


def _answer_missing_requested_data(
    message: str,
    plots: List[Dict[str, Any]],
    language: str = "en",
) -> Optional[str]:
    text = message.lower()
    if "ph" not in text:
        return None

    has_ph = any(_dict_get(plot.get("soil_details", {}), "ph") is not None for plot in plots)
    if not has_ph:
        return _fb("no_soil_ph", language)
    return None


def _find_plot_in_message(message: str, plots: List[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    text = message.lower()
    for plot in plots:
        identifiers = [
            plot.get("external_plot_id"),
            plot.get("plot_identifier"),
            str(plot.get("id")) if plot.get("id") is not None else None,
        ]
        if any(
            identifier and re.search(rf"\b{re.escape(str(identifier).lower())}\b", text)
            for identifier in identifiers
        ):
            return plot
    return plots[0] if len(plots) == 1 and ("plot" in text or "field" in text) else None


# ---------------------------------------------------------------------------
# Narrative builders — all accept language=
# ---------------------------------------------------------------------------

def _describe_current_crops(plots: List[Dict[str, Any]], language: str = "en") -> str:
    crop_lines = []
    for plot in plots:
        crop = plot.get("crop_details") or {}
        crop_type = crop.get("type")
        if crop_type:
            plot_id = plot.get("external_plot_id") or plot.get("plot_identifier") or plot.get("id")
            crop_lines.append(_fb("crop_in_plot", language, crop_type=crop_type, plot_id=plot_id))

    if not crop_lines:
        return _fb("no_crop_data", language)

    return _fb("current_crops_prefix", language) + "; ".join(crop_lines) + "."


def _describe_plot(plot: Dict[str, Any], language: str = "en") -> str:
    plot_id = plot.get("external_plot_id") or plot.get("plot_identifier") or plot.get("id")
    crop = plot.get("crop_details") or {}
    soil = plot.get("soil_details") or {}
    computed = plot.get("computed") or {}

    status_str = plot.get("status") or _fb("plot_status_unavailable", language)
    parts = [_fb("plot_header", language, plot_id=plot_id, status=status_str)]

    if crop.get("type"):
        parts.append(_fb("plot_crop", language, crop_type=crop.get("type")))
    else:
        parts.append(_fb("plot_no_crop", language))

    if soil:
        parts.append(_fb("plot_soil", language, soil=soil))
    else:
        parts.append(_fb("plot_no_soil", language))

    growth = computed.get("growth") or {}
    if growth:
        parts.append(_fb("plot_growth", language, growth=growth))

    return " ".join(parts)


def _describe_irrigation(plots: List[Dict[str, Any]], language: str = "en") -> str:
    """
    Answers from the real computed irrigation_schedule (soil moisture + rainfall + growth stage,
    via irrigation_rules.py) rather than reciting the static irrigation-method input field - "what
    if I irrigate now" deserves an actual recommendation, not a recital of which method is used.
    """
    lines = []
    for plot in plots:
        schedule = (plot.get("computed") or {}).get("irrigation_schedule") or {}
        if not schedule:
            continue
        plot_id = plot.get("external_plot_id") or plot.get("plot_identifier") or plot.get("id")
        status = _fb("needs_water" if schedule.get("needsIrrigation") else "adequate_water", language)
        lines.append(_fb(
            "irrigation_recommendation_line", language,
            plot_id=plot_id, status=status,
            urgency=schedule.get("urgency", "low"), reason=schedule.get("reason", ""),
        ))
    if not lines:
        return _fb("no_irrigation_data", language)
    return _fb("irrigation_recommendation_prefix", language) + " ".join(lines)


def _describe_fertilization(plots: List[Dict[str, Any]], language: str = "en") -> str:
    """Same shift as _describe_irrigation - real computed recommendation, not the static
    nitrogen-level input field recited verbatim."""
    lines = []
    for plot in plots:
        schedule = (plot.get("computed") or {}).get("fertilization_schedule") or {}
        if not schedule:
            continue
        plot_id = plot.get("external_plot_id") or plot.get("plot_identifier") or plot.get("id")
        status = _fb("needs_fertilization" if schedule.get("needsFertilization") else "adequate_fertilization", language)
        lines.append(_fb(
            "fertilization_recommendation_line", language,
            plot_id=plot_id, status=status,
            urgency=schedule.get("urgency", "low"), reason=schedule.get("reason", ""),
        ))
    if not lines:
        return _fb("no_fertilization_data", language)
    return _fb("fertilization_recommendation_prefix", language) + " ".join(lines)


def _describe_farm_status(
    farms: List[Dict[str, Any]],
    plots: List[Dict[str, Any]],
    language: str = "en",
) -> str:
    # Named farms only, and only when there are few enough to be a quick mental list —
    # not the internal farm_identifier codes, and not a wall of 19 names nobody asked for.
    farm_names = [farm.get("name") for farm in farms if farm.get("name")]
    farm_names_clause = ""
    if farm_names and len(farm_names) <= 5:
        farm_names_clause = _fb("farm_names_clause", language, farm_names=", ".join(farm_names))

    return _fb(
        "farm_status",
        language,
        farms=len(farms),
        plots=len(plots),
        farm_word="farm" if len(farms) == 1 else "farms",
        plot_word="plot" if len(plots) == 1 else "plots",
        farm_names_clause=farm_names_clause,
    )


def _dict_get(payload: Dict[str, Any], key: str) -> Any:
    for current_key, value in payload.items():
        if str(current_key).lower() == key.lower():
            return value
    return None
