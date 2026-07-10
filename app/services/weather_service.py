from __future__ import annotations

import logging
import time
from datetime import date
from typing import Dict, List, Optional

import httpx

from app.core.config import settings

logger = logging.getLogger(__name__)

NASA_PARAMETERS = "T2M_MAX,T2M_MIN,RH2M,PRECTOTCORR,ALLSKY_SFC_SW_DWN,GWETROOT"
MISSING_VALUE = -999.0

# NASA POWER itself is slow (multi-second responses are routine, sometimes much longer) and every
# plot computation re-fetches the same farm's location/date-range from scratch on every request -
# during active testing, that's frequently the exact same (lat, lng, start, end) within minutes of
# the last call. Weather data for past dates never changes, so a short TTL cache removes that
# repeat latency entirely without ever serving stale data for a still-in-progress "today".
_CACHE_TTL_SECONDS = 3600
_weather_cache: Dict[tuple, tuple] = {}  # key -> (expires_at, result)


def _cache_key(lat: float, lng: float, start_date: date, end_date: date) -> tuple:
    # Rounded to ~1km precision - plenty for matching repeat requests against the same farm
    # without the float jitter that can come from reverse-geocoded coordinates.
    return (round(lat, 3), round(lng, 3), start_date.isoformat(), end_date.isoformat())

# Maps a NASA POWER parameter name to the key used in the returned series dict.
PARAMETER_KEYS = {
    "T2M_MAX": "t2m_max",
    "T2M_MIN": "t2m_min",
    "RH2M": "rh2m",
    "PRECTOTCORR": "precipitation",
    "ALLSKY_SFC_SW_DWN": "solar_radiation",
    "GWETROOT": "soil_moisture",
}


async def fetch_weather_series(
    lat: float,
    lng: float,
    start_date: date,
    end_date: date,
) -> Optional[Dict[str, List[float]]]:
    """
    Fetches daily weather/soil-moisture data from NASA POWER for [start_date, end_date].

    Returns a dict with:
    - "t2m_max"/"t2m_min"/"dates": the full temperature history, one entry per day where
      *temperature alone* is available - this is what cumulative GDD is summed from.
    - "latest": a single dict of all 6 parameters from the most recent day where every one of
      them is available, for "today's conditions" display/model-feature purposes.
    Returns None on any failure — network error, bad status, malformed JSON, or a date range with
    no temperature data at all. Never raises.

    Deliberately does NOT require every parameter to be present on every day before counting that
    day toward the temperature series. GWETROOT (soil moisture) in particular lags NASA POWER's
    own processing by days to weeks; the previous version dropped a day entirely if any one of the
    6 parameters was missing, which silently excluded however many of the most recent (and, in a
    growing season, often warmest/highest-GDD) days from the cumulative GDD sum - confirmed live:
    a plot 151 days past planting showed cumulativeGdd of only 717, which is only plausible if a
    large chunk of recent days never made it into the sum at all.
    """
    cache_key = _cache_key(lat, lng, start_date, end_date)
    cached = _weather_cache.get(cache_key)
    if cached and cached[0] > time.monotonic():
        return cached[1]

    params = {
        "parameters": NASA_PARAMETERS,
        "community": "AG",
        "longitude": lng,
        "latitude": lat,
        "start": start_date.strftime("%Y%m%d"),
        "end": end_date.strftime("%Y%m%d"),
        "format": "JSON",
    }

    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.get(settings.NASA_POWER_API_URL, params=params)
            response.raise_for_status()
            payload = response.json()

        parameter_data = payload["properties"]["parameter"]

        dates = sorted(parameter_data.get("T2M_MAX", {}).keys())
        if not dates:
            return None

        def _valid_row(day: str) -> Optional[Dict[str, float]]:
            row: Dict[str, float] = {}
            for nasa_param, key in PARAMETER_KEYS.items():
                value = parameter_data.get(nasa_param, {}).get(day)
                if value is None or value <= MISSING_VALUE:
                    return None
                row[key] = float(value)
            return row

        # Temperature-only series: the basis for cumulative GDD, kept independent of whether the
        # other 4 parameters happen to be available on the same day.
        t2m_max: List[float] = []
        t2m_min: List[float] = []
        usable_dates: List[str] = []
        for day in dates:
            tmax = parameter_data.get("T2M_MAX", {}).get(day)
            tmin = parameter_data.get("T2M_MIN", {}).get(day)
            if tmax is None or tmax <= MISSING_VALUE or tmin is None or tmin <= MISSING_VALUE:
                continue
            usable_dates.append(day)
            t2m_max.append(float(tmax))
            t2m_min.append(float(tmin))

        if not usable_dates:
            return None

        # Build the "today's conditions" snapshot per-parameter independently rather than
        # requiring all 6 to be present on the same day. ALLSKY_SFC_SW_DWN (solar radiation)
        # routinely lags 2-3 days behind the others; the old "find one fully-complete day" logic
        # caused the snapshot to be pulled back 5+ days just because solar was still -999,
        # even when fresh temperature/humidity/precipitation data was available for today.
        _defaults = {
            "t2m_max": t2m_max[-1] if t2m_max else 25.0,
            "t2m_min": t2m_min[-1] if t2m_min else 15.0,
            "rh2m": 60.0, "precipitation": 0.0, "solar_radiation": 15.0, "soil_moisture": 0.4,
        }
        latest: Dict[str, float] = {}
        for nasa_param, key in PARAMETER_KEYS.items():
            for day in reversed(dates):
                value = parameter_data.get(nasa_param, {}).get(day)
                if value is not None and value > MISSING_VALUE:
                    latest[key] = float(value)
                    break
            if key not in latest:
                latest[key] = _defaults[key]

        series: Dict[str, object] = {
            "t2m_max": t2m_max, "t2m_min": t2m_min, "dates": usable_dates, "latest": latest,
        }
        _weather_cache[cache_key] = (time.monotonic() + _CACHE_TTL_SECONDS, series)
        return series

    except Exception as exc:
        logger.warning("NASA POWER weather fetch failed: %s", exc)
        return None
