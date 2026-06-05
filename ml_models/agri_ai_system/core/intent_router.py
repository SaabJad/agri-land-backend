# core/intent_router.py

from __future__ import annotations

from typing import List, Dict, Any, Callable, Optional
import re


FERTILIZER_WORDS = [
    "fertilizer", "nutrient", "potassium", "phosphorus", "nitrogen",
    "ghiza", "potash", "npk", "plant food", "smed", "semad", "smid",
]

PESTICIDE_WORDS = [
    "pesticide", "fungicide", "foliar fungicide", "insecticide",
    "chemical", "spray", "treatment", "medicine", "dawa", "dewa",
]

ALTERNATIVE_WORDS = [
    "instead", "rather", "better", "only", "replace", "enough",
    "not use", "why should i not use", "badal", "badel", "mahal",
]

SUITABILITY_WORDS = [
    "good", "suitable", "help", "helps", "work", "works", "use",
    "apply", "should", "okay", "mnesib", "zabit", "mnih", "safe",
]

WEATHER_WORDS = [
    "rain", "weather", "humidity", "humid", "wind", "temperature",
    "hot", "forecast", "ta2es", "shob", "bared", "sa23a", "shete", "shte",
]

IRRIGATION_WORDS = [
    "irrigation", "water", "watering", "drip", "s2it", "s2eye",
    "sa2et", "es2e", "es2i", "sa2e", "may",
]

DELAY_WORDS = [
    "wait", "delay", "later", "after", "tomorrow", "akharet",
    "akhart", "t2akharet", "nater",
]

NO_ACTION_WORDS = [
    "do nothing", "ignore", "leave untreated", "no treatment",
    "do not treat", "do not spray", "not spray",
    "ma eemlt shi", "ma taaml shi", "ma baaml shi",
    "ma aamlt shi", "ma 3amalt shi",
]

APPLICATION_WORDS = [
    "how apply", "how should", "application", "applied", "spray it",
    "use it", "how to use", "how treatment",
    "how should this treatment be applied",
    "when should i apply treatment", "when apply treatment",
    "when use treatment", "when should i use treatment",
    "kif fine estaamlo", "kif bestaamlo", "kif bestaamil",
]

CAUSE_WORDS = [
    "cause", "causes", "what causes", "why does this happen",
    "what usually causes", "leh hek sar", "shu lsabab", "sabab",
]

CONFIDENCE_WORDS = [
    "certain", "sure", "confidence", "how sure", "how certain",
    "m2akad", "met2akad", "m2akade",
]

MONITOR_WORDS = [
    "monitor", "check", "inspect", "improving", "helping", "working",
    "results", "result", "natije", "natijeh", "ra2eb", "rakeb",
    "check again", "when should i check again",
]

YIELD_WORDS = [
    "yield", "production", "harvest", "output",
    "mahsoul", "ma7soul", "mahsul",
]

RECOMMENDATION_WORDS = [
    "what should i do", "what do you recommend", "recommend",
    "advice", "advise", "what can i do", "what can we do",
    "what treatment should i use", "treatment",
    "shu ra2yak", "sho ra2yak", "shu lezim", "shu lazem",
    "shu a3mel", "sho a3mel", "shu fina na3mel",
]

DIAGNOSIS_CLASSES = [
    "common rust", "rust", "gray leaf spot", "gray_leaf_spot",
    "blight", "northern leaf blight", "northern_leaf_blight",
    "potassium deficiency", "potassium_deficiency",
    "phosphorus deficiency", "phosphorus_deficiency", "mold",
]


def normalize_router_text(text: str) -> str:
    text = str(text).lower().strip()
    text = text.replace("_", " ")
    text = re.sub(r"[^\w\s?]", " ", text)
    text = re.sub(r"\s+", " ", text)
    return text


def has_any(text: str, words: List[str]) -> bool:
    return any(word in text for word in words)


def mentions_diagnosis_class(text: str) -> bool:
    text = normalize_router_text(text)
    return has_any(text, DIAGNOSIS_CLASSES)


def classify_advisory_intent_signal_based(question: str) -> str:
    q = normalize_router_text(question)
    raw = str(question).strip().lower()

    # =====================================================
    # 0. RAW ARABIC / LEBANESE FALLBACKS
    # These run first because normalization sometimes turns
    # Arabic questions into weak strings like "no" or "if".
    # =====================================================

    if any(x in raw for x in [
        "ليش اخترت هالتشخيص",
        "ليش هالتشخيص",
        "لماذا اخترت هذا التشخيص",
        "لماذا هذا التشخيص",
        "لماذا تم اختيار هذا التشخيص",
    ]):
        return "why_this_diagnosis"

    if any(x in raw for x in [
        "ليش هيدا العلاج",
        "ليش هالعلاج",
        "ليش العلاج",
        "لماذا هذا العلاج",
        "لماذا تم اقتراح هذا العلاج",
        "لماذا اقترحت هذا العلاج",
    ]):
        return "why_this_treatment"

    if any(x in raw for x in [
        "امتى لازم طبّقو",
        "امتى لازم طبقو",
        "امتى استعمله",
        "متى يجب تطبيقه",
        "متى أطبقه",
        "متى استخدمه",
        "كيف أطبق العلاج",
        "كيف اطبق العلاج",
        "كيف بدي استعمله",
    ]):
        return "application_method"

    if any(x in raw for x in [
        "كم مرة",
        "كم مرّة",
        "كم مرة بدي استعمله",
        "كم مرة يجب تطبيقه",
        "كم مرة أستخدمه",
        "كم مرة استخدمه",
    ]):
        return "treatment_duration"

    if any(x in raw for x in [
        "شو بصير إذا نطرت",
        "شو بصير اذا نطرت",
        "ماذا لو انتظرت",
        "لو انتظرت",
        "نطرت كم يوم",
        "انتظرت كم يوم",
    ]):
        return "what_if_delay"

    if any(x in raw for x in [
        "ما رشيت",
        "شو لو ما رشيت",
        "إذا ما رشيت",
        "اذا ما رشيت",
        "لو ما رشيت",
        "ما عملت شي",
        "لم أفعل شيئ",
        "لم أفعل شيء",
        "ماذا لو لم أفعل",
        "شو بصير إذا ما عملت شي",
    ]):
        return "what_if_no_action"

    if any(x in raw for x in [
        "ساءت الحالة",
        "سوء الحالة",
        "اذا ساءت",
        "إذا ساءت",
        "شو بصير إذا ساءت الحالة",
        "ماذا يحدث إذا ساءت الحالة",
    ]):
        return "urgency_guidance"

    if any(x in raw for x in [
        "تنتشر بكل الحقل",
        "تنتشر في كامل الحقل",
        "ينتشر في كامل الحقل",
        "تنتشر بالحقل",
        "ممكن تنتشر",
        "هل يمكن أن تنتشر",
    ]):
        return "urgency_guidance"

    if any(x in raw for x in [
        "خطير",
        "خطيرة",
        "خطر",
        "لازم اتصرف بسرعة",
        "لازم أتصرف بسرعة",
        "هل هذه الحالة طارئة",
        "طارئة",
        "مستعجل",
    ]):
        return "urgency_guidance"

    if any(x in raw for x in [
        "الرطوبة",
        "رطوبة",
        "الطقس",
        "مطر",
        "شتت",
        "شتي",
        "إذا شتت بعد الرش",
        "اذا شتت بعد الرش",
        "مطر بعد الرش",
        "بعد الرش",
        "هل تؤثر الرطوبة",
    ]):
        return "weather_impact"

    if any(x in raw for x in [
        "الري",
        "المي",
        "الماء",
        "اسقي",
        "أسقي",
        "السقي",
        "هل يؤثر الري",
        "فيني اسقي",
        "فيني أسقي",
    ]):
        return "irrigation_impact"

    if any(x in raw for x in [
        "أضرار جانبية",
        "اضرار جانبية",
        "آثار جانبية",
        "اثار جانبية",
        "مخاطر",
        "في أضرار",
        "في اضرار",
    ]):
        return "side_effects"

    if any(x in raw for x in [
        "شو لازم انتبه",
        "شو لازم انتبهلو",
        "احتياطات",
        "احتياط",
        "السلامة",
        "آمن",
        "امن",
        "هالعلاج آمن",
        "هل هذا العلاج آمن",
    ]):
        return "safety_precautions"

    if any(x in raw for x in [
        "كيف بعرف إذا نفع",
        "كيف أعرف إذا نفع",
        "كيف بعرف اذا نفع",
        "إذا تحسن",
        "اذا تحسن",
        "كيف أعرف أن العلاج ناجح",
        "كيف بعرف إذا العلاج نفع",
    ]):
        return "monitoring_guidance"

    if any(x in raw for x in [
        "امتى لازم ارجع افحص",
        "متى يجب إعادة الفحص",
        "متى أعيد الفحص",
        "ارجع افحص",
        "إعادة الفحص",
        "اعادة الفحص",
    ]):
        return "monitoring_guidance"

    if any(x in raw for x in [
        "حلول تانية",
        "حلول أخرى",
        "بدائل",
        "علاج بديل",
        "حل تاني",
        "في حلول تانية",
    ]):
        return "alternative_treatment"

    if raw.strip() in {
        "دوا", "دواء", "علاج", "العلاج", "شو العلاج", "ما العلاج", "شو الدوا"
    }:
        return "general_recommendation"

    # =====================================================
    # 1. FLAGS
    # =====================================================

    has_fertilizer = has_any(q, FERTILIZER_WORDS)
    has_pesticide = has_any(q, PESTICIDE_WORDS)
    has_alternative = has_any(q, ALTERNATIVE_WORDS)
    has_suitability = has_any(q, SUITABILITY_WORDS)

    # =====================================================
    # 2. DIAGNOSIS
    # =====================================================

    if "why is it not" in q or "why not" in q:
        return "why_not_other_diagnosis"

    if (
        "why this diagnosis" in q
        or "why selected this diagnosis" in q
        or ("why" in q and "diagnosis" in q)
        or ("selected" in q and "diagnosis" in q)
        or "why do you think" in q
        or "why are you saying" in q
        or "why diagnosis" in q
    ):
        return "why_this_diagnosis"

    if has_any(q, CONFIDENCE_WORDS) or "sure about" in q:
        if "treatment" in q or "spray" in q or "fungicide" in q:
            return "why_this_treatment"
        return "diagnosis_confidence"

    if has_any(q, CAUSE_WORDS):
        return "disease_cause"

    # =====================================================
    # 3. TREATMENT
    # =====================================================

    if (
        "why this treatment" in q
        or "why selected this treatment" in q
        or ("why" in q and "treatment" in q)
        or ("suggested" in q and "treatment" in q)
        or ("why" in q and ("fungicide" in q or "pesticide" in q or "spray" in q or "chemical" in q))
    ):
        return "why_this_treatment"

    if q in {
        "how treatment",
        "how to use treatment",
        "how use treatment",
        "how use it",
        "how to use it",
    }:
        return "application_method"

    if (
        has_any(q, APPLICATION_WORDS)
        or "applied" in q
        or q.startswith("how treatment")
        or "when should i apply treatment" in q
        or "when apply treatment" in q
        or "when use treatment" in q
        or ("when" in q and "treatment" in q)
    ):
        return "application_method"

    if (
        "how many times should i apply treatment" in q
        or "how many times" in q
        or "repeat treatment" in q
        or "how long" in q
        or "how many days" in q
        or "repeat" in q
        or "interval" in q
        or "for how many days" in q
        or "kam yom" in q
    ):
        return "treatment_duration"

    if (
        q in {"treatment suitable", "is this treatment suitable"}
        or "is this treatment suitable" in q
        or "treatment suitable" in q
        or "treatment good" in q
        or "treatment okay" in q
        or "is this treatment safe" in q
        or ("treatment" in q and has_suitability)
    ):
        return "product_suitability"

    if "what is" in q and has_pesticide:
        return "product_category_identification"

    if has_pesticide and (has_suitability or has_alternative):
        return "product_suitability"

    # =====================================================
    # 4. FERTILIZER
    # =====================================================

    if has_fertilizer and (
        has_alternative
        or has_suitability
        or has_pesticide
        or "why" in q
        or "should" in q
        or "can i" in q
        or "solve" in q
        or "only" in q
        or "enough" in q
    ):
        return "fertilizer_vs_pesticide"

    if has_fertilizer:
        return "fertilizer_guidance"

    # =====================================================
    # 5. WEATHER / IRRIGATION
    # =====================================================

    if (
        has_any(q, WEATHER_WORDS)
        or "rain affect" in q
        or "humidity affect" in q
        or ("humidity" in q and "disease" in q)
        or "what happens if it rains after treatment" in q
        or "rain after treatment" in q
        or "rain after spray" in q
    ):
        return "weather_impact"

    if (
        q in {"water treatment", "water after treatment", "can i water after treatment"}
        or has_any(q, IRRIGATION_WORDS)
        or "water" in q
        or "irrigation" in q
        or "does irrigation affect" in q
    ):
        return "irrigation_impact"

    # =====================================================
    # 6. DELAY / NO ACTION / URGENCY
    # =====================================================

    if has_any(q, NO_ACTION_WORDS):
        return "what_if_no_action"

    if (
        has_any(q, DELAY_WORDS)
        or "delay treatment" in q
        or "wait several days" in q
        or "wait how many days" in q
        or ("wait" in q and "days" in q)
    ):
        return "what_if_delay"

    if (
        "spread whole field" in q
        or "spread to the whole field" in q
        or ("spread" in q and "field" in q)
        or "urgent" in q
        or "act now" in q
        or "serious" in q
        or "urgency" in q
    ):
        return "urgency_guidance"

    # =====================================================
    # 7. MONITORING / SAFETY / RISK
    # =====================================================

    if (
        "what should i monitor" in q
        or "what monitor" in q
        or "monitor" in q
        or "check again" in q
        or "when should i check again" in q
        or "check results" in q
        or "check the results" in q
        or "how do i know" in q
        or "improving" in q
        or "working" in q
        or "natije" in q
        or "natijeh" in q
        or has_any(q, MONITOR_WORDS)
    ):
        return "monitoring_guidance"

    if (
        "side effects" in q
        or "side effect" in q
        or "risks" in q
        or "risk" in q
        or "harm" in q
        or "damage" in q
    ):
        return "side_effects"

    if (
        "precautions" in q
        or "precaution" in q
        or "safety" in q
        or "warning" in q
        or "careful" in q
    ):
        return "safety_precautions"

    # =====================================================
    # 8. YIELD / ALTERNATIVES / RECOMMENDATION
    # =====================================================

    if has_any(q, YIELD_WORDS) or "affect yield" in q or "reduce yield" in q:
        return "yield_risk"

    if (
        "alternative" in q
        or "another option" in q
        or "other solution" in q
        or "what alternative treatments exist" in q
    ):
        return "alternative_treatment"

    if has_any(q, RECOMMENDATION_WORDS):
        return "general_recommendation"

    # =====================================================
    # 9. GENERAL WHAT-IF FALLBACK
    # =====================================================

    if "what if" in q:
        return "general_followup"

    return "unknown"


def extract_advisory_entities(
    question: str,
    product_lookup_func: Optional[Callable[[str], Any]] = None,
) -> Dict[str, Any]:

    try:
        from core.language_understanding import normalize_farmer_question
        normalized_data = normalize_farmer_question(question)
        q = normalize_router_text(normalized_data.get("normalized_text", question))
    except Exception:
        q = normalize_router_text(question)

    duration_days = None

    match = re.search(r"\b(\d+)\s*days?\b", q)
    if match:
        duration_days = int(match.group(1))

    if duration_days is None:
        match_ar = re.search(r"\b(\d+)\s*(يوم|ايام|أيام)\b", question)
        if match_ar:
            duration_days = int(match_ar.group(1))

    entities = {
        "duration_days": duration_days,

        "mentions_fertilizer": has_any(q, FERTILIZER_WORDS),
        "mentions_pesticide": has_any(q, PESTICIDE_WORDS),
        "mentions_weather": has_any(q, WEATHER_WORDS),
        "mentions_irrigation": has_any(q, IRRIGATION_WORDS),
        "mentions_delay": has_any(q, DELAY_WORDS),
        "mentions_no_action": has_any(q, NO_ACTION_WORDS),
        "mentions_yield": has_any(q, YIELD_WORDS),

        "mentions_diagnosis_class": mentions_diagnosis_class(q),
        "mentions_general_recommendation": has_any(q, RECOMMENDATION_WORDS),

        "raw_text": question,
        "normalized_text": q,

        "recognized_product": None,
    }

    if product_lookup_func:
        try:
            entities["recognized_product"] = product_lookup_func(question)
        except Exception:
            entities["recognized_product"] = None

    return entities