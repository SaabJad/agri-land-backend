from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from typing import List
from sqlalchemy.orm import selectinload
from sqlalchemy.orm.attributes import flag_modified

from app.core.database import get_db
from app.models import Farm, Plot, User
from app.services.cache_service import invalidate_farm_context_cache
from app.services.farm_identifier_service import ensure_farm_identifier
from app.services.farm_mutation_service import apply_farm_update, apply_plot_update
from app.services.plot_layout_service import compute_next_plot_position, repack_positions
from app.schemas import (
    FarmCreate,
    FarmUpdate,
    FarmResponse,
    FarmSummary,
    PlotCreate,
    PlotUpdate,
    PlotResponse,
)

router = APIRouter(prefix="/farms", tags=["Farms"])

@router.post("/", response_model=FarmResponse, status_code=status.HTTP_201_CREATED)
async def create_farm(
    farm_data: FarmCreate,
    db: AsyncSession = Depends(get_db)
):
    """Create a new farm"""
    
    # Verify user exists
    result = await db.execute(
        select(User).where(User.id == farm_data.user_id)
    )
    user = result.scalar_one_or_none()
    
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"User with id {farm_data.user_id} not found"
        )
    
    new_farm = Farm(
        user_id=farm_data.user_id,
        farm_identifier=farm_data.farm_identifier,
        name=farm_data.name,
        location_lat=farm_data.location_lat,
        location_lng=farm_data.location_lng,
        country=farm_data.country,
        region=farm_data.region,
        district=farm_data.district,
        width=farm_data.width,
        length=farm_data.length,
        dimension_unit=farm_data.dimension_unit,
        default_soil=farm_data.default_soil,
    )
    
    db.add(new_farm)
    await db.flush()
    ensure_farm_identifier(new_farm)
    await db.commit()
    await db.refresh(new_farm)
    
 
    result = await db.execute(
        select(Farm)
        .options(selectinload(Farm.plots))
        .where(Farm.id == new_farm.id)
    )
    new_farm = result.scalar_one()
    await invalidate_farm_context_cache(user_id=new_farm.user_id, farm_id=new_farm.id)
    
    return new_farm


@router.get("/", response_model=List[FarmSummary])
async def get_farms(
    skip: int = 0,
    limit: int = 100,
    db: AsyncSession = Depends(get_db)
):
 
   # Get all farms for the current user.
    

    result = await db.execute(select(Farm).offset(skip).limit(limit))
    farms = result.scalars().all()
    return farms


@router.get("/{farm_id}", response_model=FarmResponse)
async def get_farm(
    farm_id: int,
    db: AsyncSession = Depends(get_db)
):
    """Get farm by ID"""
    
    result = await db.execute(
        select(Farm)
        .options(selectinload(Farm.plots))
        .where(Farm.id == farm_id)
    )
    farm = result.scalar_one_or_none()
    
    if not farm:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Farm with id {farm_id} not found"
        )
    
    return farm


@router.put("/{farm_id}", response_model=FarmResponse)
@router.patch("/{farm_id}", response_model=FarmResponse)
async def update_farm(
    farm_id: int,
    farm_data: FarmUpdate,
    db: AsyncSession = Depends(get_db)
):
    """Update farm"""
    
    result = await db.execute(
        select(Farm)
        .options(selectinload(Farm.plots))
        .where(Farm.id == farm_id)
    )
    farm = result.scalar_one_or_none()
    
    if not farm:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Farm with id {farm_id} not found"
        )
    
    apply_farm_update(farm, farm_data.model_dump(exclude_unset=True))
    
    await db.commit()
    await db.refresh(farm)
    await invalidate_farm_context_cache(user_id=farm.user_id, farm_id=farm.id)
    
    return farm


@router.delete("/{farm_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_farm(
    farm_id: int,
    db: AsyncSession = Depends(get_db)
):
    """Delete farm"""
    
    result = await db.execute(
        select(Farm).where(Farm.id == farm_id)
    )
    farm = result.scalar_one_or_none()
    
    if not farm:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Farm with id {farm_id} not found"
        )
    
    cache_user_id = farm.user_id
    cache_farm_id = farm.id
    await db.delete(farm)
    await db.commit()
    await invalidate_farm_context_cache(user_id=cache_user_id, farm_id=cache_farm_id)
    
    # Return None for 204 response
    return None

# Plot Endpoints 

@router.post("/{farm_id}/plots", response_model=PlotResponse, status_code=status.HTTP_201_CREATED)
async def create_plot(
    farm_id: int,
    plot_data: PlotCreate,
    db: AsyncSession = Depends(get_db)
):
    """
    Create a new plot within a farm.
    """
    # Verify farm exists
    result = await db.execute(
        select(Farm).where(Farm.id == farm_id)
    )
    farm = result.scalar_one_or_none()
    
    if not farm:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Farm with id {farm_id} not found"
        )
        
    # Verify user owns the farm
    if farm.user_id != plot_data.user_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Farm {farm_id} does not belong to user {plot_data.user_id}"
        )
    
    # Exclude user_id since it's not a Plot column. position_x/y/z are excluded too: farmers are
    # never asked for a plot's position, so whatever (if anything) a client sent there is
    # ignored in favor of the auto-packed position computed below.
    plot_dict = plot_data.model_dump(exclude={'user_id', 'position_x', 'position_y', 'position_z'})

    position_x, position_y, position_z = await compute_next_plot_position(
        db, farm, plot_data.width or 0.0, plot_data.length or 0.0
    )

    new_plot = Plot(
        farm_id=farm_id,
        external_plot_id=plot_data.plot_identifier,
        position_x=position_x,
        position_y=position_y,
        position_z=position_z,
        **plot_dict
    )
    
    db.add(new_plot)
    await db.commit()
    await db.refresh(new_plot)
    await invalidate_farm_context_cache(user_id=farm.user_id, farm_id=farm.id, plot_id=new_plot.id)
    
    return new_plot


@router.get("/{farm_id}/plots", response_model=List[PlotResponse])
async def get_plots(
    farm_id: int,
    db: AsyncSession = Depends(get_db)
):
    """
    Get all plots for a specific farm.
    """
    result = await db.execute(
        select(Plot).where(Plot.farm_id == farm_id)
    )
    plots = result.scalars().all()
    return plots


@router.post("/{farm_id}/plots/repack", response_model=List[PlotResponse])
async def repack_plots(
    farm_id: int,
    db: AsyncSession = Depends(get_db)
):
    """
    One-time fix-up for farms whose plots were created before PLOT_MARGIN was last changed -
    their saved positions still reflect whatever margin was in effect at creation time, not the
    current one. Re-derives every plot's position from scratch (in original creation order)
    using compute_next_plot_position's same packing rule via repack_positions, then saves them.
    Safe to re-run any time the margin changes again.
    """
    farm = await db.get(Farm, farm_id)
    if not farm:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Farm with id {farm_id} not found"
        )

    result = await db.execute(
        select(Plot).where(Plot.farm_id == farm_id).order_by(Plot.id)
    )
    plots = result.scalars().all()

    new_positions = repack_positions(list(plots), farm.width or 0.0)

    for plot, (x, y, z) in zip(plots, new_positions):
        plot.position_x = x
        plot.position_y = y
        plot.position_z = z

    await db.commit()
    for plot in plots:
        await db.refresh(plot)

    await invalidate_farm_context_cache(user_id=farm.user_id, farm_id=farm.id, plot_id=None)

    return plots


@router.get("/{farm_id}/plots/{plot_id}", response_model=PlotResponse)
async def get_plot(
    farm_id: int,
    plot_id: int,
    db: AsyncSession = Depends(get_db)
):
    """
    Get a specific plot by ID.
    """
    result = await db.execute(
        select(Plot).where(Plot.id == plot_id, Plot.farm_id == farm_id)
    )
    plot = result.scalar_one_or_none()
    
    if not plot:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Plot with id {plot_id} not found in farm {farm_id}"
        )
    
    return plot


@router.put("/{farm_id}/plots/{plot_id}", response_model=PlotResponse)
@router.patch("/{farm_id}/plots/{plot_id}", response_model=PlotResponse)
async def update_plot(
    farm_id: int,
    plot_id: int,
    plot_data: PlotUpdate,
    db: AsyncSession = Depends(get_db)
):
    """
    Update a plot's details.
    """
    result = await db.execute(
        select(Plot)
        .options(selectinload(Plot.farm))
        .where(Plot.id == plot_id, Plot.farm_id == farm_id)
    )
    plot = result.scalar_one_or_none()
    
    if not plot:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Plot with id {plot_id} not found in farm {farm_id}"
        )
    
    apply_plot_update(plot, plot_data.model_dump(exclude_unset=True))
    
    await db.commit()
    await db.refresh(plot)
    await invalidate_farm_context_cache(user_id=plot.farm.user_id if getattr(plot, "farm", None) else None, farm_id=farm_id, plot_id=plot.id)
    
    return plot


@router.post("/{farm_id}/plots/{plot_id}/mark-treatment-done")
async def mark_treatment_done(
    farm_id: int,
    plot_id: int,
    db: AsyncSession = Depends(get_db),
):
    """Mark this plot's active treatment plan as resolved so it no longer appears in the schedule.
    Sets chatbot_memory.lastRecommendation.resolved = True persistently in the DB."""
    result = await db.execute(
        select(Plot).where(Plot.id == plot_id, Plot.farm_id == farm_id)
    )
    plot = result.scalar_one_or_none()
    if not plot:
        raise HTTPException(status_code=404, detail="Plot not found")

    metadata = dict(plot.plot_metadata or {})
    chatbot_memory = dict(metadata.get("chatbot_memory") or {})
    last_rec = chatbot_memory.get("lastRecommendation")
    if isinstance(last_rec, dict):
        chatbot_memory["lastRecommendation"] = {**last_rec, "resolved": True}
        metadata["chatbot_memory"] = chatbot_memory
        plot.plot_metadata = metadata
        flag_modified(plot, "plot_metadata")
        await db.commit()

    return {"ok": True}


@router.delete("/{farm_id}/plots/{plot_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_plot(
    farm_id: int,
    plot_id: int,
    db: AsyncSession = Depends(get_db)
):
    """
    Delete a plot.
    """
    result = await db.execute(
        select(Plot)
        .options(selectinload(Plot.farm))
        .where(Plot.id == plot_id, Plot.farm_id == farm_id)
    )
    plot = result.scalar_one_or_none()
    
    if not plot:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Plot with id {plot_id} not found in farm {farm_id}"
        )
    
    cache_plot_id = plot.id
    cache_user_id = plot.farm.user_id if getattr(plot, "farm", None) else None
    await db.delete(plot)
    await db.commit()
    await invalidate_farm_context_cache(user_id=cache_user_id, farm_id=farm_id, plot_id=cache_plot_id)
    
    return None
