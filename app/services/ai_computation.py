import random
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm.attributes import flag_modified

from app.core.database import AsyncSessionLocal
from app.models import Farm, Plot
from app.services.cache_service import invalidate_farm_context_cache
from app.services.weather_service import fetch_weather_series
from app.services.agronomy_features import (
    combined_stage,
    compute_gdd_confidence,
    compute_gdd_series,
    estimate_canopy_features,
    estimate_evapotranspiration,
    parse_planting_date,
    soil_moisture_pct,
)
from app.services.fertilization_rules import compute_fertilization_schedule
from app.services.harvest_estimation import estimate_harvest
from app.services.irrigation_rules import compute_irrigation_schedule
from ml_models.serving.growth_stage_predictor import get_growth_stage_predictor, to_stage_code

# Day-since-planting thresholds for the fallback path (no farm location, no planting date, or
# the weather API call failed) — mapped onto the real 7-stage vocabulary so Unity's
# stageCode-driven visuals and stage_plausibility.py's diagnosis gating always receive a valid
# code, even when the real weather-driven pipeline can't run.
FALLBACK_DAY_THRESHOLDS = [
    (10,  "Germination"),
    (20,  "Emergence"),
    (45,  "Early Vegetative"),
    (65,  "Late Vegetative"),
    (75,  "Tasseling"),
    (120, "Grain Filling"),
]  # beyond 120 days -> "Maturity"


def _fallback_stage_from_days(days_since_planting: int) -> str:
    for threshold, stage_name in FALLBACK_DAY_THRESHOLDS:
        if days_since_planting <= threshold:
            return stage_name
    return "Maturity"


def _days_since_last_irrigation(plot_metadata: dict) -> int | None:
    last_at = (plot_metadata or {}).get("irrigationLog", {}).get("lastIrrigatedAt")
    if not last_at:
        return None
    parsed = parse_planting_date(last_at)
    if parsed is None:
        return None
    return max(0, (datetime.now(timezone.utc) - parsed).days)


async def compute_plot_ai_data(plot_id: int):
    """
    Computes growth/weather/agronomy data for a plot: fetches real weather+soil data for the
    farm's location, derives the growth-stage model's 9 features, and runs the real classifier.
    Falls back to a day-based heuristic when location data is missing or the weather API call
    fails, so Unity always receives a valid stageCode either way.
    """
    async with AsyncSessionLocal() as session:
        result = await session.execute(select(Plot).where(Plot.id == plot_id))
        plot = result.scalar_one_or_none()

        if not plot:
            print(f"[AI Computation] Plot {plot_id} not found.")
            return

        print(f"[AI Computation] Computing data for plot {plot_id}...")

        # Snapshot the stage code from before this run overwrites it, so a growth-stage
        # transition (e.g. Late Vegetative -> Tasseling) can be detected for notifications.
        previous_stage_code = ((plot.plot_metadata or {}).get("ai", {}).get("growth") or {}).get("stageCode")

        farm = None
        if plot.farm_id:
            farm_result = await session.execute(select(Farm).where(Farm.id == plot.farm_id))
            farm = farm_result.scalar_one_or_none()

        crop_json = plot.crop_details or {}
        planting_date = parse_planting_date(crop_json.get("plantingDate"))

        days_since_planting = 0
        if planting_date is not None:
            now = datetime.now(timezone.utc)
            days_since_planting = max(0, (now - planting_date).days)

        has_location = (
            farm is not None
            and farm.location_lat is not None
            and farm.location_lng is not None
        )

        weather_series = None
        if has_location and planting_date is not None:
            today = datetime.now(timezone.utc).date()
            weather_series = await fetch_weather_series(
                farm.location_lat, farm.location_lng, planting_date.date(), today
            )

        if weather_series and weather_series.get("dates"):
            # Real path: real weather/soil data from NASA POWER + the real growth-stage model.
            # gdd_daily sums over the FULL temperature history (t2m_max/t2m_min independent of
            # whether the other 4 parameters were available that day - see fetch_weather_series);
            # "latest" is the most recent day where every parameter actually had data, used for
            # the current-conditions snapshot below.
            gdd_daily = compute_gdd_series(weather_series["t2m_max"], weather_series["t2m_min"])
            cumulative_gdd = round(sum(gdd_daily), 1)

            latest = weather_series["latest"]
            tmax = latest["t2m_max"]
            tmin = latest["t2m_min"]
            humidity = latest["rh2m"]
            rainfall = latest["precipitation"]
            solar_radiation = latest["solar_radiation"]
            soil_moisture_fraction = latest["soil_moisture"]  # NASA GWETROOT, 0-1
            soil_moisture = soil_moisture_pct(soil_moisture_fraction)  # 0-100, for the model feature

            # Farmer-provided overrides, applied independently per field — present only when the
            # farmer actually edited that specific auto-filled reading in the web app's preview.
            # A temperature override is a single reading, not a max/min pair, so it sets both.
            if crop_json.get("tempOverrideC") is not None:
                tmax = tmin = crop_json["tempOverrideC"]
                # Keep cumulative GDD consistent with the overridden reading by swapping out
                # just today's contribution (the last entry) rather than leaving the running
                # total frozen at whatever the real temperature would have contributed -
                # otherwise overriding "today is much hotter/colder" would change the displayed
                # weather/agronomy numbers but never move the harvest estimate, since
                # estimate_harvest() is driven entirely by cumulative_gdd. 10.0 matches
                # compute_gdd_series()'s base_temp default.
                if gdd_daily:
                    gdd_daily[-1] = max(0.0, tmax - 10.0)
                    cumulative_gdd = round(sum(gdd_daily), 1)
            if crop_json.get("humidityOverridePct") is not None:
                humidity = crop_json["humidityOverridePct"]
            if crop_json.get("rainfallOverrideMm") is not None:
                rainfall = crop_json["rainfallOverrideMm"]
            if crop_json.get("solarOverrideMjM2") is not None:
                solar_radiation = crop_json["solarOverrideMjM2"]
            if crop_json.get("gddOverride") is not None:
                # Overrides the running total fed to the model/UI, not the daily series — there's
                # no sane way to retroactively edit history from one scalar override.
                cumulative_gdd = crop_json["gddOverride"]
            if crop_json.get("soilMoistureOverridePct") is not None:
                # Set by the weather-simulation endpoint's multi-day projection (see
                # project_multi_day_weather) — not something a client sets directly. Stored as a
                # 0-100 percentage like the other *Pct override fields; soil_moisture_fraction
                # (0-1) is kept in sync since agronomy.soilMoisture is reported as a fraction.
                soil_moisture = crop_json["soilMoistureOverridePct"]
                soil_moisture_fraction = soil_moisture / 100.0

            canopy = estimate_canopy_features(
                days_since_planting,
                crop_json.get("plantHeightCategory"),
                crop_json.get("cropGreennessLevel"),
                crop_json.get("leafCanopyDensity"),
                soil_moisture_pct=soil_moisture,
                temp_c=(tmax + tmin) / 2,
                cumulative_gdd=cumulative_gdd,
            )
            evapotranspiration = estimate_evapotranspiration((tmax + tmin) / 2, solar_radiation, humidity)

            features = {
                "Temperature": round((tmax + tmin) / 2, 1),
                "Humidity": humidity,
                "Soil_Moisture": soil_moisture,
                "Rainfall": rainfall,
                "Solar_Radiation": solar_radiation,
                "GDD": cumulative_gdd,
                "Plant_Height": canopy["plant_height"],
                "NDVI": canopy["ndvi"],
                "LAI": canopy["lai"],
            }

            # When real cumulative GDD is available from NASA POWER, use GDD-based thresholds
            # as the primary stage classifier. The RF model (rf_v4.pkl) was trained on synthetic
            # features correlated with days-elapsed, not GDD, so it systematically mispredicts
            # stage in any climate where temp-accumulation doesn't track calendar days linearly
            # (cool highland plots with 150 elapsed days but only 500 GDD, hot plots where 90 days
            # yields 1300 GDD, etc.). GDD-to-stage mapping is the FAO/CIMMYT standard.
            stage_name = combined_stage(cumulative_gdd, days_since_planting)
            prediction = {
                "stage": stage_name,
                "stageCode": to_stage_code(stage_name),
                "confidence": compute_gdd_confidence(cumulative_gdd, days_since_planting),
                "model_used": "nasa_gdd",
            }

            growth = {**prediction, "daysSincePlanting": days_since_planting, "previousStageCode": previous_stage_code}
            weather = {
                "tmax": round(tmax, 1),
                "tmin": round(tmin, 1),
                "humidity": round(humidity, 1),
                "rainfall": round(rainfall, 1),
                "source": "nasa_power",
            }
            agronomy = {
                "gdd": round(gdd_daily[-1], 1) if gdd_daily else 0.0,
                "cumulativeGdd": cumulative_gdd,
                "soilMoisture": round(soil_moisture_fraction, 2),
                "ndvi": canopy["ndvi"],
                "lai": canopy["lai"],
                "evapotranspiration": evapotranspiration,
            }
            harvest = estimate_harvest(cumulative_gdd, days_since_planting, planting_date)
            irrigation_schedule = compute_irrigation_schedule(
                soil_moisture, rainfall, growth["stageCode"], _days_since_last_irrigation(plot.plot_metadata)
            )
            fertilization_schedule = compute_fertilization_schedule(
                (crop_json.get("fertilization") or {}).get("nitrogenLevel"), growth["stageCode"]
            )
        else:
            # Fallback path: no location, no planting date, or the weather API call failed.
            # estimate_canopy_features() only needs days-since-planting + the qualitative crop
            # fields (no weather data), so it can still run here for a consistent UI.
            stage_name = _fallback_stage_from_days(days_since_planting)
            tmax = round(random.uniform(22.0, 35.0), 1)
            tmin = round(random.uniform(10.0, 20.0), 1)
            humidity = random.randint(40, 80)
            rainfall = round(random.uniform(0.0, 15.0), 1)
            solar_radiation = round(random.uniform(8.0, 20.0), 1)
            soil_moisture_pct_value = 40.0  # no real source without weather data — neutral default
            cumulative_gdd = round(days_since_planting * 12.5, 1)

            # Same farmer-provided overrides the real (NASA-backed) branch above honors -
            # without this, simulating weather on a farm whose weather fetch happens to fail (or
            # that has no location yet) silently did nothing to irrigation/harvest, even though
            # Unity's particle effects still changed - a real "looks different, nothing actually
            # changed" gap the weather-simulation feature shouldn't have on any farm.
            if crop_json.get("tempOverrideC") is not None:
                tmax = tmin = crop_json["tempOverrideC"]
            if crop_json.get("humidityOverridePct") is not None:
                humidity = crop_json["humidityOverridePct"]
            if crop_json.get("rainfallOverrideMm") is not None:
                rainfall = crop_json["rainfallOverrideMm"]
            if crop_json.get("solarOverrideMjM2") is not None:
                solar_radiation = crop_json["solarOverrideMjM2"]
            if crop_json.get("gddOverride") is not None:
                cumulative_gdd = crop_json["gddOverride"]
            if crop_json.get("soilMoistureOverridePct") is not None:
                soil_moisture_pct_value = crop_json["soilMoistureOverridePct"]

            canopy = estimate_canopy_features(
                days_since_planting,
                crop_json.get("plantHeightCategory"),
                crop_json.get("cropGreennessLevel"),
                crop_json.get("leafCanopyDensity"),
                soil_moisture_pct=soil_moisture_pct_value,
                temp_c=(tmax + tmin) / 2,
            )
            evapotranspiration = estimate_evapotranspiration((tmax + tmin) / 2, solar_radiation, humidity)

            growth = {
                "stage": stage_name,
                "stageCode": to_stage_code(stage_name),
                "confidence": round(random.uniform(0.5, 0.7), 2),
                "daysSincePlanting": days_since_planting,
                "model_used": "fallback_heuristic",
                "previousStageCode": previous_stage_code,
            }
            weather = {
                "tmax": tmax,
                "tmin": tmin,
                "humidity": humidity,
                "rainfall": rainfall,
                "source": "fallback",
            }
            agronomy = {
                "gdd": round((tmax + tmin) / 2 - 10, 1),
                "cumulativeGdd": cumulative_gdd,
                "soilMoisture": round(soil_moisture_pct_value / 100.0, 2),
                "ndvi": canopy["ndvi"],
                "lai": canopy["lai"],
                "evapotranspiration": evapotranspiration,
            }
            harvest = estimate_harvest(cumulative_gdd, days_since_planting, planting_date)
            irrigation_schedule = compute_irrigation_schedule(
                soil_moisture_pct_value, rainfall, growth["stageCode"],
                _days_since_last_irrigation(plot.plot_metadata),
            )
            fertilization_schedule = compute_fertilization_schedule(
                (crop_json.get("fertilization") or {}).get("nitrogenLevel"), growth["stageCode"]
            )

        if not isinstance(plot.plot_metadata, dict):
            plot.plot_metadata = {}

        # Append a capped trend snapshot for the Analytics page's real history chart - each
        # compute run is one data point, same spirit as the irrigation log's capped history.
        existing_history = ((plot.plot_metadata.get("ai") or {}).get("history")) or []
        health_index = None
        if agronomy.get("ndvi") is not None and agronomy.get("lai") is not None:
            health_index = round(((agronomy["ndvi"] / 0.85) * 0.5 + (agronomy["lai"] / 4.5) * 0.5) * 100)
        new_history = existing_history + [{
            "date": datetime.now(timezone.utc).date().isoformat(),
            "healthIndex": health_index,
            "soilMoisture": agronomy.get("soilMoisture"),
            "stageCode": growth.get("stageCode"),
        }]

        # Preserve fields written by other services so a recompute doesn't erase them.
        existing_ai = (plot.plot_metadata.get("ai") or {})
        ai_data = {
            "ai": {
                "growth": growth, "weather": weather, "agronomy": agronomy,
                "harvest": harvest, "irrigationSchedule": irrigation_schedule,
                "fertilizationSchedule": fertilization_schedule,
                "history": new_history[-30:],
                # Diagnosis is written by chatbot_service.persist_plot_memory, not here —
                # preserve it so a background recompute doesn't silently erase a saved diagnosis.
                **({"latestDiagnosis": existing_ai["latestDiagnosis"]}
                   if existing_ai.get("latestDiagnosis") else {}),
            }
        }

        plot.plot_metadata.update(ai_data)
        flag_modified(plot, "plot_metadata")

        await session.commit()
        if plot.farm_id:
            await invalidate_farm_context_cache(plot_id=plot.id, farm_id=plot.farm_id)
        print(
            f"[AI Computation] Successfully saved AI data for plot {plot_id} "
            f"(model_used={growth.get('model_used')})."
        )
