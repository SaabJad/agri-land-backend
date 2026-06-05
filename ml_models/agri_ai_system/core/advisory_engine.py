# core/advisory_engine.py

from __future__ import annotations
from core.language_understanding import normalize_farmer_question
from core.intent_router import classify_advisory_intent_signal_based, extract_advisory_entities
from core.intent_router import classify_advisory_intent_signal_based
from core.response_language import format_answer_by_language
from typing import Dict, Any, List, Optional
import json
import os
import re

from core.language_understanding import normalize_farmer_question


SUPPORTED_INTENTS = {
    "why_this_diagnosis",
    "why_not_other_diagnosis",
    "why_this_treatment",
    "diagnosis_confidence",
    "disease_cause",

    "what_if_delay",
    "what_if_no_action",
    "urgency_guidance",

    "application_method",
    "treatment_duration",

    "side_effects",
    "safety_precautions",

    "product_category_identification",
    "product_suitability",

    "fertilizer_guidance",
    "fertilizer_vs_pesticide",

    "weather_impact",
    "irrigation_impact",

    "alternative_treatment",
    "monitoring_guidance",
    "yield_risk",

    "general_followup",
    "unknown",
}


def safe_lower(value: Any) -> str:
    if value is None:
        return ""
    return str(value).strip().lower()


def safe_str(value: Any, default: str = "unknown") -> str:
    if value is None:
        return default
    text = str(value).strip()
    return text if text else default


def normalize_text(text: str) -> str:
    return re.sub(r"\s+", " ", str(text).strip().lower())


def extract_number(text: str) -> Optional[int]:
    match = re.search(r"\b(\d+)\b", text)
    if match:
        return int(match.group(1))
    return None


def load_pesticide_catalog(path: str = "mock_data/pesticide_catalog.json") -> Dict[str, Any]:
    from pathlib import Path
    
    # If path is the default relative one, resolve it absolute to the ML root
    p = Path(path)
    if not p.is_absolute() and "mock_data" in path:
        base_dir = Path(__file__).resolve().parents[1]
        p = base_dir / path
        
    if not p.exists():
        return {"products": []}

    try:
        with open(p, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {"products": []}


def find_product_in_catalog(user_question: str, catalog: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    q = normalize_text(user_question)

    for item in catalog.get("products", []):
        name = normalize_text(item.get("name", ""))
        aliases = [normalize_text(a) for a in item.get("aliases", [])]

        if name and name in q:
            return item

        for alias in aliases:
            if alias and alias in q:
                return item

    return None


def build_advisory_context(
    plot_context: Dict[str, Any],
    diagnosis_result: Dict[str, Any],
    farmer_answers: Dict[str, Any],
    recommendation: Dict[str, Any],
) -> Dict[str, Any]:
    return {
        "plotContext": plot_context or {},
        "diagnosis": diagnosis_result or {},
        "farmerAnswers": farmer_answers or {},
        "recommendation": recommendation or {},
    }


def classify_advisory_intent(user_question: str) -> str:
    return classify_advisory_intent_signal_based(user_question)


def extract_entities(user_question: str, catalog=None):
    return extract_advisory_entities(
        user_question,
        product_lookup_func=lambda q: find_product_in_catalog(q, catalog or {"products": []})
    )


def _get_plot_context(context: Dict[str, Any]) -> Dict[str, Any]:
    return context.get("plotContext", {})


def _get_diagnosis_info(context: Dict[str, Any]) -> Dict[str, Any]:
    return context.get("diagnosis", {})


def _get_recommendation_info(context: Dict[str, Any]) -> Dict[str, Any]:
    return context.get("recommendation", {})


def _get_answers(context: Dict[str, Any]) -> Dict[str, Any]:
    return context.get("farmerAnswers", {})


def _get_growth_stage(context: Dict[str, Any]) -> str:
    plot = _get_plot_context(context)
    return safe_str(plot.get("growthStage"))


def _get_weather_summary(context: Dict[str, Any]) -> Dict[str, Any]:
    plot = _get_plot_context(context)
    return plot.get("weather", {})


def _get_agronomy_summary(context: Dict[str, Any]) -> Dict[str, Any]:
    plot = _get_plot_context(context)
    return plot.get("agronomy", {})


def _get_crop_info(context: Dict[str, Any]) -> Dict[str, Any]:
    plot = _get_plot_context(context)
    return {
        "cropType": plot.get("cropType", "unknown"),
        "variety": plot.get("variety", "unknown"),
        "irrigation": plot.get("irrigation", {}),
    }


def _build_uncertainty_note(intent: str, context: Dict[str, Any], entities: Dict[str, Any]) -> str:
    diagnosis = _get_diagnosis_info(context)
    final_conf = diagnosis.get("finalConfidence")

    notes: List[str] = []

    if final_conf is not None and isinstance(final_conf, (int, float)) and final_conf < 0.70:
        notes.append("The current diagnosis confidence is not very high, so advice should be interpreted carefully.")

    if intent in {
        "product_suitability",
        "product_category_identification",
        "treatment_duration",
        "application_method",
        "fertilizer_guidance",
    }:
        notes.append("Exact product use, dose, timing, and interval should follow trusted local guidance or approved label instructions.")

    if intent == "weather_impact":
        notes.append("Weather-related advice becomes stronger when forecast data is available in addition to stored weather history.")

    product = entities.get("recognized_product")
    if entities.get("mentions_treatment") and not product and intent in {"product_suitability", "product_category_identification"}:
        notes.append("I can give general category guidance, but I cannot confirm a specific product without a trusted product or active ingredient record.")

    return " ".join(notes).strip()


def _format_answer(
    intent: str,
    direct_answer: str,
    reasoning: str,
    precautions: str,
    next_step: str,
    uncertainty_note: str,
    used_context_keys: List[str],
) -> Dict[str, Any]:
    parts = [direct_answer, reasoning, precautions, next_step, uncertainty_note]
    final_answer = " ".join(p for p in parts if p)

    return {
        "intent": intent,
        "answer": final_answer.strip(),
        "used_context_keys": used_context_keys,
        "uncertainty_note": uncertainty_note,
    }


def answer_why_this_diagnosis(context: Dict[str, Any], entities: Dict[str, Any]) -> Dict[str, Any]:
    diagnosis = _get_diagnosis_info(context)
    answers = _get_answers(context)

    direct = (
        f"The system suggests {safe_str(diagnosis.get('finalPrediction'))} because the image-based result and follow-up answers fit that issue better than a generic alternative."
    )

    reasoning = (
        f"The final confidence is {diagnosis.get('finalConfidence', 'unknown')}, and the result also uses farmer answers such as spread rate, severity, and visible field signs."
    )

    precautions = (
        "This is still a grounded model-supported assessment, not an absolute laboratory confirmation."
    )

    next_step = (
        f"The best next step is to compare the diagnosis with the observed field pattern and keep monitoring whether the same signs continue. Key stored answers used in the case include: {', '.join(k for k in answers.keys() if not str(k).startswith('_')) or 'none'}."
    )

    return _format_answer(
        "why_this_diagnosis",
        direct,
        reasoning,
        precautions,
        next_step,
        _build_uncertainty_note("why_this_diagnosis", context, entities),
        ["diagnosis", "farmerAnswers"],
    )


def answer_why_not_other_diagnosis(context: Dict[str, Any], entities: Dict[str, Any]) -> Dict[str, Any]:
    diagnosis = _get_diagnosis_info(context)
    top3 = diagnosis.get("top3", [])
    final_pred = safe_str(diagnosis.get("finalPrediction"))

    raw_question = normalize_text(entities.get("raw_text", ""))
    mentioned_alt = None

    for item in top3:
        cls = normalize_text(item.get("class", ""))
        if cls and cls in raw_question and normalize_text(final_pred) != cls:
            mentioned_alt = item
            break

    main_item = None
    for item in top3:
        if normalize_text(item.get("class", "")) == normalize_text(final_pred):
            main_item = item
            break

    if main_item and mentioned_alt:
        direct = (
            f"The system prioritized {main_item['class']} instead of {mentioned_alt['class']} because {main_item['class']} had the stronger overall match."
        )

        reasoning = (
            f"{main_item['class']} confidence was {main_item.get('confidence', 0):.4f}, while {mentioned_alt['class']} confidence was {mentioned_alt.get('confidence', 0):.4f}. "
            "This means the observed visual pattern was more consistent with the selected diagnosis."
        )

        precautions = (
            "Some crop issues overlap visually, so this comparison is useful but not perfect."
        )

        next_step = (
            "You can further verify by checking the field signs that distinguish these two issues."
        )

        return _format_answer(
            "why_not_other_diagnosis",
            direct,
            reasoning,
            precautions,
            next_step,
            _build_uncertainty_note("why_not_other_diagnosis", context, entities),
            ["diagnosis.top3", "diagnosis"],
        )

    if top3 and len(top3) >= 2:
        best = top3[0]
        second = top3[1]

        direct = (
            f"The system prioritized {best['class']} over other likely alternatives because it had the highest match score."
        )

        reasoning = (
            f"The strongest candidate was {best['class']} at {best.get('confidence', 0):.4f}, followed by {second['class']} at {second.get('confidence', 0):.4f}."
        )

        precautions = (
            "The exact alternative depends on which other issue you want to compare against."
        )

        next_step = (
            "Ask again using the comparison name directly, for example: Why not Common Rust?"
        )

        return _format_answer(
            "why_not_other_diagnosis",
            direct,
            reasoning,
            precautions,
            next_step,
            _build_uncertainty_note("why_not_other_diagnosis", context, entities),
            ["diagnosis.top3"],
        )

    return _format_answer(
        "why_not_other_diagnosis",
        "I do not have enough comparison data to explain the alternative diagnosis clearly.",
        "",
        "",
        "",
        _build_uncertainty_note("why_not_other_diagnosis", context, entities),
        ["diagnosis"],
    )


def answer_diagnosis_confidence(context: Dict[str, Any], entities: Dict[str, Any]) -> Dict[str, Any]:
    diagnosis = _get_diagnosis_info(context)
    pred = safe_str(diagnosis.get("finalPrediction"))
    conf = diagnosis.get("finalConfidence", "unknown")
    assessment = safe_str(diagnosis.get("assessmentLevel"))

    if isinstance(conf, (int, float)):
        conf_text = f"{conf:.4f}"
    else:
        conf_text = safe_str(conf)

    direct = f"The system is currently at confidence {conf_text} for the diagnosis {pred}."

    reasoning = (
        f"This confidence is based on the image result plus the follow-up farmer answers, and the final assessment level is {assessment}."
    )

    precautions = (
        "This is not absolute certainty. Field verification is still important, especially when different crop issues can look similar."
    )

    next_step = (
        "You can improve confidence by checking whether the field symptoms match the expected pattern across multiple plants."
    )

    return _format_answer(
        "diagnosis_confidence",
        direct,
        reasoning,
        precautions,
        next_step,
        _build_uncertainty_note("diagnosis_confidence", context, entities),
        ["diagnosis", "farmerAnswers"],
    )


def answer_disease_cause(context: Dict[str, Any], entities: Dict[str, Any]) -> Dict[str, Any]:
    diagnosis = _get_diagnosis_info(context)
    pred = safe_str(diagnosis.get("finalPrediction"))
    weather = _get_weather_summary(context)

    if pred == "Gray_Leaf_Spot":
        direct = (
            "Gray Leaf Spot is usually associated with fungal disease development under humid and leaf-wet conditions."
        )

        reasoning = (
            f"In this case, stored weather includes humidity around {weather.get('humidity', 'unknown')} and rainfall around {weather.get('rainfall', 'unknown')}, which can support disease activity."
        )

        precautions = (
            "Field conditions such as crop residue, leaf wetness, canopy environment, and susceptible conditions can influence how strongly the disease develops."
        )

        next_step = (
            "Continue monitoring lesion shape, spread pattern, and canopy distribution to confirm that the field pattern still matches Gray Leaf Spot."
        )

        return _format_answer(
            "disease_cause",
            direct,
            reasoning,
            precautions,
            next_step,
            _build_uncertainty_note("disease_cause", context, entities),
            ["diagnosis", "plotContext.weather"],
        )

    direct = (
        f"The usual cause depends on the diagnosed issue, and the current case is {pred}."
    )

    reasoning = (
        "Different diseases, nutrient issues, and insect problems have different underlying causes, so the explanation should match the diagnosed class."
    )

    precautions = (
        "Cause explanation should remain tied to the current diagnosis rather than generalize across all crop problems."
    )

    next_step = (
        "A stronger next version can include cause knowledge per class in a structured knowledge base."
    )

    return _format_answer(
        "disease_cause",
        direct,
        reasoning,
        precautions,
        next_step,
        _build_uncertainty_note("disease_cause", context, entities),
        ["diagnosis"],
    )


def answer_why_this_treatment(context: Dict[str, Any], entities: Dict[str, Any]) -> Dict[str, Any]:
    diagnosis = _get_diagnosis_info(context)
    weather = _get_weather_summary(context)
    crop = _get_crop_info(context)
    severity = safe_lower(diagnosis.get("severity"))
    final_pred = diagnosis.get("finalPrediction", "the current issue")
    growth_stage = _get_growth_stage(context)

    direct = (
        f"This treatment approach is being suggested because the current case is most consistent with {final_pred}, and the recommendation is meant to match that issue rather than provide a generic action."
    )

    reasoning = (
        f"The reasoning uses the current diagnosis, the estimated severity ({severity or 'unknown'}), the crop stage ({growth_stage}), the crop variety ({crop.get('variety', 'unknown')}), and recent field conditions such as humidity ({weather.get('humidity', 'unknown')}) and rainfall ({weather.get('rainfall', 'unknown')})."
    )

    precautions = (
        "This does not mean every product in that treatment category is automatically suitable. The exact product choice still depends on local approval, active ingredient, application timing, and field confirmation."
    )

    next_step = (
        "The best next step is to confirm the issue pattern across several plants and then follow the treatment category guidance already provided."
    )

    return _format_answer(
        "why_this_treatment",
        direct,
        reasoning,
        precautions,
        next_step,
        _build_uncertainty_note("why_this_treatment", context, entities),
        ["diagnosis", "plotContext.weather", "plotContext.growthStage", "plotContext.variety", "recommendation"],
    )


def answer_what_if_delay(context: Dict[str, Any], entities: Dict[str, Any]) -> Dict[str, Any]:
    diagnosis = _get_diagnosis_info(context)
    farmer_answers = _get_answers(context)
    severity = safe_lower(diagnosis.get("severity"))
    spread = safe_lower(farmer_answers.get("spread_rate"))
    days = entities.get("duration_days")

    delay_text = f"{days} days" if days else "some additional time"

    direct = (
        f"Delaying treatment for {delay_text} may increase the risk that the issue progresses, especially if it is active and already causing visible damage."
    )

    reasoning = (
        f"In this case, the current severity is {severity or 'unknown'} and the reported spread rate is {spread or 'unknown'}, so waiting could allow additional damage before the next intervention decision."
    )

    precautions = (
        "A short delay may sometimes be acceptable for monitoring-only situations, but it is less appropriate when the issue appears active, spreading, or already severe."
    )

    next_step = (
        "If you are considering delaying action, re-check several plants, monitor spread, and compare new symptoms before extending the wait."
    )

    return _format_answer(
        "what_if_delay",
        direct,
        reasoning,
        precautions,
        next_step,
        _build_uncertainty_note("what_if_delay", context, entities),
        ["diagnosis", "farmerAnswers", "recommendation"],
    )


def answer_what_if_no_action(context: Dict[str, Any], entities: Dict[str, Any]) -> Dict[str, Any]:
    diagnosis = _get_diagnosis_info(context)
    severity = safe_lower(diagnosis.get("severity"))
    final_pred = diagnosis.get("finalPrediction", "the issue")

    direct = (
        f"If no action is taken, there is a chance that {final_pred} continues to affect leaf area, plant vigor, or crop performance depending on how active it is."
    )

    reasoning = (
        f"The current case is assessed at severity {severity or 'unknown'}, so doing nothing may be more risky when symptoms are already visible or increasing."
    )

    precautions = (
        "Monitoring-only can sometimes be reasonable for mild or uncertain cases, but it is weaker when severity is moderate to high or spread is continuing."
    )

    next_step = (
        "If you choose not to treat immediately, document changes over the next short period and compare whether the affected area expands."
    )

    return _format_answer(
        "what_if_no_action",
        direct,
        reasoning,
        precautions,
        next_step,
        _build_uncertainty_note("what_if_no_action", context, entities),
        ["diagnosis", "farmerAnswers", "recommendation"],
    )


def answer_urgency_guidance(context: Dict[str, Any], entities: Dict[str, Any]) -> Dict[str, Any]:
    diagnosis = _get_diagnosis_info(context)
    answers = _get_answers(context)

    direct = (
        f"The urgency depends mainly on the current severity ({safe_str(diagnosis.get('severity'))}), confidence, and whether the issue seems to be spreading."
    )

    reasoning = (
        f"In this case, the spread rate recorded was {safe_str(answers.get('spread_rate'))} and the final assessment level is {safe_str(diagnosis.get('assessmentLevel'))}."
    )

    precautions = (
        "Urgency should be interpreted case by case rather than as a fixed rule for every diagnosis."
    )

    next_step = (
        "If severity is increasing or spread is active, the system should treat the case as more urgent."
    )

    return _format_answer(
        "urgency_guidance",
        direct,
        reasoning,
        precautions,
        next_step,
        _build_uncertainty_note("urgency_guidance", context, entities),
        ["diagnosis", "farmerAnswers"],
    )


def answer_application_method(context: Dict[str, Any], entities: Dict[str, Any]) -> Dict[str, Any]:
    recommendation = _get_recommendation_info(context)
    treatment_list = recommendation.get("treatment", [])

    direct = (
        "The application method depends on the exact treatment category and product, so the chatbot should give general guidance rather than a product-specific instruction."
    )

    reasoning = (
        "For the current case, the recommendation describes a treatment category and timing logic, not a specific branded product with a fixed label instruction."
    )

    precautions = (
        "The exact method, rate, interval, and timing should come from the approved label and active ingredient guidance, especially if the farmer is considering a named product."
    )

    next_step = (
        f"Current treatment guidance in this case is: {', '.join(str(x) for x in treatment_list[:2]) if treatment_list else 'review the generated treatment section'}."
    )

    return _format_answer(
        "application_method",
        direct,
        reasoning,
        precautions,
        next_step,
        _build_uncertainty_note("application_method", context, entities),
        ["recommendation", "diagnosis"],
    )


def answer_treatment_duration(context: Dict[str, Any], entities: Dict[str, Any]) -> Dict[str, Any]:
    days = entities.get("duration_days")
    duration_phrase = f"for {days} days" if days else "for a repeated period"

    direct = (
        f"Applying a treatment {duration_phrase} is not automatically a good idea, because treatment duration and interval depend on the product type, crop stage, and current issue."
    )

    reasoning = (
        "The chatbot should not approve a duration just because the farmer asks it. It should compare the treatment category with the diagnosis and then remind the user that exact repeat intervals require trusted product guidance."
    )

    precautions = (
        "Repeating too often, extending treatment arbitrarily, or using the wrong category may reduce benefit and increase unnecessary exposure or cost."
    )

    next_step = (
        "If you want, provide the product name or active ingredient, and I can assess whether its category appears relevant to the current diagnosis."
    )

    return _format_answer(
        "treatment_duration",
        direct,
        reasoning,
        precautions,
        next_step,
        _build_uncertainty_note("treatment_duration", context, entities),
        ["diagnosis", "plotContext.growthStage", "recommendation"],
    )


def answer_side_effects(context: Dict[str, Any], entities: Dict[str, Any]) -> Dict[str, Any]:
    diagnosis = _get_diagnosis_info(context)
    final_pred = diagnosis.get("finalPrediction", "the issue")

    direct = (
        "Any treatment can have downsides if it is poorly matched, overused, mistimed, or applied under unsuitable field conditions."
    )

    reasoning = (
        f"For this case, the goal is to match the treatment category to {final_pred}. Using the wrong category, repeating too often, or applying under poor conditions may reduce effectiveness or create unnecessary crop stress and cost."
    )

    precautions = (
        "Possible concerns include poor control, wasted application, avoidable crop stress, and the need for repeated intervention if the underlying issue was misidentified."
    )

    next_step = (
        "Use only the treatment category that fits the diagnosis, follow approved instructions, and monitor plant response after application."
    )

    return _format_answer(
        "side_effects",
        direct,
        reasoning,
        precautions,
        next_step,
        _build_uncertainty_note("side_effects", context, entities),
        ["diagnosis", "recommendation"],
    )


def answer_safety_precautions(context: Dict[str, Any], entities: Dict[str, Any]) -> Dict[str, Any]:
    direct = (
        "The main precautions are to confirm the issue first, use the correct treatment category, and avoid improvised timing or dosage decisions."
    )

    reasoning = (
        "Because suitability depends on the diagnosis, crop stage, weather, and the exact product type, precautionary guidance should be based on the current case rather than a generic routine."
    )

    precautions = (
        "Always check local approval, active ingredient guidance, application conditions, protective measures, and label restrictions before use."
    )

    next_step = (
        "If you have a specific product in mind, provide its name or active ingredient and I can tell you whether it appears aligned with the current diagnosis category."
    )

    return _format_answer(
        "safety_precautions",
        direct,
        reasoning,
        precautions,
        next_step,
        _build_uncertainty_note("safety_precautions", context, entities),
        ["diagnosis", "plotContext", "recommendation"],
    )


def answer_product_category_identification(context: Dict[str, Any], entities: Dict[str, Any]) -> Dict[str, Any]:
    product = entities.get("recognized_product")

    if product:
        direct = (
            f"{safe_str(product.get('name'))} appears to belong to the '{safe_str(product.get('category'))}' category."
        )

        reasoning = (
            f"It is usually used for {', '.join(product.get('used_for', [])) or 'unknown uses'}."
        )

        precautions = (
            "Identifying the category is not the same as confirming that it is suitable for the current diagnosis."
        )

        next_step = (
            "The next step is to compare that product category with the current diagnosis path."
        )

        return _format_answer(
            "product_category_identification",
            direct,
            reasoning,
            precautions,
            next_step,
            _build_uncertainty_note("product_category_identification", context, entities),
            ["product_catalog"],
        )

    direct = (
        "I can identify a product category if the product name or active ingredient is recognized."
    )

    reasoning = (
        "Right now I do not have enough trusted product information from the question alone."
    )

    precautions = (
        "Do not assume a product category just from a vague or incomplete name."
    )

    next_step = (
        "Provide the exact product name or active ingredient."
    )

    return _format_answer(
        "product_category_identification",
        direct,
        reasoning,
        precautions,
        next_step,
        _build_uncertainty_note("product_category_identification", context, entities),
        ["product_catalog"],
    )


def answer_product_suitability(context: Dict[str, Any], entities: Dict[str, Any]) -> Dict[str, Any]:
    diagnosis = _get_diagnosis_info(context)
    diagnosis_type = safe_lower(diagnosis.get("diagnosisType"))
    final_pred = diagnosis.get("finalPrediction", "the issue")
    product = entities.get("recognized_product")

    if product:
        product_name = product.get("name", "the product")
        category = product.get("category", "unknown")
        used_for = ", ".join(product.get("used_for", [])) or "unknown uses"

        aligned = False
        if diagnosis_type == "symptom" and category == "fungicide":
            aligned = True
        elif diagnosis_type == "insect" and category == "insecticide":
            aligned = True

        direct = (
            f"{product_name} appears to belong to the '{category}' category and is usually used for {used_for}."
        )

        if aligned:
            reasoning = (
                f"That category may be broadly aligned with the current diagnosis because this case is currently classified as {diagnosis_type} and the suspected issue is {final_pred}."
            )
        else:
            reasoning = (
                f"That category does not appear strongly aligned with the current diagnosis, because this case is currently classified as {diagnosis_type} and the suspected issue is {final_pred}."
            )

        precautions = (
            "This is only a category-level assessment. Exact suitability still depends on active ingredient, local approval, crop stage, target issue, and label instructions."
        )

        next_step = (
            "If you store active ingredient and approved target-use data later, the chatbot can give a stronger answer than category-level matching."
        )

        return _format_answer(
            "product_suitability",
            direct,
            reasoning,
            precautions,
            next_step,
            _build_uncertainty_note("product_suitability", context, entities),
            ["diagnosis", "recommendation", "product_catalog"],
        )

    direct = (
        "I can assess a named product at the category level, but I need either a recognized product record or the active ingredient to do that reliably."
    )

    reasoning = (
        f"For this case, the current diagnosis type is {diagnosis_type or 'unknown'} and the suspected issue is {final_pred}, so the first question is whether the product belongs to a treatment category that matches the diagnosis."
    )

    precautions = (
        "Without product data, I should not approve or reject a specific pesticide by name alone."
    )

    next_step = (
        "Provide the product name exactly as written, or its active ingredient, and I can compare its category with the current case."
    )

    return _format_answer(
        "product_suitability",
        direct,
        reasoning,
        precautions,
        next_step,
        _build_uncertainty_note("product_suitability", context, entities),
        ["diagnosis", "recommendation"],
    )


def answer_fertilizer_guidance(context: Dict[str, Any], entities: Dict[str, Any]) -> Dict[str, Any]:
    diagnosis = _get_diagnosis_info(context)
    final_pred = safe_str(diagnosis.get("finalPrediction"))
    growth_stage = _get_growth_stage(context)
    severity = safe_str(diagnosis.get("severity"))

    nutrient_like_labels = {
        "Potassium_Deficiency",
        "Phosphorus_Deficiency",
        "Nitrogen_Deficiency",
        "Nutrient_Deficiency",
    }

    if final_pred in nutrient_like_labels:
        direct = (
            "If the current case is a nutrient-deficiency issue, then the relevant response family is fertilizer or nutrient correction rather than pesticide use."
        )

        reasoning = (
            f"The current diagnosis is {final_pred}, with crop stage {growth_stage} and severity {severity}, so the advisory layer should guide the farmer toward nutrient-support logic."
        )

        precautions = (
            "The chatbot should stay category-level unless you have trusted fertilizer composition and recommendation data."
        )

        next_step = (
            "A good next version of your system can compare specific fertilizer products once trusted nutrient-product data is added."
        )

        return _format_answer(
            "fertilizer_guidance",
            direct,
            reasoning,
            precautions,
            next_step,
            _build_uncertainty_note("fertilizer_guidance", context, entities),
            ["diagnosis", "plotContext.growthStage"],
        )

    direct = (
        "Fertilizer is not automatically the right answer unless the current case is actually nutrient-related."
    )

    reasoning = (
        f"The current diagnosis is {final_pred}, so the chatbot should first determine whether the issue is nutrient-related or not."
    )

    precautions = (
        "If the issue is disease-like or insect-related, fertilizer may support overall crop condition but may not solve the main cause."
    )

    next_step = (
        "The chatbot should compare whether the diagnosis is a nutrient deficiency before recommending fertilizer as the main intervention."
    )

    return _format_answer(
        "fertilizer_guidance",
        direct,
        reasoning,
        precautions,
        next_step,
        _build_uncertainty_note("fertilizer_guidance", context, entities),
        ["diagnosis"],
    )


def answer_fertilizer_vs_pesticide(context: Dict[str, Any], entities: Dict[str, Any]) -> Dict[str, Any]:
    diagnosis = _get_diagnosis_info(context)
    diagnosis_type = safe_str(diagnosis.get("diagnosisType"))
    final_pred = safe_str(diagnosis.get("finalPrediction"))

    direct = (
        "Whether fertilizer or pesticide is relevant depends first on the diagnosed issue category."
    )

    reasoning = (
        f"In this case, the diagnosis path is {diagnosis_type} and the suspected issue is {final_pred}, so the intervention family should match that path."
    )

    precautions = (
        "Fertilizer is not a substitute for an insect problem, and a pesticide is not a substitute for a nutrient deficiency."
    )

    next_step = (
        "The chatbot should first identify whether the case is nutrient-related, symptom-disease-related, or insect-related before comparing treatment families."
    )

    return _format_answer(
        "fertilizer_vs_pesticide",
        direct,
        reasoning,
        precautions,
        next_step,
        _build_uncertainty_note("fertilizer_vs_pesticide", context, entities),
        ["diagnosis"],
    )


def answer_weather_impact(context: Dict[str, Any], entities: Dict[str, Any]) -> Dict[str, Any]:
    weather = _get_weather_summary(context)

    direct = (
        "Weather can strongly affect both the development of the problem and the practicality of treatment timing."
    )

    reasoning = (
        f"In this case, recent weather context includes humidity {weather.get('humidity', 'unknown')}, rainfall {weather.get('rainfall', 'unknown')}, maximum temperature {weather.get('tmax', 'unknown')}, and 7-day average temperature {weather.get('tempAvg7Days', 'unknown')}."
    )

    precautions = (
        "Recent weather helps interpret the case, but exact treatment timing decisions are stronger when forecast data is also available."
    )

    next_step = (
        "If you later connect a forecast API, this answer can become much more precise for questions about rain, timing, and application windows."
    )

    return _format_answer(
        "weather_impact",
        direct,
        reasoning,
        precautions,
        next_step,
        _build_uncertainty_note("weather_impact", context, entities),
        ["plotContext.weather", "diagnosis", "recommendation"],
    )


def answer_irrigation_impact(context: Dict[str, Any], entities: Dict[str, Any]) -> Dict[str, Any]:
    crop = _get_crop_info(context)
    agronomy = _get_agronomy_summary(context)

    direct = (
        "Irrigation decisions should be considered carefully, because they interact with plant stress, soil moisture, and sometimes treatment timing."
    )

    reasoning = (
        f"The current plot uses {crop.get('irrigation', {}).get('method', 'unknown')} irrigation, and estimated soil moisture is {agronomy.get('soilMoisture', 'unknown')}."
    )

    precautions = (
        "Irrigation may support crop recovery in some situations, but it does not automatically replace the need for disease, insect, or deficiency-specific action."
    )

    next_step = (
        "The chatbot should compare irrigation as a supportive measure, not assume it is the main solution unless the case points to water-related stress or a compatible agronomic cause."
    )

    return _format_answer(
        "irrigation_impact",
        direct,
        reasoning,
        precautions,
        next_step,
        _build_uncertainty_note("irrigation_impact", context, entities),
        ["plotContext.irrigation", "plotContext.agronomy", "diagnosis"],
    )


def answer_alternative_treatment(context: Dict[str, Any], entities: Dict[str, Any]) -> Dict[str, Any]:
    diagnosis = _get_diagnosis_info(context)
    diagnosis_type = safe_lower(diagnosis.get("diagnosisType"))
    final_pred = diagnosis.get("finalPrediction", "the issue")

    direct = (
        "Yes, alternatives can exist, but the right alternative depends on whether the issue is disease-related, insect-related, or nutrient-related."
    )

    reasoning = (
        f"The current case is {diagnosis_type or 'unknown'}-based and is most consistent with {final_pred}, so alternatives should be evaluated by category rather than by random substitution."
    )

    precautions = (
        "A fertilizer is not a substitute for an insect problem, and an insecticide is not a substitute for a symptom pattern that is more consistent with disease or nutrient stress."
    )

    next_step = (
        "A good next version of your system can return treatment alternatives by category: monitoring, cultural control, non-chemical option, and chemical category."
    )

    return _format_answer(
        "alternative_treatment",
        direct,
        reasoning,
        precautions,
        next_step,
        _build_uncertainty_note("alternative_treatment", context, entities),
        ["diagnosis", "recommendation"],
    )


def answer_monitoring_guidance(context: Dict[str, Any], entities: Dict[str, Any]) -> Dict[str, Any]:
    diagnosis = _get_diagnosis_info(context)

    direct = (
        "After diagnosis or treatment, the farmer should monitor whether the same visible issue expands, stabilizes, or starts improving."
    )

    reasoning = (
        f"For this case, the current issue is {safe_str(diagnosis.get('finalPrediction'))}, so the most useful monitoring signs are the spread pattern, visible symptom progression, and general crop condition."
    )

    precautions = (
        "Monitoring should compare several plants, not just one leaf or one isolated area."
    )

    next_step = (
        "The system should advise checking again soon if spread continues or if no visible improvement appears."
    )

    return _format_answer(
        "monitoring_guidance",
        direct,
        reasoning,
        precautions,
        next_step,
        _build_uncertainty_note("monitoring_guidance", context, entities),
        ["diagnosis", "recommendation"],
    )


def answer_yield_risk(context: Dict[str, Any], entities: Dict[str, Any]) -> Dict[str, Any]:
    diagnosis = _get_diagnosis_info(context)
    growth_stage = _get_growth_stage(context)
    severity = safe_str(diagnosis.get("severity"))

    direct = (
        "Yes, the issue can affect yield or production if it remains active, spreads, or continues during an important crop stage."
    )

    reasoning = (
        f"In this case, the growth stage is {growth_stage} and the severity is {severity}, so the likely impact depends on how long the issue remains active and how much of the crop it affects."
    )

    precautions = (
        "The chatbot should avoid exact yield-loss numbers unless you later connect validated agronomic models for that purpose."
    )

    next_step = (
        "A practical answer is to explain that early control and close monitoring can reduce the chance of larger production impact."
    )

    return _format_answer(
        "yield_risk",
        direct,
        reasoning,
        precautions,
        next_step,
        _build_uncertainty_note("yield_risk", context, entities),
        ["diagnosis", "plotContext.growthStage", "farmerAnswers"],
    )


def answer_general_followup(context: Dict[str, Any], entities: Dict[str, Any]) -> Dict[str, Any]:
    diagnosis = _get_diagnosis_info(context)

    direct = (
        "That follow-up question can be answered in a case-based way, but the answer should stay tied to the current diagnosis and field context."
    )

    reasoning = (
        f"The current case is based on diagnosis type '{diagnosis.get('diagnosisType', 'unknown')}', suspected class '{diagnosis.get('finalPrediction', 'unknown')}', and severity '{diagnosis.get('severity', 'unknown')}'."
    )

    precautions = (
        "To answer more precisely, the chatbot should identify whether your question is about timing, side effects, alternatives, weather, fertilizer, product suitability, monitoring, or diagnosis confidence."
    )

    next_step = (
        "Try asking in one of these forms: Why this diagnosis? Why this treatment? What if I wait? Can fertilizer solve this? Can this product help? What should I monitor?"
    )

    return _format_answer(
        "general_followup",
        direct,
        reasoning,
        precautions,
        next_step,
        _build_uncertainty_note("general_followup", context, entities),
        ["diagnosis", "recommendation", "plotContext"],
    )


def answer_unknown(context: Dict[str, Any], entities: Dict[str, Any]) -> Dict[str, Any]:
    direct = (
        "I can answer follow-up questions about the current diagnosis, confidence, likely causes, recommendation, timing, precautions, alternatives, weather, irrigation, fertilizer, product suitability, monitoring, or likely impact."
    )

    reasoning = (
        "This advisory layer is meant to stay grounded in the current case rather than act like an unrestricted general chatbot."
    )

    precautions = (
        "If the question is too broad or unclear, the answer should stay cautious."
    )

    next_step = (
        "Try asking something like: Why this diagnosis? How certain are you? What causes this disease? What if I wait 3 days? Can fertilizer solve this? Can this product help? What should I monitor?"
    )

    return _format_answer(
        "unknown",
        direct,
        reasoning,
        precautions,
        next_step,
        "",
        ["diagnosis", "recommendation"],
    )


def answer_followup_question(
    user_question: str,
    advisory_context: Dict[str, Any],
    pesticide_catalog_path: str = "mock_data/pesticide_catalog.json",
    response_language: str = "english",
) -> Dict[str, Any]:
    language_pack = normalize_farmer_question(user_question)
    normalized_question = language_pack["normalized_text"]

    catalog = load_pesticide_catalog(pesticide_catalog_path)

    intent = classify_advisory_intent(normalized_question)
    entities = extract_entities(normalized_question, catalog=catalog)
    entities["raw_text"] = user_question

    responders = {
        "why_this_diagnosis": answer_why_this_diagnosis,
        "why_not_other_diagnosis": answer_why_not_other_diagnosis,
        "diagnosis_confidence": answer_diagnosis_confidence,
        "disease_cause": answer_disease_cause,
        "why_this_treatment": answer_why_this_treatment,

        "what_if_delay": answer_what_if_delay,
        "what_if_no_action": answer_what_if_no_action,
        "urgency_guidance": answer_urgency_guidance,

        "application_method": answer_application_method,
        "treatment_duration": answer_treatment_duration,

        "side_effects": answer_side_effects,
        "safety_precautions": answer_safety_precautions,

        "product_category_identification": answer_product_category_identification,
        "product_suitability": answer_product_suitability,

        "fertilizer_guidance": answer_fertilizer_guidance,
        "fertilizer_vs_pesticide": answer_fertilizer_vs_pesticide,

        "weather_impact": answer_weather_impact,
        "irrigation_impact": answer_irrigation_impact,

        "alternative_treatment": answer_alternative_treatment,
        "monitoring_guidance": answer_monitoring_guidance,
        "yield_risk": answer_yield_risk,

        "general_followup": answer_general_followup,
        "unknown": answer_unknown,
    }

    responder = responders.get(intent, answer_unknown)
    result = responder(advisory_context, entities)
    result["answer"] = format_answer_by_language(
    answer=result["answer"],
    intent=result.get("intent", intent),
    language=response_language,
)

    result["user_question"] = user_question
    result["normalized_question"] = normalized_question
    result["intent"] = intent
    result["language_features"] = language_pack["language_features"]
    result["normalization_steps"] = language_pack["normalization_steps"]
    result["entities"] = entities

    return result
# Add this responder
def answer_general_recommendation(context: Dict[str, Any], entities: Dict[str, Any]) -> Dict[str, Any]:
    diagnosis = _get_diagnosis_info(context)
    recommendation = _get_recommendation_info(context)

    final_pred = safe_str(diagnosis.get("finalPrediction"))
    severity = safe_str(diagnosis.get("severity"))

    actions = recommendation.get("actions", [])
    treatment = recommendation.get("treatment", [])
    warnings = recommendation.get("warnings", [])

    direct = (
        f"For the current case, the best next step is to follow the generated recommendation for {final_pred} "
        f"while considering the current severity level: {severity}."
    )

    reasoning_parts = []

    if actions:
        reasoning_parts.append("Main actions: " + "; ".join(str(a) for a in actions[:3]))

    if treatment:
        reasoning_parts.append("Treatment guidance: " + "; ".join(str(t) for t in treatment[:3]))

    reasoning = " ".join(reasoning_parts)

    precautions = (
        "Do not treat aggressively unless the field signs continue to support the diagnosis and the problem is active or spreading."
    )

    next_step = (
        "Monitor the affected plants, compare lower and upper canopy symptoms, and follow local approved treatment instructions if intervention is needed."
    )

    if warnings:
        next_step += " Warning: " + "; ".join(str(w) for w in warnings[:2])

    return _format_answer(
        "general_recommendation",
        direct,
        reasoning,
        precautions,
        next_step,
        _build_uncertainty_note("general_recommendation", context, entities),
        ["diagnosis", "recommendation"],
    )
