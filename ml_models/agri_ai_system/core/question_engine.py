from typing import Any, Dict, List, Optional
import re

from core.question_graph import QUESTION_GRAPH, START_NODES
from core.chat_state import ChatState

from core.translations import t

def get_treatment_questions(lang="en"):
    return [
        t("treatment_type", lang),
        t("treatment_name", lang),
        t("treatment_method", lang),
        t("treatment_effect", lang)
    ]
NUMBER_WORDS = {
    "zero": 0,
    "one": 1,
    "two": 2,
    "three": 3,
    "four": 4,
    "five": 5,
    "six": 6,
    "seven": 7,
    "eight": 8,
    "nine": 9,
    "ten": 10,
}


YES_WORDS = {
    "yes", "yeah", "yep", "correct", "true", "sure", "affirmative",
    "نعم", "اي", "إي", "اه", "أه", "صح",
    "eh", "ee", "e", "yesh"
}

NO_WORDS = {
    "no", "nope", "negative", "false",
    "لا", "لأ", "كلا",
    "la", "la2", "noo"
}

UNKNOWN_WORDS = {
    "unknown", "not sure", "i don't know", "dont know", "not known",
    "غير معروف", "مش عارف", "ما بعرف", "لا اعرف",
    "ma baaref", "ma baarf", "mesh 3aref", "mish 3aref"
}

LOW_WORDS = {
    "low", "slight", "small", "mild",
    "خفيف", "خفيفة", "قليل", "بسيط",
    "khafif", "khafife", "shway"
}

MODERATE_WORDS = {
    "moderate", "medium", "average",
    "متوسط", "متوسطة",
    "motawasit", "medium"
}

HIGH_WORDS = {
    "high", "severe", "serious", "strong",
    "شديد", "شديدة", "قوي", "كتير",
    "shdid", "shdide", "ktir", "awe"
}


def get_start_node(diagnosis_type: str, prediction: str) -> str:
    group = START_NODES.get(diagnosis_type, {})
    return group.get(prediction, group.get("default"))


def clean_text(text: str) -> str:
    return text.strip().lower()


def extract_number(text: str) -> Optional[int]:
    t = clean_text(text)

    digit_match = re.search(r"\d+", t)
    if digit_match:
        return int(digit_match.group())

    for word, number in NUMBER_WORDS.items():
        if word in t:
            return number

    return None


def normalize_yes_no_unknown(text: str) -> str:
    t = clean_text(text)

    if t in YES_WORDS:
        return "yes"
    if t in NO_WORDS:
        return "no"
    if t in UNKNOWN_WORDS:
        return "unknown"

    if "yes" in t or "yeah" in t or "yep" in t:
        return "yes"
    if t.startswith("no") or "not really" in t:
        return "no"
    if "don't know" in t or "dont know" in t or "not sure" in t:
        return "unknown"

    # Better handling for spoken-style confirmations
    if "i see" in t or "i can see" in t or "there is" in t or "it started" in t:
        return "yes"

    return t


def normalize_severity(text: str) -> str:
    t = clean_text(text)

    if t in LOW_WORDS:
        return "low"
    if t in MODERATE_WORDS:
        return "moderate"
    if t in HIGH_WORDS:
        return "high"
    if t in UNKNOWN_WORDS:
        return "unknown"

    if "low" in t or "slight" in t or "mild" in t:
        return "low"
    if "moderate" in t or "medium" in t:
        return "moderate"
    if "high" in t or "severe" in t or "serious" in t:
        return "high"

    return t


def normalize_answer(answer: str, answer_type: str, options: Optional[List[str]] = None) -> Any:
    text = answer.strip()
    t = clean_text(text)

    if answer_type == "text":
        return text

    if answer_type == "choice":
        # An exact match against *this question's own* options always wins, before any of the
        # generic keyword heuristics below run. Those heuristics were written against a fixed,
        # global vocabulary (yes/no/severity words/etc.) and can misfire on newer, more specific
        # option tokens — e.g. "older_or_lower_leaves" contains "low", which the severity-keyword
        # check below would otherwise misread as the answer "low".
        if options:
            valid = {str(opt).strip().lower() for opt in options}
            if t in valid:
                return t

        normalized = normalize_yes_no_unknown(t)

        if normalized in {"yes", "no", "unknown"}:
            return normalized
        if t in {"الكل", "كل", "كلها", "all"}:
            return "all"

        if t in {"بعض", "بعضها", "جزء", "some", "part", "few"}:
            return "some"

        if t in {"سماد", "fertilizer"}:
            return "fertilizer"

        if t in {"مبيد", "pesticide", "fungicide", "insecticide"}:
            return t

        if t in {"spray", "soil", "seed", "other", "unknown"}:
            return t

        if t in {"yes", "no", "not_sure"}:
            return t

        severity = normalize_severity(t)
        if severity in {"low", "moderate", "high", "unknown"}:
            return severity

        return normalized

    if answer_type == "number_or_unknown":
        if t in UNKNOWN_WORDS:
            return "unknown"

        num = extract_number(t)
        if num is not None:
            return num

        return "unknown"

    return t


def should_skip_node(state: ChatState, node: Dict[str, Any]) -> bool:
    store_as = node.get("store_as")
    if store_as and store_as in state.answers:
        return True

    if store_as == "previous_treatment":
        history = state.context.get("history", {})
        if history.get("lastTreatment"):
            return True

    return False


def get_node(node_id: str) -> Dict[str, Any]:
    return QUESTION_GRAPH[node_id]


def get_next_node_id(
    state: ChatState,
    current_node: Dict[str, Any],
    normalized_answer: Any
) -> Optional[str]:
    follow_up_map = current_node.get("follow_up_map")
    if follow_up_map:
        return follow_up_map.get(str(normalized_answer), follow_up_map.get("*"))

    return current_node.get("next")


def get_next_askable_node(state: ChatState, node_id: Optional[str]) -> Optional[Dict[str, Any]]:
    while node_id is not None:
        node = get_node(node_id)
        if not should_skip_node(state, node):
            return node
        node_id = node.get("next")
    return None