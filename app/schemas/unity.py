from pydantic import BaseModel, Field, model_validator
from typing import Optional, List, Any


# ─────────────────────────────────────────────────────────
# Shared sub-schemas
# ─────────────────────────────────────────────────────────

class LocationSchema(BaseModel):
    country: Optional[str] = None
    region: Optional[str] = None
    district: Optional[str] = None
    # Required - a farm's location is what lets compute_plot_ai_data() fetch real NASA POWER
    # weather instead of falling back to random placeholder weather/growth-stage data for every
    # plot on the farm. This is the same requirement as FarmCreate in app/schemas/farm.py - that
    # schema backs POST /farms/ (legacy, unused by the frontend); this one backs POST
    # /unity/farms/, which is what the frontend's Unity.uploadScene() actually calls.
    latitude: float
    longitude: float

    class Config:
        populate_by_name = True


class DimensionsSchema(BaseModel):
    width: float
    length: float
    unit: Optional[str] = "m"

    @model_validator(mode="before")
    @classmethod
    def normalize_unit(cls, values: Any) -> Any:
        """Accept both 'meters' and 'm' — always store as 'm'"""
        if isinstance(values, dict) and values.get("unit") == "meters":
            values["unit"] = "m"
        return values

    class Config:
        populate_by_name = True


class DefaultSoilSchema(BaseModel):
    """Farm-level default soil — always has type + state"""
    type: str
    state: str

    class Config:
        populate_by_name = True


class SoilSchema(BaseModel):
    """Plot-level soil — supports useDefault:true (no type/state) or full override"""
    use_default: Optional[bool] = Field(None, alias="useDefault")
    type: Optional[str] = None
    state: Optional[str] = None

    class Config:
        populate_by_name = True


class PositionSchema(BaseModel):
    x: float
    y: float
    z: float

    class Config:
        populate_by_name = True


# ─────────────────────────────────────────────────────────
# Crop sub-schemas
# ─────────────────────────────────────────────────────────

class SpacingSchema(BaseModel):
    row_spacing_cm: Optional[float] = Field(None, alias="rowSpacingCm")
    plant_spacing_cm: Optional[float] = Field(None, alias="plantSpacingCm")

    class Config:
        populate_by_name = True


class IrrigationSchema(BaseModel):
    method: Optional[str] = None
    last_irrigation_date: Optional[str] = Field(None, alias="lastIrrigationDate")

    class Config:
        populate_by_name = True


class FertilizationSchema(BaseModel):
    nitrogen_level: Optional[str] = Field(None, alias="nitrogenLevel")

    class Config:
        populate_by_name = True


class CropSchema(BaseModel):
    """
    plant_height_category: "Short" | "Medium" | "Tall"
    crop_greenness_level:  "Pale" | "Moderate" | "Vibrant"
    leaf_canopy_density:   "Sparse" | "Average" | "Dense"
    All three are free-form (farmer-facing, not enum-validated) — unrecognized values are
    treated as the middle tier by the growth-stage feature estimator rather than rejected.
    """
    type: str
    variety: Optional[str] = None
    planting_date: str = Field(alias="plantingDate")
    spacing: Optional[SpacingSchema] = None
    irrigation: Optional[IrrigationSchema] = None
    fertilization: Optional[FertilizationSchema] = None
    plant_height_category: Optional[str] = Field(None, alias="plantHeightCategory")
    crop_greenness_level: Optional[str] = Field(None, alias="cropGreennessLevel")
    leaf_canopy_density: Optional[str] = Field(None, alias="leafCanopyDensity")
    # Optional per-field overrides for the auto-fetched NASA POWER weather/GDD values — set only
    # when the farmer has edited an auto-filled reading away from what the live preview showed.
    # ai_computation.py's real branch uses these in place of the corresponding live value when
    # present, leaving any field the farmer didn't touch on the live NASA POWER reading.
    temp_override_c: Optional[float] = Field(None, alias="tempOverrideC")
    humidity_override_pct: Optional[float] = Field(None, alias="humidityOverridePct")
    rainfall_override_mm: Optional[float] = Field(None, alias="rainfallOverrideMm")
    solar_override_mj_m2: Optional[float] = Field(None, alias="solarOverrideMjM2")
    gdd_override: Optional[float] = Field(None, alias="gddOverride")

    class Config:
        populate_by_name = True


# ─────────────────────────────────────────────────────────
# Top-level Farm + Plot schemas
# ─────────────────────────────────────────────────────────

class FarmSchema(BaseModel):
    farm_id: str = Field(alias="farmId")
    name: str
    location: LocationSchema
    dimensions: DimensionsSchema
    default_soil: DefaultSoilSchema = Field(alias="defaultSoil")

    class Config:
        populate_by_name = True


class PlotSchema(BaseModel):
    plot_id: str = Field(alias="plotId")
    position: PositionSchema
    dimensions: DimensionsSchema
    soil: Optional[SoilSchema] = None
    status: Optional[str] = "active"
    crop: CropSchema

    class Config:
        populate_by_name = True


class FarmCreateRequest(BaseModel):
    farm: FarmSchema
    plots: List[PlotSchema]


class WeatherSimulationRequest(BaseModel):
    """
    Sets (or clears) the same manual weather override CropSchema already supports, across every
    plot on the farm at once - weather isn't a per-plot thing, so a farmer simulating "today is
    rainy" should affect the whole farm in one call rather than one plot at a time.
    """
    temp_override_c: Optional[float] = Field(None, alias="tempOverrideC")
    humidity_override_pct: Optional[float] = Field(None, alias="humidityOverridePct")
    rainfall_override_mm: Optional[float] = Field(None, alias="rainfallOverrideMm")
    solar_override_mj_m2: Optional[float] = Field(None, alias="solarOverrideMjM2")
    # Number of consecutive days to hold this condition for — lets "3 sunny days in a row" dry
    # the soil more than one, instead of every simulation being a single isolated day-snapshot.
    # Capped well below anything agronomically meaningful to simulate in one call. ge=0 (not 1) -
    # Unity's JsonUtility always serializes every field (C# value types can't be "unset"), so a
    # clear=true reset request sends days=0 by virtue of never touching the field; the handler
    # already treats <1 as 1 via max(1, days) in project_multi_day_weather, and clear=true never
    # reaches that code path anyway, so 0 must stay valid input rather than a validation error.
    days: int = Field(1, ge=0, le=14)
    clear: bool = False  # true = remove the override fields, revert to live NASA data

    class Config:
        populate_by_name = True
