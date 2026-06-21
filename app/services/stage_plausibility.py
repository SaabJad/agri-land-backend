"""
Agronomic guardrail for the diagnosis pipeline: cross-checks a classifier prediction against
what's actually possible at the plot's current growth stage. A foliar disease like Blight can't
appear during Germination — there's no leaf tissue yet for it to affect. These rules are
deliberately coarse (Germination/Emergence restricted, everything from Early Vegetative onward
unrestricted) — a defensible agronomic default, not a calibrated model, same spirit as the
What-If heuristic constants on the Unity side.

Symptom classes: ml_models/agri_ai_system/outputs/run_v2_more_epochs/class_names.json
Insect classes: ml_models/agri_ai_system/outputs/insect_classifier_v3/class_names.json
"""

from __future__ import annotations

from typing import Any, Dict, Optional

# Germination/Emergence: minimal leaf area, so foliar diseases and nutrient deficiencies
# (which take time to visually manifest) aren't yet plausible. Soil/seedling-stage pests can
# still be present from Germination onward.
SYMPTOM_STAGE_RULES: Dict[str, set] = {
    "GERMINATION": {"Healthy"},
    "EMERGENCE": {"Healthy", "Leaf_Beetle", "yellow_striped_flea_beetle", "sticky_insect"},
    # Early Vegetative onward: full leaf canopy developing — all 12 classes plausible
    # (omitted from this dict entirely, meaning "unrestricted").
}

INSECT_STAGE_RULES: Dict[str, set] = {
    "GERMINATION": {"ants", "slug", "snail", "mole cricket", "weevil"},
    "EMERGENCE": {"ants", "slug", "snail", "mole cricket", "weevil", "aphids", "leaf beetle"},
    # Early Vegetative onward: all 14 classes plausible (unrestricted).
}


def apply_stage_plausibility(ml_result: Dict[str, Any], stage_code: Optional[str]) -> Dict[str, Any]:
    """
    If the classifier's top prediction isn't plausible at the plot's current growth stage,
    re-ranks to the highest-confidence top3 candidate that is plausible. If nothing in top3
    is plausible either, downgrades the result to "need_closer_image" with an explanation
    rather than presenting a diagnosis that doesn't agronomically make sense.
    """
    if ml_result.get("status") != "success":
        return ml_result

    rules = SYMPTOM_STAGE_RULES if ml_result.get("type") == "symptom" else INSECT_STAGE_RULES
    plausible = rules.get((stage_code or "").upper())
    if plausible is None:
        return ml_result  # unrestricted stage, or unknown/missing stage code — don't block

    label = ml_result.get("label")
    if label in plausible:
        return ml_result

    for candidate in ml_result.get("top3", []):
        candidate_class = candidate.get("class")
        if candidate_class in plausible:
            reranked = dict(ml_result)
            reranked["label"] = candidate_class
            reranked["confidence"] = candidate.get("confidence", ml_result.get("confidence", 0.0))
            note = ml_result.get("note", "")
            reranked["note"] = (
                f"{note} Re-ranked from '{label}' to '{candidate_class}' — the top prediction "
                f"isn't plausible at the {stage_code} growth stage."
            ).strip()
            return reranked

    downgraded = dict(ml_result)
    downgraded["status"] = "need_closer_image"
    downgraded["message"] = (
        f"Predicted '{label}' doesn't match what's possible at the current {stage_code} "
        "growth stage. Please upload a clearer or more representative image."
    )
    return downgraded
