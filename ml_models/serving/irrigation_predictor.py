# """
# ML Model Serving — Irrigation Predictor
# =========================================
# Loads trained XGBoost models from disk and provides fast inference.

# Singleton usage:
#     from ml_models.serving.irrigation_predictor import get_irrigation_predictor
#     predictor = get_irrigation_predictor()
#     result    = predictor.predict(plot_data)
# """

# import os
# import json
# import logging
# from typing import Dict, List, Optional

# import numpy as np
# import joblib

# logger = logging.getLogger(__name__)


# class IrrigationPredictor:
#     """
#     High-level wrapper around the trained XGBoost irrigation models.

#     Provides:
#       - predict()           → main inference method
#       - _prepare_features() → mirrors training feature engineering
#       - _generate_reasoning() → human-readable explanation strings
#       - _fallback_prediction() → rule-based fallback when model unavailable
#     """

#     # ── Valid categorical values (mirrors training) ───────────────
#     VALID_CROP_TYPES    = {"tomato", "wheat", "corn", "rice"}
#     VALID_GROWTH_STAGES = {"seedling", "vegetative", "flowering", "fruiting"}
#     VALID_SOIL_TYPES    = {"loam", "clay", "sandy", "silt"}

#     def __init__(self, model_dir: str = "ml_models/saved_models"):
#         self.model_dir   = model_dir
#         self.classifier  = None
#         self.regressor   = None
#         self.scaler      = None
#         self.encoders    = None
#         self.metadata: Dict = {}
#         self._loaded     = False
#         self._load_models()

#     # ─────────────────────────────────────────────────────────────────
#     # Model loading
#     # ─────────────────────────────────────────────────────────────────

#     def _load_models(self) -> None:
#         """Load persisted models from disk."""
#         base = os.path.join(self.model_dir, "irrigation")
#         try:
#             self.classifier = joblib.load(f"{base}_classifier.pkl")
#             self.regressor  = joblib.load(f"{base}_regressor.pkl")
#             self.scaler     = joblib.load(f"{base}_scaler.pkl")
#             self.encoders   = joblib.load(f"{base}_encoders.pkl")

#             with open(f"{base}_metadata.json") as f:
#                 self.metadata = json.load(f)

#             self._loaded = True
#             logger.info("✓ Irrigation models loaded (version %s)", self.metadata.get("version"))
#         except FileNotFoundError:
#             logger.warning(
#                 "Irrigation models not found at '%s'. "
#                 "Using rule-based fallback. "
#                 "Train with: python ml_models/training/scripts/train_irrigation.py",
#                 self.model_dir,
#             )

#     @property
#     def is_loaded(self) -> bool:
#         return self._loaded

#     # ─────────────────────────────────────────────────────────────────
#     # Public API
#     # ─────────────────────────────────────────────────────────────────

#     def predict(self, plot_data: Dict) -> Dict:
#         """
#         Predict irrigation need and recommended duration.

#         Args:
#             plot_data: {
#                 "soil_moisture_pct":    float   (e.g. 35.0),
#                 "days_since_irrigation": int    (e.g. 5),
#                 "temperature_celsius":  float   (e.g. 32.0),
#                 "humidity_pct":         float   (e.g. 38.0),
#                 "precipitation_3d_mm":  float   (e.g. 0.0),
#                 "crop_type":            str     ("tomato"|"wheat"|"corn"|"rice"),
#                 "growth_stage":         str     ("seedling"|"vegetative"|"flowering"|"fruiting"),
#                 "soil_type":            str     ("loam"|"clay"|"sandy"|"silt"),
#             }

#         Returns:
#             {
#                 "needs_irrigation":          bool,
#                 "probability":               float  (0–1),
#                 "recommended_duration_min":  int,
#                 "confidence":                str    ("high"|"medium"|"low"),
#                 "reasoning":                 List[str],
#                 "model_used":                str    ("ml"|"rule_fallback"),
#             }
#         """
#         if not self._loaded:
#             return self._fallback_prediction(plot_data)

#         self._validate_input(plot_data)

#         X                = self._prepare_features(plot_data)
#         needs_irrigation = bool(self.classifier.predict(X)[0])
#         probability      = float(self.classifier.predict_proba(X)[0, 1])

#         duration = 0
#         if needs_irrigation:
#             raw_duration = float(self.regressor.predict(X)[0])
#             duration     = max(0, min(int(round(raw_duration)), 120))

#         return {
#             "needs_irrigation":         needs_irrigation,
#             "probability":              round(probability, 3),
#             "recommended_duration_min": duration,
#             "confidence":               self._get_confidence(probability),
#             "reasoning":                self._generate_reasoning(plot_data, needs_irrigation, probability),
#             "model_used":               "ml",
#         }

#     # ─────────────────────────────────────────────────────────────────
#     # Internal helpers
#     # ─────────────────────────────────────────────────────────────────

#     def _validate_input(self, data: Dict) -> None:
#         """Raise ValueError for unseen categorical values."""
#         if data.get("crop_type") not in self.VALID_CROP_TYPES:
#             raise ValueError(
#                 f"Invalid crop_type '{data.get('crop_type')}'. "
#                 f"Valid: {self.VALID_CROP_TYPES}"
#             )
#         if data.get("growth_stage") not in self.VALID_GROWTH_STAGES:
#             raise ValueError(
#                 f"Invalid growth_stage '{data.get('growth_stage')}'. "
#                 f"Valid: {self.VALID_GROWTH_STAGES}"
#             )
#         if data.get("soil_type") not in self.VALID_SOIL_TYPES:
#             raise ValueError(
#                 f"Invalid soil_type '{data.get('soil_type')}'. "
#                 f"Valid: {self.VALID_SOIL_TYPES}"
#             )

#     def _prepare_features(self, data: Dict) -> np.ndarray:
#         """Mirror the feature engineering performed during training."""
#         crop_enc  = self.encoders["crop_type"].transform([data["crop_type"]])[0]
#         stage_enc = self.encoders["growth_stage"].transform([data["growth_stage"]])[0]
#         soil_enc  = self.encoders["soil_type"].transform([data["soil_type"]])[0]

#         moisture  = data["soil_moisture_pct"]
#         temp      = data["temperature_celsius"]
#         humidity  = data["humidity_pct"]
#         days      = data["days_since_irrigation"]
#         precip    = data["precipitation_3d_mm"]

#         moisture_temp     = moisture * temp
#         moisture_deficit  = max(60.0 - moisture, 0.0)
#         days_moisture_ratio = days / (moisture + 1.0)
#         is_hot_dry        = int(temp > 30 and humidity < 40)

#         features = np.array([[
#             moisture, days, temp, humidity, precip,
#             crop_enc, stage_enc, soil_enc,
#             moisture_temp, moisture_deficit, days_moisture_ratio, is_hot_dry,
#         ]])

#         return self.scaler.transform(features)

#     def _get_confidence(self, probability: float) -> str:
#         if probability > 0.85 or probability < 0.15:
#             return "high"
#         if probability > 0.65 or probability < 0.35:
#             return "medium"
#         return "low"

#     def _generate_reasoning(
#         self, data: Dict, needs_irrigation: bool, prob: float
#     ) -> List[str]:
#         """Generate human-readable explanation strings."""
#         reasons   = []
#         moisture  = data["soil_moisture_pct"]
#         temp      = data["temperature_celsius"]
#         humidity  = data["humidity_pct"]
#         days      = data["days_since_irrigation"]
#         precip    = data["precipitation_3d_mm"]

#         if needs_irrigation:
#             if moisture < 20:
#                 reasons.append(f"🚨 Critical: Soil moisture very low ({moisture:.0f}%)")
#             elif moisture < 35:
#                 reasons.append(f"⚠️  Low soil moisture ({moisture:.0f}%)")

#             if temp > 30 and humidity < 40:
#                 reasons.append(f"🌡️  Hot and dry conditions ({temp:.0f}°C, {humidity:.0f}% humidity)")

#             if days > 7:
#                 reasons.append(f"📅 Extended dry period ({days} days since last irrigation)")

#             reasons.append(f"🤖 Model confidence: {prob:.0%}")
#         else:
#             if moisture > 70:
#                 reasons.append(f"💧 Soil moisture adequate ({moisture:.0f}%)")

#             if precip > 20:
#                 reasons.append(f"🌧️  Recent rainfall ({precip:.0f} mm in last 3 days)")

#             if temp < 25:
#                 reasons.append(f"🌤️  Moderate temperature ({temp:.0f}°C)")

#             reasons.append(f"✅ No irrigation needed (confidence: {(1 - prob):.0%})")

#         return reasons

#     def _fallback_prediction(self, data: Dict) -> Dict:
#         """Rule-based fallback when ML model is not loaded."""
#         moisture = data.get("soil_moisture_pct", 50)
#         temp     = data.get("temperature_celsius", 25)
#         humidity = data.get("humidity_pct", 60)
#         days     = data.get("days_since_irrigation", 0)
#         precip   = data.get("precipitation_3d_mm", 0)

#         needs    = False
#         duration = 0
#         reasons  = ["⚙️  Using rule-based fallback (ML model not loaded)"]

#         if precip > 20:
#             reasons.append(f"🌧️  Recent rain ({precip:.0f} mm) — irrigation skipped")
#         elif moisture < 20:
#             needs, duration = True, 60
#             reasons.append(f"🚨 Critical: Moisture {moisture:.0f}% < 20%")
#         elif moisture < 35 and temp > 30 and humidity < 40:
#             needs, duration = True, 45
#             reasons.append("⚠️  Low moisture + hot/dry conditions")
#         elif moisture < 40 and days > 7:
#             needs, duration = True, 30
#             reasons.append(f"📅 Extended dry period ({days} days)")

#         if precip > 20:
#             needs, duration = False, 0

#         return {
#             "needs_irrigation":         needs,
#             "probability":              0.7 if needs else 0.3,
#             "recommended_duration_min": duration,
#             "confidence":               "medium",
#             "reasoning":                reasons,
#             "model_used":               "rule_fallback",
#         }


# # ─────────────────────────────────────────────────────────────────────────────
# # Singleton accessor
# # ─────────────────────────────────────────────────────────────────────────────

# _instance: Optional[IrrigationPredictor] = None


# def get_irrigation_predictor() -> IrrigationPredictor:
#     """Return a cached singleton IrrigationPredictor."""
#     global _instance
#     if _instance is None:
#         _instance = IrrigationPredictor()
#     return _instance
