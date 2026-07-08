"""
Backend-friendly wrapper around the agri_ai_system chatbot flow.

This module keeps the existing diagnosis session API stateful without relying
on terminal input(). It reuses the question graph, confidence logic, treatment
engine, and advisory layer from ml_models/agri_ai_system, while persisting the
conversation state inside DiagnosisSession.metadata_json and durable plot memory
inside Plot.plot_metadata.
"""

from __future__ import annotations

import logging
import re
import sys
from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

_chatbot_log = logging.getLogger(__name__)

from sqlalchemy.orm.attributes import flag_modified

from app.models.diagnosis import DiagnosisSession
from app.models.plot import Plot

_AI_SYSTEM_DIR = Path(__file__).resolve().parents[2] / "ml_models" / "agri_ai_system"

if str(_AI_SYSTEM_DIR) not in sys.path:
    sys.path.insert(0, str(_AI_SYSTEM_DIR))

from core.advisory_engine import answer_followup_question, build_advisory_context
from core.chat_language import localize_question
from core.chat_state import ChatState
from core.confidence_engine import estimate_severity, final_assessment_label, refine_confidence
from core.differential_engine import (
    apply_top2_effects,
    get_top2_classes,
    get_top2_differential_questions,
    get_top2_final_confidence,
    get_top2_winner,
    initialize_top2_scores,
    rank_top2,
    should_use_top2_differential,
)
from core.label_language import localize_label
from core.question_engine import (
    UNKNOWN_WORDS,
    extract_number,
    get_next_askable_node,
    get_next_node_id,
    get_start_node,
    normalize_answer,
)
from core.treatment_engine import generate_treatment_plan


# ---------------------------------------------------------------------------
# Label humanisation
# Explicit English-friendly names for known raw ML classifier labels.
# Falls back to replacing underscores with spaces for any unlisted label.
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
    """Return a farmer-friendly plain-text version of a raw ML classifier label.

    Uses the explicit map first (e.g. 'grasshoper' → 'Grasshopper' to fix
    known typos), then falls back to replacing underscores with spaces.
    """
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
            _chatbot_log.warning(
                "[jargon_check] Response may contain %s (%s). Snippet: %.100s",
                label,
                source or "chatbot_service",
                text[:100],
            )


def _looks_like_digression(user_message: str, answer_type: str, options: List[str]) -> bool:
    """True when the farmer's message looks like a new question or aside rather than an attempt
    to answer the pending diagnosis question. Without this check, free text that doesn't match
    any known keyword silently falls through `normalize_answer` and gets stored as a junk answer
    while the question flow advances anyway - the farmer's actual question never gets addressed
    and the diagnosis state quietly degrades."""
    text = user_message.strip()
    if not text:
        return False

    lowered = text.lower()

    if answer_type == "choice" and options:
        valid = {str(opt).strip().lower() for opt in options}
        if lowered in valid:
            return False
    elif answer_type == "number_or_unknown":
        if extract_number(lowered) is not None or lowered in UNKNOWN_WORDS:
            return False

    if "?" in text or "؟" in text:
        return True

    digression_starters = (
        "what", "why", "how", "when", "where", "who", "can you", "could you",
        "do you know", "is it true", "what if", "should i", "tell me",
        "ماذا", "لماذا", "كيف", "متى", "أين", "من", "هل", "ممكن", "بتعرف",
    )
    return any(lowered.startswith(w) for w in digression_starters)


def _build_digression_reply(pending_question: Dict[str, Any], language: str) -> str:
    question_text = pending_question.get("text", "")
    if language == "arabic":
        return (
            "يبدو أن هذا سؤال جديد بدل إجابة على السؤال الحالي. "
            "لنُكمل التشخيص أولًا، ثم أرحب بسؤالك بعد ذلك.\n\n" + question_text
        )
    return (
        "That looks like a question rather than an answer to the one below — let's finish this "
        "diagnosis step first, then I'm happy to help with that.\n\n" + question_text
    )


def build_plot_context(plot: Plot) -> Dict[str, Any]:
    crop = plot.crop_details or {}
    plot_metadata = plot.plot_metadata or {}
    ai_data = plot_metadata.get("ai", {})
    growth = ai_data.get("growth", {})
    weather = ai_data.get("weather", {})
    agronomy = ai_data.get("agronomy", {})
    memory = plot_metadata.get("chatbot_memory", {})

    history = deepcopy(memory.get("history", {}))
    if not isinstance(history, dict):
        history = {}

    return {
        "plotId": str(plot.id),
        "plotIdentifier": plot.plot_identifier,
        "externalPlotId": plot.external_plot_id,
        "cropType": crop.get("type", "unknown"),
        "variety": crop.get("variety", "unknown"),
        "plantingDate": crop.get("plantingDate"),
        "growthStage": growth.get("stage", "unknown"),
        "daysSincePlanting": growth.get("daysSincePlanting", 0),
        "weather": weather if isinstance(weather, dict) else {},
        "agronomy": agronomy if isinstance(agronomy, dict) else {},
        "irrigation": crop.get("irrigation", {}) if isinstance(crop, dict) else {},
        "soil": plot.soil_details or {},
        "history": history,
        "farm": {
            "name": getattr(plot.farm, "name", None),
            "country": getattr(plot.farm, "country", None),
            "region": getattr(plot.farm, "region", None),
            "district": getattr(plot.farm, "district", None),
        },
    }


def initialize_chat_session(
    session: DiagnosisSession,
    plot: Plot,
    diagnosis_type: str,
    language: str,
    ml_result: Dict[str, Any],
) -> Tuple[DiagnosisSession, List[str]]:
    language = normalize_language(language)
    plot_context = build_plot_context(plot)
    top3 = ml_result.get("top3", [])
    prediction = ml_result.get("label", "unknown")
    initial_confidence = float(ml_result.get("confidence", 0.0) or 0.0)
    detection_confidence = float(
        (ml_result.get("detection") or {}).get("confidence", 0.0) or 0.0
    )

    state = ChatState(
        plot_id=plot_context["plotId"],
        context=plot_context,
        diagnosis_type=diagnosis_type,
        prediction=prediction,
        initial_confidence=initial_confidence,
        detection_confidence=detection_confidence,
        top3=top3 if isinstance(top3, list) else [],
        source=ml_result.get("source", ""),
        note=ml_result.get("note", ""),
        final_prediction=prediction,
    )

    messages = [build_intro_message(state, language)]
    pending_question: Optional[Dict[str, Any]] = None
    phase = "questionnaire"
    differential_questions: List[Dict[str, Any]] = []
    differential_index = 0

    if should_use_top2_differential(state.top3):
        top2 = get_top2_classes(state.top3)
        if top2 is not None:
            class_a, class_b = top2
            differential_questions = get_top2_differential_questions(
                diagnosis_type=diagnosis_type,
                class_a=class_a,
                class_b=class_b,
            )
            if differential_questions:
                phase = "differential"
                state.candidate_scores = initialize_top2_scores(state.top3)
                messages.append(build_top2_intro(class_a, class_b, language))
                pending_question = question_to_payload(differential_questions[0], language)

    if pending_question is None:
        next_node = get_next_askable_node(
            state,
            get_start_node(diagnosis_type, state.final_prediction),
        )
        if next_node is not None:
            state.current_node_id = next_node["id"]
            pending_question = question_to_payload(next_node, language)
        else:
            phase = "advisory"
            finalize_session_state(state, language)

    if pending_question is not None:
        messages.append(pending_question["text"])

    ensure_metadata(session)
    session.metadata_json["chat_context"] = plot_context
    session.metadata_json["chatbot_state"] = serialize_state(
        state=state,
        phase=phase,
        language=language,
        pending_question=pending_question,
        differential_questions=differential_questions,
        differential_index=differential_index,
    )
    flag_modified(session, "metadata_json")

    if phase == "advisory":
        persist_plot_memory(plot, session, state)

    return session, messages


def advance_chat_session(
    session: DiagnosisSession,
    plot: Plot,
    user_message: str,
) -> Tuple[DiagnosisSession, Plot, str, Optional[Dict[str, Any]], bool]:
    ensure_metadata(session)
    stored = session.metadata_json.get("chatbot_state") or {}
    if not stored:
        raise ValueError("Chatbot session state is missing.")

    state = deserialize_state(stored, session.metadata_json.get("chat_context") or {})
    phase = stored.get("phase", "questionnaire")
    language = normalize_language(stored.get("language", "english"))
    pending_question = stored.get("pending_question")
    plot_memory_updated = False

    if phase == "advisory":
        response = answer_followup_question(
            user_question=user_message,
            advisory_context=build_advisory_payload(state),
            response_language=language,
        )
        append_advisory_memory(plot, session, response)
        session.metadata_json["chatbot_state"]["last_advisory_response"] = response
        flag_modified(session, "metadata_json")
        _check_jargon(response["answer"], "advisory_response")
        return session, plot, response["answer"], None, True

    if not pending_question:
        raise ValueError("No pending chatbot question is available for this session.")

    pending_options = pending_question.get("options") or []
    if _looks_like_digression(user_message, pending_question["answer_type"], pending_options):
        # Re-ask the same pending_question (state untouched) instead of recording the digression
        # as a junk answer and silently advancing the flow.
        return session, plot, _build_digression_reply(pending_question, language), pending_question, False

    normalized = normalize_answer(user_message, pending_question["answer_type"], pending_options)

    if phase == "differential":
        differential_questions = stored.get("differential_questions") or []
        differential_index = int(stored.get("differential_index", 0))
        current_question = differential_questions[differential_index]
        state.remember_answer(current_question["store_as"], normalized)
        state.candidate_scores = apply_top2_effects(
            candidate_scores=state.candidate_scores,
            question=current_question,
            normalized_answer=str(normalized),
        )

        differential_index += 1
        if differential_index < len(differential_questions):
            next_question = question_to_payload(differential_questions[differential_index], language)
            session.metadata_json["chatbot_state"] = serialize_state(
                state=state,
                phase="differential",
                language=language,
                pending_question=next_question,
                differential_questions=differential_questions,
                differential_index=differential_index,
            )
            flag_modified(session, "metadata_json")
            return session, plot, next_question["text"], next_question, False

        state.candidate_ranked = rank_top2(state.candidate_scores)
        state.final_prediction = get_top2_winner(
            candidate_scores=state.candidate_scores,
            fallback_prediction=state.prediction,
        )
        start_node = get_start_node(state.diagnosis_type, state.final_prediction)
        next_node = get_next_askable_node(state, start_node)

        if next_node is None:
            finalize_session_state(state, language)
            persist_plot_memory(plot, session, state)
            plot_memory_updated = True
            ai_text = build_final_message(state, language)
            session.metadata_json["chatbot_state"] = serialize_state(
                state=state,
                phase="advisory",
                language=language,
                pending_question=None,
                differential_questions=differential_questions,
                differential_index=differential_index,
            )
            flag_modified(session, "metadata_json")
            _check_jargon(ai_text, "differential_final_message")
            return session, plot, ai_text, None, plot_memory_updated

        state.current_node_id = next_node["id"]
        next_question = question_to_payload(next_node, language)
        ai_text = (
            build_top2_result_message(state.final_prediction, language)
            + "\n\n"
            + next_question["text"]
        )
        session.metadata_json["chatbot_state"] = serialize_state(
            state=state,
            phase="questionnaire",
            language=language,
            pending_question=next_question,
            differential_questions=differential_questions,
            differential_index=differential_index,
        )
        flag_modified(session, "metadata_json")
        _check_jargon(ai_text, "top2_result_message")
        return session, plot, ai_text, next_question, False

    current_node = normalize_question_payload(pending_question)
    state.mark_node_asked(current_node["id"])
    state.current_node_id = current_node["id"]
    state.remember_answer(current_node["store_as"], normalized)

    next_node_id = get_next_node_id(state, current_node, normalized)
    next_node = get_next_askable_node(state, next_node_id)

    if next_node is not None:
        state.current_node_id = next_node["id"]
        next_question = question_to_payload(next_node, language)
        session.metadata_json["chatbot_state"] = serialize_state(
            state=state,
            phase="questionnaire",
            language=language,
            pending_question=next_question,
            differential_questions=stored.get("differential_questions") or [],
            differential_index=int(stored.get("differential_index", 0)),
        )
        flag_modified(session, "metadata_json")
        return session, plot, next_question["text"], next_question, False

    finalize_session_state(state, language)
    persist_plot_memory(plot, session, state)
    plot_memory_updated = True
    ai_text = build_final_message(state, language)

    session.metadata_json["chatbot_state"] = serialize_state(
        state=state,
        phase="advisory",
        language=language,
        pending_question=None,
        differential_questions=stored.get("differential_questions") or [],
        differential_index=int(stored.get("differential_index", 0)),
    )
    flag_modified(session, "metadata_json")
    _check_jargon(ai_text, "questionnaire_final_message")
    return session, plot, ai_text, None, plot_memory_updated


def finalize_session_state(state: ChatState, language: str) -> None:
    base_refined = refine_confidence(
        prediction=state.final_prediction,
        diagnosis_type=state.diagnosis_type,
        initial_confidence=state.initial_confidence,
        answers=state.answers,
    )

    if state.candidate_scores:
        diff_refined = get_top2_final_confidence(
            candidate_scores=state.candidate_scores,
            fallback_confidence=base_refined,
        )
        state.updated_confidence = max(base_refined, diff_refined)
    else:
        state.updated_confidence = base_refined

    state.severity = estimate_severity(state.answers)
    state.final_assessment = final_assessment_label(state.updated_confidence)
    state.treatment_plan = generate_treatment_plan(
        prediction=state.final_prediction,
        diagnosis_type=state.diagnosis_type,
        context=state.context,
        answers=state.answers,
        confidence=state.updated_confidence,
        severity=state.severity,
        response_language=language,
    )


def persist_plot_memory(plot: Plot, session: DiagnosisSession, state: ChatState) -> None:
    if not isinstance(plot.plot_metadata, dict):
        plot.plot_metadata = {}

    chatbot_memory = deepcopy(plot.plot_metadata.get("chatbot_memory", {}))
    history = deepcopy(chatbot_memory.get("history", {}))
    if not isinstance(history, dict):
        history = {}

    if state.answers.get("previous_treatment") == "yes":
        history["lastTreatment"] = {
            "type": state.answers.get("treatment_type"),
            "name": state.answers.get("treatment_name"),
            "method": state.answers.get("treatment_method"),
            "effect": state.answers.get("treatment_effect"),
        }

    diagnosis_summary = build_diagnosis_summary(state)
    diagnosis_summary["sessionId"] = session.id
    diagnosis_summary["updatedAt"] = utc_now_iso()

    chatbot_memory["history"] = history
    chatbot_memory["lastDiagnosis"] = diagnosis_summary
    chatbot_memory["lastRecommendation"] = state.treatment_plan

    plot.plot_metadata["chatbot_memory"] = chatbot_memory
    plot.plot_metadata.setdefault("ai", {})
    plot.plot_metadata["ai"]["latestDiagnosis"] = {
        "sessionId": session.id,
        "diagnosisType": state.diagnosis_type,
        "finalPrediction": state.final_prediction,
        "finalConfidence": round(state.updated_confidence, 4),
        "severity": state.severity,
        "assessmentLevel": state.final_assessment,
    }

    task_title = (
        (state.treatment_plan.get("title") if state.treatment_plan else None)
        or f"Treat: {state.final_prediction}"
    )
    task_desc = ""
    if state.treatment_plan and isinstance(state.treatment_plan.get("actions"), list) and state.treatment_plan["actions"]:
        task_desc = state.treatment_plan["actions"][0]
    plot.plot_metadata["ai"]["activeTreatmentTask"] = {
        "title": task_title,
        "description": task_desc,
        "dueDate": datetime.now(timezone.utc).date().isoformat(),
        "sessionId": session.id,
        "prediction": state.final_prediction,
        "severity": state.severity,
        "plotDbId": plot.id,
        "createdAt": utc_now_iso(),
    }

    flag_modified(plot, "plot_metadata")

    session.final_prediction = f"{state.diagnosis_type}:{state.final_prediction}"
    session.final_confidence = state.updated_confidence


def append_advisory_memory(plot: Plot, session: DiagnosisSession, advisory_response: Dict[str, Any]) -> None:
    if not isinstance(plot.plot_metadata, dict):
        plot.plot_metadata = {}

    chatbot_memory = deepcopy(plot.plot_metadata.get("chatbot_memory", {}))
    turns = chatbot_memory.get("advisoryHistory", [])
    if not isinstance(turns, list):
        turns = []

    turns.append(
        {
            "sessionId": session.id,
            "intent": advisory_response.get("intent"),
            "question": advisory_response.get("user_question"),
            "normalizedQuestion": advisory_response.get("normalized_question"),
            "usedContextKeys": advisory_response.get("used_context_keys", []),
            "timestamp": utc_now_iso(),
        }
    )
    chatbot_memory["advisoryHistory"] = turns[-10:]
    chatbot_memory["lastAdvisoryIntent"] = advisory_response.get("intent")
    plot.plot_metadata["chatbot_memory"] = chatbot_memory
    flag_modified(plot, "plot_metadata")


def ensure_metadata(session: DiagnosisSession) -> None:
    if not isinstance(session.metadata_json, dict):
        session.metadata_json = {}


def question_to_payload(question: Dict[str, Any], language: str) -> Dict[str, Any]:
    language = normalize_language(language)  # guarantee normalized before any lookup
    if "question" in question:
        text = localize_node_question(question, language)
    else:
        text = localize_question(question.get("question", ""), language)

    return {
        "id": question["id"],
        "text": text,
        "answer_type": question.get("answer_type", "text"),
        "store_as": question.get("store_as"),
        "options": question.get("options", []),
        "follow_up_map": question.get("follow_up_map", {}),
        "next": question.get("next"),
        "question": question.get("question", ""),
        "question_ar": question.get("question_ar"),
    }


def normalize_question_payload(question: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "id": question["id"],
        "question": question.get("question", ""),
        "question_ar": question.get("question_ar"),
        "answer_type": question.get("answer_type", "text"),
        "store_as": question.get("store_as"),
        "options": question.get("options", []),
        "follow_up_map": question.get("follow_up_map", {}),
        "next": question.get("next"),
    }


def serialize_state(
    state: ChatState,
    phase: str,
    language: str,
    pending_question: Optional[Dict[str, Any]],
    differential_questions: List[Dict[str, Any]],
    differential_index: int,
) -> Dict[str, Any]:
    summary = None
    if phase == "advisory":
        summary = build_diagnosis_summary(state)

    return {
        "phase": phase,
        "language": language,
        "plot_id": state.plot_id,
        "diagnosis_type": state.diagnosis_type,
        "prediction": state.prediction,
        "initial_confidence": state.initial_confidence,
        "detection_confidence": state.detection_confidence,
        "top3": state.top3,
        "source": state.source,
        "note": state.note,
        "answers": state.answers,
        "asked_nodes": state.asked_nodes,
        "current_node_id": state.current_node_id,
        "candidate_scores": state.candidate_scores,
        "candidate_ranked": state.candidate_ranked,
        "updated_confidence": state.updated_confidence,
        "severity": state.severity,
        "final_assessment": state.final_assessment,
        "final_prediction": state.final_prediction,
        "treatment_plan": state.treatment_plan,
        "pending_question": pending_question,
        "differential_questions": differential_questions,
        "differential_index": differential_index,
        "summary": summary,
    }


def deserialize_state(stored: Dict[str, Any], context: Dict[str, Any]) -> ChatState:
    return ChatState(
        plot_id=stored.get("plot_id", context.get("plotId", "")),
        context=context,
        diagnosis_type=stored.get("diagnosis_type", "symptom"),
        prediction=stored.get("prediction", "unknown"),
        initial_confidence=float(stored.get("initial_confidence", 0.0) or 0.0),
        detection_confidence=float(stored.get("detection_confidence", 0.0) or 0.0),
        top3=stored.get("top3", []),
        source=stored.get("source", ""),
        note=stored.get("note", ""),
        answers=stored.get("answers", {}),
        asked_nodes=stored.get("asked_nodes", []),
        current_node_id=stored.get("current_node_id"),
        candidate_scores=stored.get("candidate_scores", {}),
        candidate_ranked=stored.get("candidate_ranked", []),
        updated_confidence=float(stored.get("updated_confidence", 0.0) or 0.0),
        severity=stored.get("severity", "unknown"),
        final_assessment=stored.get("final_assessment", ""),
        final_prediction=stored.get("final_prediction", stored.get("prediction", "unknown")),
        treatment_plan=stored.get("treatment_plan", {}),
    )


def build_diagnosis_summary(state: ChatState) -> Dict[str, Any]:
    return {
        "diagnosisType": state.diagnosis_type,
        "initialPrediction": state.prediction,
        "initialConfidence": round(state.initial_confidence, 4),
        "finalPrediction": state.final_prediction,
        "finalConfidence": round(state.updated_confidence, 4),
        "assessmentLevel": state.final_assessment,
        "severity": state.severity,
        "top3": state.top3,
        "answers": {
            key: value
            for key, value in state.answers.items()
            if not str(key).startswith("_")
        },
        "recommendation": state.treatment_plan,
    }


def build_advisory_payload(state: ChatState) -> Dict[str, Any]:
    return build_advisory_context(
        plot_context=state.context,
        diagnosis_result=build_diagnosis_summary(state),
        farmer_answers=state.answers,
        recommendation=state.treatment_plan,
    )


def build_intro_message(state: ChatState, language: str) -> str:
    en_label = _humanize_label(state.prediction)
    ar_label = localize_label(state.prediction, "arabic")
    detection_pct = f"{state.detection_confidence:.0%}"
    english = (
        f"I detected a corn plant in the photo with {detection_pct} confidence. "
        f"The image suggests possible {en_label} "
        f"with initial confidence {state.initial_confidence:.4f}. "
        "I need a few follow-up details before suggesting the best action."
    )
    arabic = (
        f"تم اكتشاف نبات ذرة في الصورة بثقة {detection_pct}. "
        f"تشير الصورة إلى احتمال أن تكون المشكلة هي {ar_label} "
        f"بثقة أولية {state.initial_confidence:.4f}. "
        "أحتاج إلى بعض التفاصيل الإضافية قبل أن أقترح أفضل إجراء."
    )

    if language == "arabic":
        return arabic
    if language == "both":
        return f"{english}\n\n{arabic}"
    return english


def build_top2_intro(class_a: str, class_b: str, language: str) -> str:
    en_a = _humanize_label(class_a)
    en_b = _humanize_label(class_b)
    english = (
        f"The top two possible issues are {en_a} and {en_b}. "
        "I will ask a few short questions to distinguish between them."
    )
    arabic = (
        f"أقرب احتمالين هما {localize_label(class_a, 'arabic')} و {localize_label(class_b, 'arabic')}. "
        "سأطرح بعض الأسئلة القصيرة للتمييز بينهما."
    )
    if language == "arabic":
        return arabic
    if language == "both":
        return f"{english}\n\n{arabic}"
    return english


def build_top2_result_message(final_prediction: str, language: str) -> str:
    en_label = _humanize_label(final_prediction)
    english = f"Based on your answers, the more likely issue is {en_label}."
    arabic = f"بناءً على إجاباتك، فالاحتمال الأقرب هو {localize_label(final_prediction, 'arabic')}."
    if language == "arabic":
        return arabic
    if language == "both":
        return f"{english}\n\n{arabic}"
    return english


def build_final_message(state: ChatState, language: str) -> str:
    summary = build_diagnosis_summary(state)
    actions = state.treatment_plan.get("actions", [])[:3]

    en_prediction = _humanize_label(summary['finalPrediction'])
    ar_prediction = localize_label(summary['finalPrediction'], 'arabic')

    english_lines = [
        "Diagnosis summary ready.",
        f"Final prediction: {en_prediction}",
        f"Confidence: {summary['finalConfidence']:.4f}",
        f"Severity: {summary['severity']}",
        f"Assessment: {summary['assessmentLevel']}",
    ]

    if actions:
        english_lines.append("Recommended next actions:")
        english_lines.extend(f"- {action}" for action in actions)

    english_lines.append(
        "You can now ask follow-up questions about the diagnosis, treatment, weather, irrigation, monitoring, or product suitability."
    )

    english = "\n".join(english_lines)
    arabic_lines = [
        "أصبح ملخص التشخيص جاهزًا.",
        f"التشخيص النهائي: {ar_prediction}",
        f"الثقة: {summary['finalConfidence']:.4f}",
        f"الشدة: {localize_label(summary['severity'], 'arabic')}",
        f"مستوى التقييم: {localize_label(summary['assessmentLevel'], 'arabic')}",
    ]

    if actions:
        arabic_lines.append("الخطوات التالية المقترحة:")
        arabic_lines.extend(f"- {action}" for action in actions)

    arabic_lines.append(
        "يمكنك الآن طرح أسئلة متابعة عن التشخيص أو العلاج أو الطقس أو الري أو المراقبة أو ملاءمة المنتج."
    )
    arabic = "\n".join(arabic_lines)

    if language == "arabic":
        return arabic
    if language == "both":
        return f"{english}\n\n{arabic}"
    return english


def localize_node_question(node: Dict[str, Any], language: str) -> str:
    english_question = node.get("question", "")
    arabic_question = node.get("question_ar")

    # Normalize so "ar" and "arabic" both work — raw frontend codes arrive here sometimes
    _lang = normalize_language(language)
    if _lang == "arabic" and arabic_question:
        return arabic_question
    if _lang == "both" and arabic_question:
        return f"{english_question}\n{arabic_question}"
    return localize_question(english_question, _lang)


def normalize_language(language: Optional[str]) -> str:
    if not language:
        return "english"

    lowered = language.strip().lower()
    if lowered in {"ar", "arabic"}:
        return "arabic"
    if lowered in {"both"}:
        return "both"
    return "english"


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()
