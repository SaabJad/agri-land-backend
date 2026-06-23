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

MAX_PLANT_HEIGHT_CM = 300.0
NDVI_MIN = 0.15
NDVI_MAX = 0.85
MAX_LAI = 4.5

HEIGHT_MULTIPLIERS = {"short": 0.6, "medium": 1.0, "tall": 1.3}
GREENNESS_MULTIPLIERS = {"pale": 0.6, "moderate": 1.0, "vibrant": 1.3}
DENSITY_MULTIPLIERS = {"sparse": 0.6, "average": 1.0, "dense": 1.3}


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


def estimate_canopy_features(
    days_since_planting: int,
    plant_height_category: Optional[str],
    crop_greenness_level: Optional[str],
    leaf_canopy_density: Optional[str],
) -> Dict[str, float]:
    maturity_fraction = min(1.0, max(0.0, days_since_planting / MATURITY_CYCLE_DAYS))

    height_mult = _category_multiplier(plant_height_category, HEIGHT_MULTIPLIERS)
    greenness_mult = _category_multiplier(crop_greenness_level, GREENNESS_MULTIPLIERS)
    density_mult = _category_multiplier(leaf_canopy_density, DENSITY_MULTIPLIERS)

    plant_height = maturity_fraction * MAX_PLANT_HEIGHT_CM * height_mult
    ndvi = NDVI_MIN + maturity_fraction * (NDVI_MAX - NDVI_MIN) * 0.7 * greenness_mult
    lai = maturity_fraction * MAX_LAI * density_mult

    return {
        "plant_height": round(max(0.0, min(MAX_PLANT_HEIGHT_CM, plant_height)), 1),
        "ndvi": round(max(NDVI_MIN, min(NDVI_MAX, ndvi)), 3),
        "lai": round(max(0.0, min(MAX_LAI, lai)), 2),
    }
