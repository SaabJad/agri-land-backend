from typing import Dict, List, Any, Optional, Tuple

from core.differential_questions import TOP2_DIFFERENTIAL_QUESTIONS


def should_use_top2_differential(
    top3: List[Dict[str, Any]],
    gap_threshold: float = 0.15,
    min_second_confidence: float = 0.20
) -> bool:
    """
    Use differential questioning only when:
    - there are at least 2 predictions
    - top-2 is reasonably plausible
    - gap between top-1 and top-2 is small enough
    """
    if len(top3) < 2:
        return False

    c1 = float(top3[0]["confidence"])
    c2 = float(top3[1]["confidence"])

    if c2 < min_second_confidence:
        return False

    if abs(c1 - c2) <= gap_threshold:
        return True

    return False


def get_top2_classes(top3: List[Dict[str, Any]]) -> Optional[Tuple[str, str]]:
    if len(top3) < 2:
        return None
    return top3[0]["class"], top3[1]["class"]


def initialize_top2_scores(top3: List[Dict[str, Any]]) -> Dict[str, float]:
    scores = {}
    if len(top3) >= 1:
        scores[top3[0]["class"]] = float(top3[0]["confidence"])
    if len(top3) >= 2:
        scores[top3[1]["class"]] = float(top3[1]["confidence"])
    return scores


def get_top2_differential_questions(
    diagnosis_type: str,
    class_a: str,
    class_b: str
) -> List[Dict[str, Any]]:
    bank = TOP2_DIFFERENTIAL_QUESTIONS.get(diagnosis_type, {})

    # direct order
    if (class_a, class_b) in bank:
        return bank[(class_a, class_b)]

    # reverse order
    if (class_b, class_a) in bank:
        return bank[(class_b, class_a)]

    return []


def apply_top2_effects(
    candidate_scores: Dict[str, float],
    question: Dict[str, Any],
    normalized_answer: str
) -> Dict[str, float]:
    effects = question.get("effects", {})
    answer_effects = effects.get(normalized_answer, {})

    for cls, delta in answer_effects.items():
        if cls in candidate_scores:
            candidate_scores[cls] += delta

    return candidate_scores


def get_top2_winner(candidate_scores: Dict[str, float], fallback_prediction: str) -> str:
    if not candidate_scores:
        return fallback_prediction

    ranked = sorted(candidate_scores.items(), key=lambda x: x[1], reverse=True)
    return ranked[0][0]


def get_top2_final_confidence(candidate_scores: Dict[str, float], fallback_confidence: float) -> float:
    if not candidate_scores:
        return fallback_confidence

    best = max(candidate_scores.values())
    best = max(0.0, min(0.99, best))
    return best


def rank_top2(candidate_scores: Dict[str, float]) -> List[str]:
    ranked = sorted(candidate_scores.items(), key=lambda x: x[1], reverse=True)
    return [cls for cls, _ in ranked]