from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path
import sys
from typing import Any, Dict, List, Optional

from app.services.ai_context_service import collect_scalar_sources
from app.services.chatbot_service import (
    build_advisory_payload,
    deserialize_state,
    normalize_language,
)
from app.services.llm_client import LLMClient

_AI_SYSTEM_DIR = Path(__file__).resolve().parents[2] / "ml_models" / "agri_ai_system"
if str(_AI_SYSTEM_DIR) not in sys.path:
    sys.path.insert(0, str(_AI_SYSTEM_DIR))

_AI_SYSTEM_DIR_READY = True
try:
    from core.advisory_engine import answer_followup_question
except Exception:
    _AI_SYSTEM_DIR_READY = False
    answer_followup_question = None

STOP_WORDS = {
    "a",
    "an",
    "the",
    "is",
    "are",
    "of",
    "for",
    "to",
    "my",
    "me",
    "about",
    "what",
    "which",
    "tell",
    "show",
    "give",
    "do",
    "does",
    "have",
    "with",
    "in",
    "on",
    "at",
    "and",
    "or",
    "it",
    "this",
    "that",
    "can",
    "you",
    "من",
    "في",
    "عن",
    "ما",
    "ماذا",
    "هل",
    "على",
    "الى",
    "إلى",
    "عندي",
    "عندك",
    "عني",
}

GENERIC_SCOPE_TOKENS = {"farm", "plot", "field", "user", "مزرعة", "قطعة", "حقل"}

CATEGORY_RULES = {
    "soil": {
        "keywords": ["soil", "torba", "تربة", "ph", "soil ph"],
        "path_hints": ["default_soil", "soil_details"],
    },
    "weather": {
        "keywords": ["weather", "طقس", "ta2es", "humidity", "rainfall", "temperature"],
        "path_hints": ["plot_metadata.ai.weather"],
    },
    "growth": {
        "keywords": ["growth", "stage", "gdd", "planting", "نمو", "مرحلة", "زراعة"],
        "path_hints": ["plot_metadata.ai.growth", "plot_metadata.ai.agronomy", "crop_details.plantingDate"],
    },
    "crop": {
        "keywords": ["crop", "variety", "محصول", "نوع", "planting"],
        "path_hints": ["crop_details"],
    },
    "irrigation": {
        "keywords": ["irrigation", "water", "ري", "سقاية"],
        "path_hints": ["crop_details.irrigation"],
    },
    "diagnosis": {
        "keywords": ["diagnosis", "treatment", "disease", "pest", "تشخيص", "علاج", "مرض", "آفة"],
        "path_hints": ["diagnosis_sessions"],
    },
}


@dataclass
class AssistantReply:
    answer: str
    sources: List[str] = field(default_factory=list)
    missing_fields: List[str] = field(default_factory=list)
    general_advice: bool = False
    assistant_mode: str = "farm"
    metadata: Dict[str, Any] = field(default_factory=dict)


def _prefers_arabic(language: Optional[str], message: str) -> bool:
    normalized = (language or "").strip().lower()
    if normalized in {"ar", "arabic", "arabizi"}:
        return True
    return any("\u0600" <= character <= "\u06FF" for character in message)


def _tokenize(text: str) -> List[str]:
    raw_tokens = re.findall(r"[\w\u0600-\u06FF]+", (text or "").lower())
    return [token for token in raw_tokens if token not in STOP_WORDS]


def _format_scope_label(context: Dict[str, Any], prefer_arabic: bool) -> str:
    farms = context.get("farms", [])
    if not farms:
        return "النطاق المحدد" if prefer_arabic else "the selected scope"

    farm = farms[0]
    plots = farm.get("plots", [])
    if len(plots) == 1:
        plot = plots[0]
        identifier = plot.get("plot_identifier") or plot.get("external_plot_id") or plot.get("id")
        return f"القطعة {identifier}" if prefer_arabic else f"plot {identifier}"

    if len(farms) == 1:
        name = farm.get("name") or farm.get("farm_identifier") or farm.get("id")
        return f"المزرعة {name}" if prefer_arabic else f"farm {name}"

    return "النطاق المحدد" if prefer_arabic else "the selected scope"


def _humanize_source(path: str) -> str:
    cleaned = re.sub(r"\[\d+\]", "", path)
    cleaned = cleaned.replace("plot_metadata.ai.", "").replace("crop_details.", "").replace("soil_details.", "soil.")
    cleaned = cleaned.replace("default_soil.", "farm soil.")
    return cleaned


def _detect_category(message: str) -> Optional[str]:
    lowered = (message or "").lower()
    for category, rule in CATEGORY_RULES.items():
        if any(keyword in lowered for keyword in rule["keywords"]):
            return category
    return None


def _matching_entries_for_category(context: Dict[str, Any], category: str) -> List[Dict[str, Any]]:
    rule = CATEGORY_RULES.get(category)
    if not rule:
        return []

    entries = collect_scalar_sources(context)
    return [
        entry
        for entry in entries
        if any(hint in entry["path"] for hint in rule["path_hints"])
    ]


def _score_entries(message: str, context: Dict[str, Any]) -> List[Dict[str, Any]]:
    query_tokens = set(_tokenize(message))
    scored: List[Dict[str, Any]] = []

    for entry in collect_scalar_sources(context):
        overlap = len(query_tokens & entry["tokens"])
        coverage = overlap / len(query_tokens) if query_tokens else 0.0
        specificity = overlap / len(entry["tokens"]) if entry["tokens"] else 0.0
        if overlap:
            scored.append(
                {
                    **entry,
                    "overlap": overlap,
                    "coverage": coverage,
                    "specificity": specificity,
                }
            )

    scored.sort(
        key=lambda item: (item["coverage"], item["overlap"], item["specificity"], len(item["path"])),
        reverse=True,
    )
    return scored


def _render_specific_value(
    context: Dict[str, Any],
    entry: Dict[str, Any],
    prefer_arabic: bool,
) -> AssistantReply:
    scope_label = _format_scope_label(context, prefer_arabic)
    field_label = _humanize_source(entry["path"])
    value = entry["value"]

    if prefer_arabic:
        answer = f"بالنسبة إلى {scope_label}، القيمة المتوفرة للحقل `{field_label}` هي: {value}."
    else:
        answer = f"For {scope_label}, the available value for `{field_label}` is: {value}."

    return AssistantReply(answer=answer, sources=[entry["path"]])


def _render_category_summary(
    context: Dict[str, Any],
    category: str,
    entries: List[Dict[str, Any]],
    prefer_arabic: bool,
) -> AssistantReply:
    scope_label = _format_scope_label(context, prefer_arabic)
    unique_entries: List[Dict[str, Any]] = []
    seen_paths = set()
    for entry in entries:
        if entry["path"] in seen_paths:
            continue
        seen_paths.add(entry["path"])
        unique_entries.append(entry)
        if len(unique_entries) >= 4:
            break

    if not unique_entries:
        missing = category
        if prefer_arabic:
            answer = f"لا أملك بيانات {missing} لهذا النطاق بعد."
        else:
            answer = f"I don't have {missing} data for this scope yet."
        return AssistantReply(answer=answer, missing_fields=[category])

    fragments = [f"{_humanize_source(entry['path'])}: {entry['value']}" for entry in unique_entries]
    if prefer_arabic:
        answer = f"اعتمادًا على بيانات {scope_label} المتوفرة، {category}: " + "، ".join(fragments) + "."
    else:
        answer = f"Based on the available data for {scope_label}, {category} details are: " + ", ".join(fragments) + "."

    return AssistantReply(
        answer=answer,
        sources=[entry["path"] for entry in unique_entries],
    )


def _render_missing_field(
    context: Dict[str, Any],
    missing_field: str,
    prefer_arabic: bool,
) -> AssistantReply:
    scope_label = _format_scope_label(context, prefer_arabic)
    if prefer_arabic:
        answer = f"لا أملك بيانات `{missing_field}` لـ {scope_label} حتى الآن."
    else:
        answer = f"I don't have `{missing_field}` data for {scope_label} yet."
    return AssistantReply(answer=answer, missing_fields=[missing_field])


def _infer_missing_fragment(message: str, entries: List[Dict[str, Any]]) -> Optional[str]:
    query_tokens = [token for token in _tokenize(message) if not token.isdigit()]
    if not query_tokens:
        return None

    covered_tokens = set()
    for entry in entries:
        covered_tokens.update(entry["tokens"])

    missing_tokens = [
        token
        for token in query_tokens
        if token not in covered_tokens and token not in GENERIC_SCOPE_TOKENS
    ]
    if not missing_tokens:
        return None

    return " ".join(missing_tokens[:2])


def _build_farm_prompt(language: Optional[str]) -> str:
    return (
        "You are the Agri-Land farm assistant.\n"
        "Use only the provided farm_context for farm-specific answers.\n"
        "Never invent missing farm metadata.\n"
        "If a field is missing, explicitly say it is not available.\n"
        "Any general agronomy guidance must be clearly labeled as general advice.\n"
        "Support English, Arabic, Arabizi, and mixed language.\n"
        "Keep answers concise, practical, and mention the farm or plot used when relevant.\n"
        f"Preferred language hint: {language or 'en'}."
    )


async def _render_open_ended_summary(
    message: str,
    context: Dict[str, Any],
    language: Optional[str],
    llm_client: LLMClient,
    general_advice: bool = False,
) -> AssistantReply:
    prompt = _build_farm_prompt(language)
    context_preview = json.dumps(
        {
            "scope": context.get("scope", {}),
            "farms": context.get("farms", []),
            "available_fields": context.get("available_fields", [])[:60],
        },
        ensure_ascii=False,
    )
    user_prompt = (
        f"farm_context={context_preview}\n"
        f"user_message={message}\n"
        f"general_advice={general_advice}"
    )

    llm_response = await llm_client.generate_response(
        messages=[
            {"role": "system", "content": prompt},
            {"role": "user", "content": user_prompt},
        ],
        context=context,
    )

    answer = llm_response["text"]
    if general_advice and not answer.lower().startswith("general advice"):
        answer = f"General advice: {answer}"

    return AssistantReply(
        answer=answer,
        general_advice=general_advice,
        assistant_mode="general" if general_advice else "farm",
        metadata={
            "llm_provider": llm_response.get("provider"),
            "llm_model": llm_response.get("model"),
            "mocked": llm_response.get("mocked", False),
        },
    )


async def answer_diagnosis_from_context(
    message: str,
    context: Dict[str, Any],
    language: Optional[str],
) -> AssistantReply:
    farms = context.get("farms", [])
    diagnosis_session = None
    diagnosis_path = None

    for farm_index, farm in enumerate(farms):
        for plot_index, plot in enumerate(farm.get("plots", [])):
            for session_index, session in enumerate(plot.get("diagnosis_sessions", [])):
                diagnosis_session = session
                diagnosis_path = (
                    f"farms[{farm_index}].plots[{plot_index}].diagnosis_sessions[{session_index}]"
                )
                break
            if diagnosis_session:
                break
        if diagnosis_session:
            break

    prefer_arabic = _prefers_arabic(language, message)
    if diagnosis_session is None:
        return _render_missing_field(context, "diagnosis session", prefer_arabic)

    chatbot_state = (diagnosis_session.get("metadata_json") or {}).get("chatbot_state") or {}
    if not chatbot_state:
        return _render_missing_field(context, "diagnosis chatbot state", prefer_arabic)

    phase = chatbot_state.get("phase")
    if phase != "advisory":
        if prefer_arabic:
            answer = (
                "جلسة التشخيص ما زالت في وضع الأسئلة الموجّهة. "
                "أكمل الإجابة على السؤال الحالي عبر مسار التشخيص أولًا."
            )
        else:
            answer = (
                "This diagnosis session is still in the guided question flow. "
                "Please continue the diagnosis session first before asking open follow-up questions."
            )
        return AssistantReply(
            answer=answer,
            sources=[f"{diagnosis_path}.metadata_json.chatbot_state.phase"],
            assistant_mode="diagnosis",
        )

    if not _AI_SYSTEM_DIR_READY or answer_followup_question is None:
        if prefer_arabic:
            answer = "خدمة أسئلة التشخيص المتقدمة غير متاحة حاليًا في هذا البيئة."
        else:
            answer = "The diagnosis follow-up engine is not available in this environment right now."
        return AssistantReply(answer=answer, assistant_mode="diagnosis")

    state = deserialize_state(
        chatbot_state,
        (diagnosis_session.get("metadata_json") or {}).get("chat_context") or {},
    )
    response = answer_followup_question(
        user_question=message,
        advisory_context=build_advisory_payload(state),
        response_language=normalize_language(language),
    )
    return AssistantReply(
        answer=response["answer"],
        sources=[
            f"{diagnosis_path}.metadata_json.chatbot_state.summary",
            f"{diagnosis_path}.metadata_json.chat_context",
        ],
        assistant_mode="diagnosis",
        metadata={
            "recognized_intent": response.get("recognized_intent"),
            "used_context_keys": response.get("used_context_keys", []),
        },
    )


async def answer_farm_question(
    message: str,
    context: Dict[str, Any],
    language: Optional[str],
    llm_client: Optional[LLMClient] = None,
) -> AssistantReply:
    llm_client = llm_client or LLMClient()
    prefer_arabic = _prefers_arabic(language, message)
    category = _detect_category(message)
    entries = collect_scalar_sources(context)

    if not context.get("farms"):
        if prefer_arabic:
            return AssistantReply(answer="لا توجد بيانات مزرعة متاحة لهذا المستخدم بعد.")
        return AssistantReply(answer="No farm data is available for this user yet.")

    lowered = (message or "").lower()
    if any(phrase in lowered for phrase in ["what do you know", "summary", "summarize", "ملخص", "شو عندك", "what data"]):
        return await _render_open_ended_summary(message, context, language, llm_client)

    if category:
        category_entries = _matching_entries_for_category(context, category)
        if category_entries and any(word in lowered for word in ["all", "summary", "details", "ملخص", "تفاصيل", "شو"]):
            return _render_category_summary(context, category, category_entries, prefer_arabic)

    scored = _score_entries(message, context)
    if scored:
        best = scored[0]
        if best["coverage"] >= 0.75 or best["overlap"] >= 2 or len(_tokenize(message)) == 1:
            return _render_specific_value(context, best, prefer_arabic)

    if category:
        category_entries = _matching_entries_for_category(context, category)
        inferred_missing = _infer_missing_fragment(message, category_entries)
        if inferred_missing:
            return _render_missing_field(context, inferred_missing, prefer_arabic)
        if category_entries:
            return _render_category_summary(context, category, category_entries, prefer_arabic)
        return _render_missing_field(context, category, prefer_arabic)

    meaningful_tokens = _tokenize(message)
    if meaningful_tokens:
        missing_field = " ".join(meaningful_tokens[:3])
        return _render_missing_field(context, missing_field, prefer_arabic)

    return await _render_open_ended_summary(message, context, language, llm_client)


async def answer_general_agriculture_question(
    message: str,
    context: Dict[str, Any],
    language: Optional[str],
    llm_client: Optional[LLMClient] = None,
) -> AssistantReply:
    llm_client = llm_client or LLMClient()
    reply = await _render_open_ended_summary(
        message=message,
        context=context,
        language=language,
        llm_client=llm_client,
        general_advice=True,
    )

    prefer_arabic = _prefers_arabic(language, message)
    if llm_client.provider == "mock":
        if prefer_arabic:
            reply.answer = (
                "نصيحة عامة: هذا رد عام غير مبني على قياس جديد من الحقل. "
                "استخدمه كإرشاد أولي فقط وراجِع بيانات المزرعة المتوفرة قبل اتخاذ قرار."
            )
        else:
            reply.answer = (
                "General advice: this is a general agronomy response, not a direct measurement from your farm data. "
                "Use it as guidance and verify it against the available farm context before acting."
            )
    return reply
