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
    Returns a dict of aligned daily lists (one entry per available day, sorted ascending by
    date), or None on any failure — network error, bad status, malformed JSON, or a date range
    with no usable (non-missing) days. Never raises.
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

        series: Dict[str, List[float]] = {key: [] for key in PARAMETER_KEYS.values()}
        usable_dates: List[str] = []

        for day in dates:
            row = {}
            valid_day = True
            for nasa_param, key in PARAMETER_KEYS.items():
                value = parameter_data.get(nasa_param, {}).get(day)
                if value is None or value <= MISSING_VALUE:
                    valid_day = False
                    break
                row[key] = float(value)

            if valid_day:
                usable_dates.append(day)
                for key, value in row.items():
                    series[key].append(value)

        if not usable_dates:
            return None

        series["dates"] = usable_dates
        _weather_cache[cache_key] = (time.monotonic() + _CACHE_TTL_SECONDS, series)
        return series

    except Exception as exc:
        logger.warning("NASA POWER weather fetch failed: %s", exc)
        return None
