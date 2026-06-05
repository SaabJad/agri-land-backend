from __future__ import annotations

from typing import Any, Dict, Optional

from sqlalchemy.ext.asyncio import AsyncSession

from app.schemas.ai import FarmChatRequest
from app.services.ai_context_service import AIContextError, build_ai_context
from app.services.farm_assistant_service import (
    answer_diagnosis_from_context,
    answer_farm_question,
    answer_general_agriculture_question,
)
from app.services.llm_client import LLMClient


DIAGNOSIS_KEYWORDS = {
    "diagnosis",
    "disease",
    "insect",
    "pest",
    "prediction",
    "treatment",
    "confidence",
    "symptom",
    "تشخيص",
    "مرض",
    "حشرة",
    "آفة",
    "علاج",
    "ثقة",
    "pred",
}

FARM_KEYWORDS = {
    "farm",
    "plot",
    "soil",
    "weather",
    "growth",
    "agronomy",
    "irrigation",
    "crop",
    "planting",
    "humidity",
    "rainfall",
    "temperature",
    "location",
    "field",
    "مزرعة",
    "حقل",
    "قطعة",
    "تربة",
    "طقس",
    "نمو",
    "ري",
    "محصول",
    "زراعة",
    "رطوبة",
    "مطر",
    "حرارة",
}

GENERAL_ADVICE_KEYWORDS = {
    "advice",
    "recommend",
    "tip",
    "general",
    "best practice",
    "نصيحة",
    "توصية",
    "عام",
    "ارشاد",
}


def classify_ai_route(
    message: str,
    context: Dict[str, Any],
    diagnosis_session_id: Optional[int] = None,
) -> str:
    lowered = (message or "").strip().lower()
    available_fields = set(context.get("available_fields", []))
    has_diagnosis_context = bool(diagnosis_session_id or "diagnosis_sessions" in " ".join(available_fields))

    if diagnosis_session_id is not None:
        return "diagnosis"

    if any(keyword in lowered for keyword in DIAGNOSIS_KEYWORDS) and has_diagnosis_context:
        return "diagnosis"

    if any(keyword in lowered for keyword in FARM_KEYWORDS):
        return "farm"

    if any(keyword in lowered for keyword in GENERAL_ADVICE_KEYWORDS):
        return "general"

    if context.get("farms"):
        return "farm"

    return "general"


async def handle_farm_chat_request(
    db: AsyncSession,
    request: FarmChatRequest,
    llm_client: Optional[LLMClient] = None,
) -> Dict[str, Any]:
    context = await build_ai_context(
        db=db,
        user_id=request.user_id,
        farm_id=request.farm_id,
        plot_id=request.plot_id,
        diagnosis_session_id=request.diagnosis_session_id,
    )
    route = classify_ai_route(
        message=request.message,
        context=context,
        diagnosis_session_id=request.diagnosis_session_id,
    )

    if route == "diagnosis":
        reply = await answer_diagnosis_from_context(
            message=request.message,
            context=context,
            language=request.language,
        )
    elif route == "farm":
        reply = await answer_farm_question(
            message=request.message,
            context=context,
            language=request.language,
            llm_client=llm_client,
        )
    else:
        reply = await answer_general_agriculture_question(
            message=request.message,
            context=context,
            language=request.language,
            llm_client=llm_client,
        )

    return {
        "answer": reply.answer,
        "used_context_scope": {
            "user_id": request.user_id,
            "farm_id": context.get("scope", {}).get("farm_id"),
            "plot_id": context.get("scope", {}).get("plot_id"),
            "diagnosis_session_id": context.get("scope", {}).get("diagnosis_session_id"),
            "route": route,
        },
        "missing_fields": reply.missing_fields,
        "sources": reply.sources,
        "available_fields": context.get("available_fields", []),
        "general_advice": reply.general_advice,
        "assistant_mode": reply.assistant_mode,
        "conversation_id": request.conversation_id,
        "metadata": reply.metadata,
    }
