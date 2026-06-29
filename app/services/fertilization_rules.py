"""
Pure rule-based fertilization/nitrogen schedule - no I/O, same shape as irrigation_rules.py.

No trained fertilization model exists (none was ever planned for this version), and there was
previously no computed nitrogen recommendation at all - only the farmer-reported nitrogenLevel
input field, displayed verbatim with no actual recommendation derived from it. The stage-keyed
sensitivity table below intentionally matches the one Unity's WhatIfStressHeuristic.cs already
uses client-side for its own fertilization what-if preview, so "how urgently does this plot need
nitrogen" reads the same whether asked through the chatbot or previewed in the What-If tab.
"""

from __future__ import annotations

from typing import Optional

STAGE_NITROGEN_SENSITIVITY = {
    "GERMINATION": 0.2, "EMERGENCE": 0.3,
    "EARLY_VEGETATIVE": 0.9, "LATE_VEGETATIVE": 0.9,
    "TASSELING": 0.6, "GRAIN_FILLING": 0.5, "MATURITY": 0.2,
}

NITROGEN_LEVEL_DEFICIT = {"low": 0.7, "medium": 0.35, "high": 0.05}


def compute_fertilization_schedule(
    nitrogen_level: Optional[str],
    growth_stage_code: Optional[str],
) -> dict:
    level = (nitrogen_level or "medium").strip().lower()
    deficit = NITROGEN_LEVEL_DEFICIT.get(level, 0.35)
    sensitivity = STAGE_NITROGEN_SENSITIVITY.get(growth_stage_code, 0.5)
    urgency_score = deficit * sensitivity

    if urgency_score >= 0.5:
        return {
            "needsFertilization": True,
            "urgency": "high",
            "recommendedAction": "Side-dress nitrogen within the next few days",
            "reason": f"{level.capitalize()} nitrogen level during a high nitrogen-demand growth stage ({growth_stage_code})",
        }
    if urgency_score >= 0.25:
        return {
            "needsFertilization": True,
            "urgency": "medium",
            "recommendedAction": "Plan a nitrogen application within 1-2 weeks",
            "reason": f"{level.capitalize()} nitrogen level with moderate demand at this stage ({growth_stage_code})",
        }
    return {
        "needsFertilization": False,
        "urgency": "low",
        "recommendedAction": None,
        "reason": f"Nitrogen level ({level}) is adequate for the current growth stage ({growth_stage_code})",
    }
