"""
Pure feature-derivation helpers for the growth-stage model — no I/O.

Plant_Height/NDVI/LAI mappings are a best-effort agronomic estimate, not calibrated to the
model's real training data (no dataset or agronomy_engine.py was delivered alongside the model).
They are monotonically increasing with days-since-planting, so they cannot represent real maize
NDVI/LAI decline after Grain Filling — a known, accepted limitation for this version.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Dict, List, Optional

MATURITY_CYCLE_DAYS = 100.0
# GDD from planting to physiological maturity (base 10°C, typical for maize/corn globally).
MATURITY_CYCLE_GDD = 1400.0

# GDD-based stage thresholds (base 10°C). These are the primary stage classifier when real
# cumulative GDD is available from NASA POWER — more reliable than the ML model, which was
# trained on synthetic features correlated with days-elapsed rather than GDD, making it
# systematically underpredict stage in cool climates (high day count, low GDD) and overpredict
# in hot ones. FAO/CIMMYT use GDD accumulation as the authoritative stage marker for maize.
GDD_STAGE_THRESHOLDS = [
    (125,  "Germination"),
    (200,  "Emergence"),
    (450,  "Early Vegetative"),
    (700,  "Late Vegetative"),
    (950,  "Tasseling"),
    (1250, "Grain Filling"),
]  # beyond 1250 -> "Maturity"

# Calendar-day thresholds (typical maize in warm climates, ~135 days total cycle).
# Used as a secondary signal alongside GDD — neither alone is sufficient:
# GDD alone underestimates stage in cool climates (high day count, slow heat accumulation);
# days alone ignores temperature entirely.
DAY_STAGE_THRESHOLDS = [
    (10,  "Germination"),
    (20,  "Emergence"),
    (45,  "Early Vegetative"),
    (65,  "Late Vegetative"),
    (75,  "Tasseling"),
    (120, "Grain Filling"),
]  # beyond 120 days -> "Maturity"

STAGE_ORDER = [
    "Germination", "Emergence", "Early Vegetative", "Late Vegetative",
    "Tasseling", "Grain Filling", "Maturity",
]
_STAGE_INDEX = {name: i for i, name in enumerate(STAGE_ORDER)}


def gdd_to_stage(cumulative_gdd: float) -> str:
    for threshold, stage_name in GDD_STAGE_THRESHOLDS:
        if cumulative_gdd <= threshold:
            return stage_name
    return "Maturity"


def _days_to_stage(days_since_planting: int) -> str:
    for threshold, stage_name in DAY_STAGE_THRESHOLDS:
        if days_since_planting <= threshold:
            return stage_name
    return "Maturity"


def compute_gdd_confidence(cumulative_gdd: float, days_since_planting: int) -> float:
    """
    Returns a confidence score (0.65–0.94) that genuinely varies based on where within
    a stage's GDD range the cumulative value falls. Confidence is highest when GDD is
    near the centre of the range (ambiguity is lowest there) and lowest when it is close
    to a stage boundary — where one more warm day could push the prediction to the next
    stage. Agreement between the GDD-based and days-based signals adds a small bonus.

    This replaces the previous hardcoded 0.91 that every prediction returned regardless
    of input.
    """
    # (low, high) GDD boundaries for each stage, base temp 10°C
    STAGE_RANGES = [
        (0, 125), (125, 200), (200, 450), (450, 700),
        (700, 950), (950, 1250), (1250, float('inf')),
    ]
    DAY_THRESHOLDS = [10, 20, 45, 65, 75, 120]  # mirrors DAY_STAGE_THRESHOLDS above

    # Find which GDD range the value falls in
    gdd_stage_idx = len(STAGE_RANGES) - 1
    for i, (lo, hi) in enumerate(STAGE_RANGES):
        if cumulative_gdd < hi:
            gdd_stage_idx = i
            lo_bound, hi_bound = lo, hi
            break
    else:
        lo_bound, hi_bound = STAGE_RANGES[-1]

    # Fraction through the stage range (0 = just entered, 1 = about to leave)
    if hi_bound == float('inf'):
        # Maturity — confidence increases the further past the 1250-GDD threshold
        margin = min(1.0, (cumulative_gdd - lo_bound) / 300.0)
    else:
        margin = (cumulative_gdd - lo_bound) / (hi_bound - lo_bound)

    # Shape: confidence peaks at the centre of the range (margin ≈ 0.5), drops near edges
    centrality = 1.0 - abs(margin - 0.5) * 2.0   # 1.0 at centre, 0.0 at edge

    # Days-based stage index for the agreement bonus
    day_stage_idx = len(DAY_THRESHOLDS)  # default to Maturity index
    for j, thresh in enumerate(DAY_THRESHOLDS):
        if days_since_planting <= thresh:
            day_stage_idx = j
            break

    # Small bonus (up to 0.05) when both signals agree on the same stage
    agreement_bonus = 0.05 if gdd_stage_idx == day_stage_idx else 0.0

    # Final score: range 0.65 → 0.94 from centrality, plus small agreement bonus
    confidence = 0.65 + centrality * 0.26 + agreement_bonus
    return round(min(0.94, max(0.65, confidence)), 2)


def combined_stage(cumulative_gdd: float, days_since_planting: int) -> str:
    """
    Combines GDD-based and days-based stage signals.

    GDD is the primary driver (actual heat accumulation since planting date), but
    elapsed calendar days act as a floor — a plant cannot be biologically younger
    than its age implies. In cool climates GDD alone undershoots the real stage; in
    hot climates days alone overshoots it. The rule:
      - Plants at 120+ days are always Maturity regardless of GDD (hard cap matching the
        real corn calendar; prevents cool-climate farms with slow GDD accumulation from
        staying in Grain Filling well past physiological maturity).
      - Otherwise take whichever signal gives the more advanced stage, capping the
        days-based contribution to at most 2 stages beyond the GDD stage.
    """
    if days_since_planting >= 120:
        return "Maturity"
    gdd_idx = _STAGE_INDEX[gdd_to_stage(cumulative_gdd)]
    day_idx = _STAGE_INDEX[_days_to_stage(days_since_planting)]
    # Days can push at most 2 stages ahead of GDD (wider than the old +1 cap to handle
    # cool-climate plots where GDD accumulation lags the real phenological stage)
    final_idx = max(gdd_idx, min(day_idx, gdd_idx + 2))
    return STAGE_ORDER[final_idx]

MAX_PLANT_HEIGHT_CM = 300.0
NDVI_MIN = 0.15
NDVI_MAX = 0.85
MAX_LAI = 4.5

HEIGHT_MULTIPLIERS = {"short": 0.6, "medium": 1.0, "tall": 1.3}
GREENNESS_MULTIPLIERS = {"pale": 0.6, "moderate": 1.0, "vibrant": 1.3}
DENSITY_MULTIPLIERS = {"sparse": 0.6, "average": 1.0, "dense": 1.3}

# Approximate plant-available water capacity of the effective maize root zone (field capacity
# minus wilting point, over ~0.6-1m depth of a medium loam) — not measured per-farm, just a
# defensible order-of-magnitude constant used to convert a water flux in mm into a soil-moisture
# percentage-point change. Tunable.
AVAILABLE_WATER_CAPACITY_MM = 120.0

LATENT_HEAT_OF_VAPORIZATION_MJ_PER_KG = 2.45


def estimate_evapotranspiration(temp_c: float, solar_mj_m2: float, humidity_pct: float) -> float:
    """
    Simplified reference evapotranspiration (ET0, mm/day) — loosely adapted from the radiation
    term of the Hargreaves/FAO-56 Penman-Monteith family, substituting *measured* incoming solar
    radiation for the usual latitude-derived extraterrestrial radiation (Ra), since we have a real
    or override Rs reading but not day-of-year/latitude solar geometry. A relative-humidity term is
    layered on top (FAO-56's full equation accounts for vapor pressure deficit; this is a coarse
    stand-in) so dry air raises evaporative demand and saturated air suppresses it.

    Not validated against measured ET — this is what actually connects "hot and sunny" to faster
    soil drying (and therefore real irrigation/harvest movement) instead of only rainfall doing
    anything, which is the gap that made Sunny/Cloudy/Foggy behave identically before this.
    """
    solar_mj_m2 = max(0.0, solar_mj_m2)
    humidity_factor = max(0.5, 1.0 - 0.5 * (max(0.0, min(100.0, humidity_pct)) / 100.0))
    et0 = 0.0135 * solar_mj_m2 * (temp_c + 17.8) * humidity_factor / LATENT_HEAT_OF_VAPORIZATION_MJ_PER_KG
    return round(max(0.0, et0), 2)


def project_multi_day_weather(
    starting_soil_moisture_pct: float,
    starting_cumulative_gdd: float,
    days: int,
    temp_c: float,
    humidity_pct: float,
    rainfall_mm_per_day: float,
    solar_mj_m2: float,
    base_temp: float = 10.0,
) -> Dict[str, float]:
    """
    Projects soil moisture and cumulative GDD forward `days` days under a held-constant daily
    condition — what lets "3 sunny days in a row" actually dry the soil more than one, instead of
    a single-day override standing in for an arbitrary stretch of time. Each simulated day adds
    that day's rainfall and subtracts that day's evapotranspiration (converted through
    AVAILABLE_WATER_CAPACITY_MM into a soil-moisture percentage-point delta), and accumulates that
    day's GDD contribution, exactly mirroring how the real NASA-series path sums daily GDD.
    """
    days = max(1, int(days))
    et0_mm_per_day = estimate_evapotranspiration(temp_c, solar_mj_m2, humidity_pct)
    daily_gdd = max(0.0, temp_c - base_temp)

    soil_moisture_pct = starting_soil_moisture_pct
    cumulative_gdd = starting_cumulative_gdd
    for _ in range(days):
        net_water_mm = rainfall_mm_per_day - et0_mm_per_day
        soil_moisture_pct = max(0.0, min(100.0, soil_moisture_pct + (net_water_mm / AVAILABLE_WATER_CAPACITY_MM) * 100.0))
        cumulative_gdd += daily_gdd

    return {
        "soilMoisturePct": round(soil_moisture_pct, 1),
        "cumulativeGdd": round(cumulative_gdd, 1),
        "evapotranspiration": et0_mm_per_day,
    }


def parse_planting_date(date_str: Optional[str]) -> Optional[datetime]:
    """
    Accepts either a full ISO datetime (with or without a trailing "Z") or a plain date-only
    string (e.g. what an HTML <input type="date"> sends, like "2026-05-01"). Always returns a
    timezone-aware UTC datetime — a plain date-only string parses to a naive datetime otherwise,
    which crashes any later subtraction against datetime.now(timezone.utc).
    """
    if not date_str:
        return None
    try:
        normalized = date_str
        if normalized.endswith("Z"):
            normalized = normalized[:-1] + "+00:00"
        parsed = datetime.fromisoformat(normalized)
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)
        return parsed
    except Exception:
        return None


def compute_gdd_series(t2m_max: List[float], t2m_min: List[float], base_temp: float = 10.0) -> List[float]:
    return [max(0.0, (tmax + tmin) / 2 - base_temp) for tmax, tmin in zip(t2m_max, t2m_min)]


def soil_moisture_pct(gwetroot_fraction: float) -> float:
    return max(0.0, min(100.0, gwetroot_fraction * 100.0))


def _category_multiplier(category: Optional[str], table: Dict[str, float]) -> float:
    if not category:
        return 1.0
    return table.get(category.strip().lower(), 1.0)


def _stress_factor(soil_moisture_pct: Optional[float], temp_c: Optional[float]) -> float:
    """
    1.0 = no stress, lower dampens canopy vigor. The growth-stage model's real
    feature_importances_ (checked directly against the trained rf_v4.pkl) put ~91% of its
    decision weight on GDD + Plant_Height + NDVI + LAI combined, and the latter three were
    previously pure functions of days-since-planting (times a fixed, time-invariant category
    multiplier) — meaning real weather had almost no path to influence the model's dominant
    inputs. Letting drought/heat/cold visibly bend NDVI/LAI (the actual stress-responsive
    indicators in real maize) gives current conditions real leverage over those features, not
    just the ~8.5% the raw weather features get on their own. Plant height is deliberately left
    mostly age-driven below (real maize height is far less reversible day-to-day than canopy
    greenness/density) and only gets a gentler version of the same dampening.
    """
    if soil_moisture_pct is None:
        soil_moisture_pct = 50.0
    if temp_c is None:
        temp_c = 24.0

    drought = 1.0 - max(0.0, (35.0 - soil_moisture_pct) / 35.0) * 0.4
    drought = min(1.0, max(0.6, drought))

    heat = 1.0 - max(0.0, (temp_c - 33.0) / 15.0) * 0.3
    heat = min(1.0, max(0.7, heat))

    cold = 1.0 - max(0.0, (10.0 - temp_c) / 15.0) * 0.3
    cold = min(1.0, max(0.7, cold))

    return drought * heat * cold


def estimate_canopy_features(
    days_since_planting: int,
    plant_height_category: Optional[str],
    crop_greenness_level: Optional[str],
    leaf_canopy_density: Optional[str],
    soil_moisture_pct: Optional[float] = None,
    temp_c: Optional[float] = None,
    cumulative_gdd: Optional[float] = None,
) -> Dict[str, float]:
    # When real cumulative GDD is available, use it as the primary progress driver.
    # Days-since-planting caps at MATURITY_CYCLE_DAYS=100 regardless of climate, so a
    # cool-location plot with 150 elapsed days but only 500 GDD (early-vegetative range)
    # would incorrectly give maxed NDVI/LAI — contradicting the GDD feature the model also sees.
    if cumulative_gdd is not None:
        maturity_fraction = min(1.0, max(0.0, cumulative_gdd / MATURITY_CYCLE_GDD))
    else:
        maturity_fraction = min(1.0, max(0.0, days_since_planting / MATURITY_CYCLE_DAYS))
    stress = _stress_factor(soil_moisture_pct, temp_c)

    height_mult = _category_multiplier(plant_height_category, HEIGHT_MULTIPLIERS)
    greenness_mult = _category_multiplier(crop_greenness_level, GREENNESS_MULTIPLIERS)
    density_mult = _category_multiplier(leaf_canopy_density, DENSITY_MULTIPLIERS)

    # Height gets only half the dampening (sqrt pulls it toward 1.0) — still age-driven first,
    # weather-nudged second. NDVI/LAI take the stress factor at full strength.
    plant_height = maturity_fraction * MAX_PLANT_HEIGHT_CM * height_mult * (stress ** 0.5)
    ndvi = NDVI_MIN + maturity_fraction * (NDVI_MAX - NDVI_MIN) * 0.7 * greenness_mult * stress
    lai = maturity_fraction * MAX_LAI * density_mult * stress

    return {
        "plant_height": round(max(0.0, min(MAX_PLANT_HEIGHT_CM, plant_height)), 1),
        "ndvi": round(max(NDVI_MIN, min(NDVI_MAX, ndvi)), 3),
        "lai": round(max(0.0, min(MAX_LAI, lai)), 2),
    }
