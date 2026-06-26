from typing import Any, Dict


def refine_confidence(
    prediction: str,
    diagnosis_type: str,
    initial_confidence: float,
    answers: Dict[str, Any]
) -> float:
    score = initial_confidence

    if diagnosis_type == "symptom":
        if prediction == "Common_Rust":
            if answers.get("rust_pustules") == "yes":
                score += 0.10
            if answers.get("lower_leaves_first") == "older_or_lower_leaves":
                score += 0.05
            if answers.get("rust_pustules") == "no":
                score -= 0.10

        elif prediction == "Gray_Leaf_Spot":
            if answers.get("rectangular_spots") == "yes":
                score += 0.12
            if answers.get("lower_canopy") == "yes":
                score += 0.05
            if answers.get("rectangular_spots") == "no":
                score -= 0.08

        elif prediction == "Northern_Leaf_Blight":
            if answers.get("long_lesions") == "yes":
                score += 0.12
            if answers.get("humid_weather") == "yes":
                score += 0.05
            if answers.get("long_lesions") == "no":
                score -= 0.12

        elif prediction == "Blight":
            if answers.get("blighted_areas") == "yes":
                score += 0.10

        elif prediction == "Mold":
            if answers.get("mold_visible") == "yes":
                score += 0.12

        elif prediction == "Phosphorus_Deficiency":
            if answers.get("purple_leaves") == "yes":
                score += 0.12
            if answers.get("field_pattern") == "yes":
                score += 0.06
            if answers.get("purple_leaves") == "no":
                score -= 0.08

        elif prediction == "Potassium_Deficiency":
            if answers.get("leaf_edge_burn") == "yes":
                score += 0.12
            if answers.get("older_leaves_more") == "yes":
                score += 0.05
            if answers.get("leaf_edge_burn") == "no":
                score -= 0.08

        elif prediction == "Healthy":
            if answers.get("visible_damage") == "yes":
                score -= 0.20
            elif answers.get("visible_damage") == "no":
                score += 0.05

    elif diagnosis_type == "insect":
        if answers.get("insect_seen") == "yes":
            score += 0.08

        if prediction == "grasshoper":
            if answers.get("chewing_damage") == "yes":
                score += 0.10
            if answers.get("irregular_leaf_loss") == "yes":
                score += 0.08

        elif prediction == "leaf beetle":
            if answers.get("chewing_damage") == "yes":
                score += 0.10
            if answers.get("visible_leaf_feeding") == "yes":
                score += 0.08

        elif prediction == "weevil":
            if answers.get("chewing_damage") == "yes":
                score += 0.10
            if answers.get("feeding_not_discoloration") == "yes":
                score += 0.08

        elif prediction == "earwig":
            if answers.get("chewing_damage") == "yes":
                score += 0.08

        elif prediction == "aphids":
            if answers.get("colonies_present") == "yes":
                score += 0.10
            if answers.get("sticky_honeydew") == "yes":
                score += 0.08
            if answers.get("curling_yellowing") == "yes":
                score += 0.06

        elif prediction == "ants":
            if answers.get("ant_activity") == "yes":
                score += 0.08
            if answers.get("associated_insects") == "yes":
                score += 0.04

        elif prediction == "red spider":
            if answers.get("leaf_speckling") == "yes":
                score += 0.10
            if answers.get("fine_webbing") == "yes":
                score += 0.12
            if answers.get("leaf_bronzing_drying") == "yes":
                score += 0.06

        elif prediction == "fall armyworm":
            if answers.get("whorl_damage") == "yes":
                score += 0.12
            if answers.get("frass_present") == "yes":
                score += 0.10
            if answers.get("active_larval_feeding") == "yes":
                score += 0.06

        elif prediction == "corn worm":
            if answers.get("ear_damage") == "yes":
                score += 0.12
            if answers.get("frass_present") == "yes":
                score += 0.06

        elif prediction == "stem borrer":
            if answers.get("stem_tunneling") == "yes":
                score += 0.15
            if answers.get("dead_heart_or_internal_damage") == "yes":
                score += 0.08

        elif prediction == "catterpillar":
            if answers.get("chewing_damage") == "yes":
                score += 0.10
            if answers.get("active_larval_feeding") == "yes":
                score += 0.08

        elif prediction == "slug":
            if answers.get("slime_trails") == "yes":
                score += 0.12
            if answers.get("moist_irregular_damage") == "yes":
                score += 0.06

        elif prediction == "snail":
            if answers.get("shell_seen") == "yes":
                score += 0.12
            if answers.get("slime_trails") == "yes":
                score += 0.06

    # Shared modifiers
    if answers.get("previous_treatment") == "yes" and answers.get("treatment_effect") == "no":
        score += 0.03

    if answers.get("spread_rate") == "yes":
        score += 0.03

    return max(0.0, min(0.99, score))


def estimate_severity(answers: Dict[str, Any]) -> str:
    score = 0

    if answers.get("affected_area") == "all":
        score += 2
    elif answers.get("affected_area") == "some":
        score += 1

    if answers.get("spread_rate") == "yes":
        score += 2

    if answers.get("damage_severity") == "high":
        score += 2
    elif answers.get("damage_severity") == "moderate":
        score += 1

    if score >= 5:
        return "high"
    if score >= 3:
        return "moderate"
    return "low"


def final_assessment_label(confidence: float) -> str:
    if confidence >= 0.85:
        return "high-confidence"
    if confidence >= 0.65:
        return "moderate-confidence"
    return "low-confidence"