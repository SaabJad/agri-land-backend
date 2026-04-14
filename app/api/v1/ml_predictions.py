# """
# ML Predictions API  —  /api/v1/ml/
# Endpoints:
#   POST /ml/predict/irrigation   → needs irrigation + duration + reasoning
#   GET  /ml/status               → model availability info
# """

# from fastapi import APIRouter, HTTPException
# from pydantic import BaseModel, Field
# from typing import List, Literal, Optional

# from ml_models.serving.irrigation_predictor import get_irrigation_predictor

# router = APIRouter(prefix="/ml", tags=["ML Predictions"])


# # Request / Response schemas


# class IrrigationRequest(BaseModel):
#     """Input features for irrigation prediction."""

#     soil_moisture_pct: float = Field(
#         ..., ge=0, le=100, description="Current soil moisture percentage (0–100)"
#     )
#     days_since_irrigation: int = Field(
#         ..., ge=0, le=60, description="Days elapsed since last irrigation event"
#     )
#     temperature_celsius: float = Field(
#         ..., ge=-10, le=55, description="Current air temperature in °C"
#     )
#     humidity_pct: float = Field(
#         ..., ge=0, le=100, description="Relative humidity percentage (0–100)"
#     )
#     precipitation_3d_mm: float = Field(
#         ..., ge=0, description="Total rainfall in last 3 days (mm)"
#     )
#     crop_type: Literal["tomato", "wheat", "corn", "rice"] = Field(
#         ..., description="Type of crop grown on this plot"
#     )
#     growth_stage: Literal["seedling", "vegetative", "flowering", "fruiting"] = Field(
#         ..., description="Current crop growth stage"
#     )
#     soil_type: Literal["loam", "clay", "sandy", "silt"] = Field(
#         ..., description="Soil classification of this plot"
#     )

#     class Config:
#         json_schema_extra = {
#             "example": {
#                 "soil_moisture_pct": 28.0,
#                 "days_since_irrigation": 6,
#                 "temperature_celsius": 34.0,
#                 "humidity_pct": 35.0,
#                 "precipitation_3d_mm": 0.5,
#                 "crop_type": "tomato",
#                 "growth_stage": "flowering",
#                 "soil_type": "loam",
#             }
#         }


# class IrrigationResponse(BaseModel):
#     """Irrigation prediction result with explainability."""

#     needs_irrigation: bool = Field(..., description="True if irrigation is recommended")
#     probability: float = Field(..., description="Model confidence (0–1)")
#     recommended_duration_min: int = Field(
#         ..., description="Recommended irrigation duration in minutes (0 = no irrigation)"
#     )
#     confidence: Literal["high", "medium", "low"] = Field(
#         ..., description="Confidence tier based on probability threshold"
#     )
#     reasoning: List[str] = Field(
#         ..., description="Human-readable explanation of the recommendation"
#     )
#     model_used: Literal["ml", "rule_fallback"] = Field(
#         ..., description="Whether ML model or rule-based fallback was used"
#     )


# class ModelStatusResponse(BaseModel):
#     irrigation_model_loaded: bool
#     model_version: Optional[str]
#     valid_crop_types: List[str]
#     valid_growth_stages: List[str]
#     valid_soil_types: List[str]
#     message: str


# # ─────────────────────────────────────────────────────────────────────────────
# # Endpoints
# # ─────────────────────────────────────────────────────────────────────────────

# @router.post(
#     "/predict/irrigation",
#     response_model=IrrigationResponse,
#     summary="Predict irrigation need",
#     description=(
#         "Given current plot conditions, predicts whether irrigation is needed "
#         "and the recommended duration in minutes. Returns explainability reasons."
#     ),
# )
# async def predict_irrigation(request: IrrigationRequest) -> IrrigationResponse:
#     """
#     ML-powered irrigation recommendation for a single plot.

#     - **needs_irrigation**: whether to irrigate now
#     - **recommended_duration_min**: how long (minutes)
#     - **reasoning**: bullet-point explanations (Arabic-ready, see NLU layer)
#     """
#     predictor = get_irrigation_predictor()

#     try:
#         result = predictor.predict(request.model_dump())
#     except ValueError as e:
#         raise HTTPException(status_code=422, detail=str(e))
#     except Exception as e:
#         raise HTTPException(
#             status_code=500,
#             detail=f"Prediction failed: {str(e)}. "
#                    f"Try running: python ml_models/training/scripts/train_irrigation.py",
#         )

#     return IrrigationResponse(**result)


# @router.get(
#     "/status",
#     response_model=ModelStatusResponse,
#     summary="Check ML model status",
# )
# async def ml_status() -> ModelStatusResponse:
#     """
#     Returns which ML models are loaded and their version info.
#     Useful for health checks and debugging.
#     """
#     predictor = get_irrigation_predictor()
#     version   = predictor.metadata.get("version") if predictor.is_loaded else None

#     return ModelStatusResponse(
#         irrigation_model_loaded=predictor.is_loaded,
#         model_version=version,
#         valid_crop_types=list(predictor.VALID_CROP_TYPES),
#         valid_growth_stages=list(predictor.VALID_GROWTH_STAGES),
#         valid_soil_types=list(predictor.VALID_SOIL_TYPES),
#         message=(
#             "ML model ready ✓" if predictor.is_loaded
#             else "Using rule-based fallback. Train: python ml_models/training/scripts/train_irrigation.py"
#         ),
#     )
