"""
ML Model Serving — Growth Stage Predictor
==========================================
Loads the trained RandomForest growth-stage classifier (rf_v4.pkl) and predicts which of the
7 maize growth stages a plot is in from 9 numeric features.

Singleton usage:
    from ml_models.serving.growth_stage_predictor import get_growth_stage_predictor
    predictor = get_growth_stage_predictor()
    result    = predictor.predict(features)
"""

import logging
from pathlib import Path
from typing import Any, Dict

import joblib
import pandas as pd

logger = logging.getLogger(__name__)


FEATURE_COLUMNS = [
    "Temperature", "Humidity", "Soil_Moisture", "Rainfall",
    "Solar_Radiation", "GDD", "Plant_Height", "NDVI", "LAI",
]

STAGE_NAMES = {
    0: "Germination",
    1: "Emergence",
    2: "Early Vegetative",
    3: "Late Vegetative",
    4: "Tasseling",
    5: "Grain Filling",
    6: "Maturity",
}

# Coarse cumulative-GDD thresholds for the rule-based fallback (maize, base temp 10C) — a rough
# monotonic ramp, not calibrated to this model's actual training data (no dataset was delivered).
FALLBACK_GDD_THRESHOLDS = [
    (50, "Germination"),
    (150, "Emergence"),
    (400, "Early Vegetative"),
    (800, "Late Vegetative"),
    (1200, "Tasseling"),
    (1600, "Grain Filling"),
]  # above the last threshold -> "Maturity"


def to_stage_code(stage_name: str) -> str:
    return stage_name.strip().upper().replace(" ", "_")


class GrowthStagePredictor:
    def __init__(self, model_dir: Path = None):
        self.model_dir = model_dir or Path(__file__).resolve().parents[1] / "saved_models"
        self.model = None
        self._loaded = False
        self._load_model()

    def _load_model(self) -> None:
        model_path = self.model_dir / "rf_v4.pkl"
        try:
            self.model = joblib.load(model_path)
            self._loaded = True
            logger.info("Growth-stage model loaded from %s", model_path)
        except Exception as exc:
            logger.warning("Growth-stage model not loaded (%s) — using rule-based fallback.", exc)
            self._loaded = False

    @property
    def is_loaded(self) -> bool:
        return self._loaded

    def predict(self, features: Dict[str, float]) -> Dict[str, Any]:
        if not self._loaded:
            return self._fallback_prediction(features)

        try:
            row = pd.DataFrame([[features[col] for col in FEATURE_COLUMNS]], columns=FEATURE_COLUMNS)
            stage_idx = int(self.model.predict(row)[0])

            confidence = 1.0
            if hasattr(self.model, "predict_proba"):
                proba = self.model.predict_proba(row)[0]
                confidence = float(proba[stage_idx])

            stage_name = STAGE_NAMES.get(stage_idx, "Unknown")
            return {
                "stage": stage_name,
                "stageCode": to_stage_code(stage_name),
                "confidence": round(confidence, 3),
                "model_used": "ml",
            }
        except Exception as exc:
            logger.warning("Growth-stage inference failed (%s) — using rule-based fallback.", exc)
            return self._fallback_prediction(features)

    def _fallback_prediction(self, features: Dict[str, float]) -> Dict[str, Any]:
        cumulative_gdd = features.get("GDD", 0.0)
        stage_name = "Maturity"
        for threshold, name in FALLBACK_GDD_THRESHOLDS:
            if cumulative_gdd <= threshold:
                stage_name = name
                break

        return {
            "stage": stage_name,
            "stageCode": to_stage_code(stage_name),
            "confidence": 0.3,
            "model_used": "rule_fallback",
        }


_predictor = None


def get_growth_stage_predictor() -> GrowthStagePredictor:
    global _predictor
    if _predictor is None:
        _predictor = GrowthStagePredictor()
    return _predictor
