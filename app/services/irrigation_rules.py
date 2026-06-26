"""
Pure rule-based irrigation schedule - no I/O, same style as agronomy_features.py.

No trained irrigation model exists or is needed here: ml_models/serving/irrigation_predictor.py
is fully commented out and its referenced model files don't exist on disk. This reuses the
thresholds already designed in that dormant file's rule-based fallback (soil-moisture cutoffs,
dry-period cutoff, rainfall-skip) rather than inventing new numbers.
"""

from __future__ import annotations

from typing import Optional

# Stages with the highest real water demand for maize - matches to_stage_code() output in
# growth_stage_predictor.py.
PEAK_WATER_DEMAND_STAGES = {"TASSELING", "GRAIN_FILLING"}


def compute_irrigation_schedule(
    soil_moisture_pct: float,
    recent_rainfall_mm: float,
    growth_stage_code: Optional[str],
    days_since_last_irrigation: Optional[int],
) -> dict:
    if recent_rainfall_mm > 20:
        return {
            "needsIrrigation": False,
            "urgency": "low",
            "recommendedMm": 0,
            "reason": "Recent rainfall was sufficient",
            "nextCheckInDays": 3,
        }

    if soil_moisture_pct < 20:
        return {
            "needsIrrigation": True,
            "urgency": "high",
            "recommendedMm": 25,
            "reason": "Critically low soil moisture",
            "nextCheckInDays": 0,
        }

    if soil_moisture_pct < 35 and growth_stage_code in PEAK_WATER_DEMAND_STAGES:
        return {
            "needsIrrigation": True,
            "urgency": "high",
            "recommendedMm": 25,
            "reason": "Low moisture during a peak water-demand growth stage",
            "nextCheckInDays": 0,
        }

    if soil_moisture_pct < 40 and (days_since_last_irrigation is None or days_since_last_irrigation > 7):
        return {
            "needsIrrigation": True,
            "urgency": "medium",
            "recommendedMm": 15,
            "reason": "Extended dry period without irrigation",
            "nextCheckInDays": 1,
        }

    return {
        "needsIrrigation": False,
        "urgency": "low",
        "recommendedMm": 0,
        "reason": "Soil moisture is currently adequate",
        "nextCheckInDays": 2,
    }
