"""
Pure heuristic for estimating a corn harvest date and maturity progress from accumulated
growing-degree-days (GDD) - no I/O, same style as agronomy_features.py.

Not a real crop-growth model (no calibrated dataset exists for this project) - a simple,
clearly-labeled estimate: project the farm's own average daily GDD rate forward to the same
cumulative-GDD threshold growth_stage_predictor.py already uses for "Maturity", falling back to a
plain calendar heuristic (planting date + typical days-to-maturity) when there isn't enough GDD
signal yet to extrapolate from.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Optional

# Matches FALLBACK_GDD_THRESHOLDS' cutoff for "Grain Filling" in growth_stage_predictor.py - above
# this cumulative GDD, that model calls the stage "Maturity".
GDD_TO_MATURITY_CORN = 1600.0

# Matches MATURITY_CYCLE_DAYS in agronomy_features.py - used only as the calendar-only fallback.
TYPICAL_DAYS_TO_MATURITY_CORN = 100.0


def estimate_harvest(
    cumulative_gdd: float,
    days_since_planting: int,
    planting_date: Optional[datetime],
) -> dict:
    maturity_progress_pct = round(min(100.0, max(0.0, cumulative_gdd / GDD_TO_MATURITY_CORN * 100)), 1)
    now = datetime.now(timezone.utc)

    if planting_date is None:
        return {
            "estimatedHarvestDate": None,
            "method": "unavailable",
            "maturityProgressPct": maturity_progress_pct,
            "daysRemaining": None,
        }

    avg_daily_gdd = cumulative_gdd / days_since_planting if days_since_planting > 0 else 0.0

    if cumulative_gdd >= GDD_TO_MATURITY_CORN:
        harvest_date = now
        days_remaining = 0.0
        method = "gdd_adjusted"
    elif avg_daily_gdd > 0:
        remaining_gdd = GDD_TO_MATURITY_CORN - cumulative_gdd
        days_remaining = remaining_gdd / avg_daily_gdd
        harvest_date = now + timedelta(days=days_remaining)
        method = "gdd_adjusted"
    else:
        # No GDD accumulation signal yet (e.g. just planted) - fall back to a plain calendar
        # estimate instead of dividing by zero.
        harvest_date = planting_date + timedelta(days=TYPICAL_DAYS_TO_MATURITY_CORN)
        days_remaining = max(0.0, (harvest_date - now).total_seconds() / 86400)
        method = "calendar_fallback"

    return {
        "estimatedHarvestDate": harvest_date.date().isoformat(),
        "method": method,
        "maturityProgressPct": maturity_progress_pct,
        "daysRemaining": max(0, round(days_remaining)),
    }
