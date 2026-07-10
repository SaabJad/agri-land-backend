from fastapi import APIRouter, Depends, HTTPException, status, BackgroundTasks
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from sqlalchemy.orm import selectinload
from typing import Dict, Any
import json

from app.core.database import get_db
from app.models import Farm, Plot, User
from app.schemas.unity import FarmCreateRequest, PlotSchema, WeatherSimulationRequest
from app.services.agronomy_features import project_multi_day_weather
from app.services.cache_service import invalidate_farm_context_cache
from app.services.farm_identifier_service import ensure_farm_identifier
from app.services.unity_payload_service import (
    build_unity_computed_payload,
    build_unity_farm_payload,
    build_unity_full_payload,
)

router = APIRouter(prefix="/unity/farms", tags=["Unity Farms"])

@router.post("/", status_code=status.HTTP_201_CREATED)
async def create_unity_farm(
    request_data: FarmCreateRequest,
    user_id: int, # Temporary until JWT auth is fully implemented for Unity
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db)
):
    """
    Create a new farm from Unity payload.
    Validates incoming JSON (Pydantic), stores structured + flexible data.
    """
    # Verify user exists
    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"User with id {user_id} not found"
        )

    # 1. Create Farm record
    farm_data = request_data.farm
    new_farm = Farm(
        user_id=user_id,
        farm_identifier=farm_data.farm_id,
        name=farm_data.name,
        width=farm_data.dimensions.width,
        length=farm_data.dimensions.length,
        dimension_unit=farm_data.dimensions.unit,
        default_soil=farm_data.default_soil.model_dump(mode="json"),
        raw_input_json=request_data.model_dump(by_alias=True, mode="json")
    )

    if farm_data.location:
        new_farm.country = farm_data.location.country
        new_farm.region = farm_data.location.region
        new_farm.district = farm_data.location.district
        new_farm.location_lat = farm_data.location.latitude
        new_farm.location_lng = farm_data.location.longitude

    db.add(new_farm)
    await db.flush() # flush to get new_farm.id
    ensure_farm_identifier(new_farm)

    # 2. Create Plot records
    new_plots = []
    for plot_data in request_data.plots:
        new_plot = Plot(
            farm_id=new_farm.id,
            external_plot_id=plot_data.plot_id,
            plot_identifier=plot_data.plot_id,
            position_x=plot_data.position.x,
            position_y=plot_data.position.y,
            position_z=plot_data.position.z,
            width=plot_data.dimensions.width,
            length=plot_data.dimensions.length,
            dimension_unit=plot_data.dimensions.unit,
            status=plot_data.status or "active",
            crop_details=plot_data.crop.model_dump(by_alias=True, mode="json")
        )
        
        if plot_data.soil:
            new_plot.soil_details = plot_data.soil.model_dump(mode="json")
            
        db.add(new_plot)
        new_plots.append(new_plot)

    await db.flush()
    
    # Capture IDs before commit to avoid expiration issues
    plot_response_data = [
        {"id": p.id, "plot_identifier": p.plot_identifier} 
        for p in new_plots
    ]
    farm_id = new_farm.id
    farm_identifier = new_farm.farm_identifier

    await db.commit()
    await invalidate_farm_context_cache(user_id=user_id, farm_id=farm_id)

    # 3. Trigger AI Computation in Background for each Plot
    for p_data in plot_response_data:
        from app.services.ai_computation import compute_plot_ai_data
        background_tasks.add_task(compute_plot_ai_data, p_data["id"])

    # 4. Return Unity-ready response
    return {
        "success": True,
        "message": "Farm and plots created successfully",
        "farm_id": farm_id,
        "farm_identifier": farm_identifier,
        "plots": plot_response_data
    }


@router.get("/")
async def list_unity_farms(
    user_id: int,
    db: AsyncSession = Depends(get_db)
):
    """
    List all farms and their plots for a specific user.
    Helpful for retrieving internal IDs (like plot_id) after creation.
    """
    result = await db.execute(
        select(Farm)
        .options(selectinload(Farm.plots))
        .where(Farm.user_id == user_id)
    )
    farms = result.scalars().all()
    
    return [
        {
            "farm_id": farm.id,
            "farm_identifier": farm.farm_identifier,
            "name": farm.name,
            "plots": [
                {
                    "id": plot.id,
                    "plot_identifier": plot.plot_identifier
                } for plot in farm.plots
            ]
        } for farm in farms
    ]


async def _get_farm_with_plots(farm_id: int, db: AsyncSession) -> Farm:
    result = await db.execute(
        select(Farm)
        .options(selectinload(Farm.plots))
        .where(Farm.id == farm_id)
    )
    farm = result.scalar_one_or_none()

    if not farm:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Farm with id {farm_id} not found",
        )

    return farm


@router.post("/{farm_id}/plots", status_code=status.HTTP_201_CREATED)
async def add_unity_plot(
    farm_id: int,
    plot_data: PlotSchema,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
):
    """
    Add a single plot to an existing farm. The "Add Plot" UI previously had no backend
    counterpart at all (its form fields were never wired to a submit handler), so plots added
    after initial farm creation never persisted — this closes that gap using the same
    plot-creation logic create_unity_farm() uses, scoped to one already-existing farm.
    """
    farm = await _get_farm_with_plots(farm_id, db)

    new_plot = Plot(
        farm_id=farm.id,
        external_plot_id=plot_data.plot_id,
        plot_identifier=plot_data.plot_id,
        position_x=plot_data.position.x,
        position_y=plot_data.position.y,
        position_z=plot_data.position.z,
        width=plot_data.dimensions.width,
        length=plot_data.dimensions.length,
        dimension_unit=plot_data.dimensions.unit,
        status=plot_data.status or "active",
        crop_details=plot_data.crop.model_dump(by_alias=True, mode="json"),
    )

    if plot_data.soil:
        new_plot.soil_details = plot_data.soil.model_dump(mode="json")

    db.add(new_plot)
    await db.flush()

    plot_id = new_plot.id
    plot_identifier = new_plot.plot_identifier
    user_id = farm.user_id

    await db.commit()
    await invalidate_farm_context_cache(user_id=user_id, farm_id=farm.id)

    from app.services.ai_computation import compute_plot_ai_data
    background_tasks.add_task(compute_plot_ai_data, plot_id)

    return {
        "success": True,
        "message": "Plot added successfully",
        "farm_id": farm.id,
        "plot": {"id": plot_id, "plot_identifier": plot_identifier},
    }


@router.delete("/{farm_id}/plots/{plot_id}", status_code=204)
async def delete_unity_plot(
    farm_id: int,
    plot_id: int,
    db: AsyncSession = Depends(get_db),
):
    """Delete a single plot from a farm. Returns 204 No Content on success."""
    result = await db.execute(
        select(Plot).where(Plot.id == plot_id).where(Plot.farm_id == farm_id)
    )
    plot = result.scalar_one_or_none()
    if not plot:
        raise HTTPException(status_code=404, detail="Plot not found")
    await db.delete(plot)
    await db.commit()
    await invalidate_farm_context_cache(plot_id=plot_id, farm_id=farm_id)


@router.patch("/{farm_id}/plots/{plot_id}/rename", status_code=200)
async def rename_unity_plot(
    farm_id: int,
    plot_id: int,
    body: dict,
    db: AsyncSession = Depends(get_db),
):
    """Update a plot's display name (stored in plot_metadata)."""
    result = await db.execute(
        select(Plot).where(Plot.id == plot_id).where(Plot.farm_id == farm_id)
    )
    plot = result.scalar_one_or_none()
    if not plot:
        raise HTTPException(status_code=404, detail="Plot not found")
    meta = dict(plot.plot_metadata or {})
    meta["displayName"] = body.get("name", "")
    plot.plot_metadata = meta
    from sqlalchemy.orm.attributes import flag_modified
    flag_modified(plot, "plot_metadata")
    await db.commit()
    return {"success": True, "plotId": plot_id, "name": meta["displayName"]}


@router.get("/{farm_id}")
async def get_unity_farm_layout(
    farm_id: int,
    db: AsyncSession = Depends(get_db),
):
    """
    Return Unity-ready structural farm data from the database.
    Computed AI/agronomy data is intentionally excluded.
    """
    farm = await _get_farm_with_plots(farm_id, db)
    return build_unity_farm_payload(farm)


@router.get("/{farm_id}/computed")
async def get_unity_farm_computed(
    farm_id: int,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
):
    """
    Return computed plot data and kick off a background recompute for every plot so that
    NASA weather, growth stage, and agronomy values are always fresh on the next fetch.
    """
    from app.services.ai_computation import compute_plot_ai_data
    farm = await _get_farm_with_plots(farm_id, db)
    for plot in (farm.plots or []):
        background_tasks.add_task(compute_plot_ai_data, plot.id)
    return build_unity_computed_payload(farm)


@router.post("/{farm_id}/weather-simulation")
async def simulate_farm_weather(
    farm_id: int,
    request_data: WeatherSimulationRequest,
    db: AsyncSession = Depends(get_db),
):
    """
    Sets (or clears, via clear=true) a manual weather override on every plot in the farm, then
    recomputes irrigation/harvest immediately so the response reflects the change. Real weather
    rarely varies day to day, so this is what lets a farmer simulate "today is rainy/sunny/
    snowing" and see the actual computed numbers - not just a visual effect - change to match.

    `days` (default 1) projects soil moisture and cumulative GDD forward that many consecutive
    days of the chosen condition (via project_multi_day_weather) before the real recompute runs -
    "3 sunny days in a row" measurably dries the soil through evapotranspiration, where a single
    day mostly wouldn't. Only applies when a full condition (temp+humidity+rainfall+solar) is
    given; a partial override (e.g. rainfall only) is treated as a single-field tweak as before.
    """
    farm = await _get_farm_with_plots(farm_id, db)

    overrides = {
        "tempOverrideC": request_data.temp_override_c,
        "humidityOverridePct": request_data.humidity_override_pct,
        "rainfallOverrideMm": request_data.rainfall_override_mm,
        "solarOverrideMjM2": request_data.solar_override_mj_m2,
    }
    override_keys = (*overrides.keys(), "gddOverride", "soilMoistureOverridePct")

    for plot in farm.plots:
        crop_details = dict(plot.crop_details or {})
        if request_data.clear:
            for key in override_keys:
                crop_details.pop(key, None)
        else:
            for key, value in overrides.items():
                if value is not None:
                    crop_details[key] = value

            # Multi-day mode: project soil moisture and cumulative GDD forward `days` days of
            # this held-constant condition, starting from the plot's last computed state (not
            # from scratch) - so picking Sunny on an already-dry plot dries it further rather
            # than resetting to some arbitrary baseline every time. Only meaningful when at least
            # temp/humidity/rainfall/solar are all present (a partial override, e.g. only
            # rainfall, skips the projection and lets ai_computation.py's per-field override
            # logic handle it as before).
            have_full_condition = all(
                v is not None for v in (
                    request_data.temp_override_c, request_data.humidity_override_pct,
                    request_data.rainfall_override_mm, request_data.solar_override_mj_m2,
                )
            )
            if have_full_condition:
                existing_agronomy = ((plot.plot_metadata or {}).get("ai") or {}).get("agronomy") or {}
                starting_soil_moisture_pct = (existing_agronomy.get("soilMoisture") or 0.4) * 100.0
                starting_cumulative_gdd = existing_agronomy.get("cumulativeGdd") or 0.0

                projected = project_multi_day_weather(
                    starting_soil_moisture_pct=starting_soil_moisture_pct,
                    starting_cumulative_gdd=starting_cumulative_gdd,
                    days=request_data.days,
                    temp_c=request_data.temp_override_c,
                    humidity_pct=request_data.humidity_override_pct,
                    rainfall_mm_per_day=request_data.rainfall_override_mm,
                    solar_mj_m2=request_data.solar_override_mj_m2,
                )
                crop_details["soilMoistureOverridePct"] = projected["soilMoisturePct"]
                crop_details["gddOverride"] = projected["cumulativeGdd"]
        plot.crop_details = crop_details

    plot_ids = [plot.id for plot in farm.plots]
    await db.commit()

    # compute_plot_ai_data manages its own DB session and persists directly, so each call here
    # must be awaited (not a BackgroundTasks fire-and-forget like plot creation uses) - the
    # response needs the freshly recomputed numbers, not a fire-and-forget commitment to update
    # them eventually.
    from app.services.ai_computation import compute_plot_ai_data
    for plot_id in plot_ids:
        await compute_plot_ai_data(plot_id)

    # compute_plot_ai_data wrote plot_metadata through a SEPARATE session per plot. This
    # request's own `db` session still has the original `farm.plots` objects in its identity
    # map from the _get_farm_with_plots() call above, and a plain re-SELECT does not overwrite
    # already-loaded attributes on identity-mapped objects (and expire_on_commit=False means our
    # own earlier commit didn't invalidate them either) - without an explicit refresh here, the
    # response would silently serialize the pre-recompute plot_metadata.
    for plot in farm.plots:
        await db.refresh(plot)

    return build_unity_computed_payload(farm)


@router.get("/{farm_id}/full")
async def get_unity_farm_full(
    farm_id: int,
    db: AsyncSession = Depends(get_db),
):
    """
    Return structural and computed payloads together for clients that request both.
    """
    farm = await _get_farm_with_plots(farm_id, db)
    return build_unity_full_payload(farm)
