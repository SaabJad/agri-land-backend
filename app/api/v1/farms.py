from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from typing import List

from app.core.database import get_db
from app.models import Farm, Plot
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


#Farm Endpoints

@router.post("/", response_model=FarmResponse, status_code=status.HTTP_201_CREATED)
async def create_farm(
    farm_data: FarmCreate,
    db: AsyncSession = Depends(get_db)
):

    # later on we have to be getting the userid from the jwt token
    user_id = 1  # given values here just for testing
    
    new_farm = Farm(
        user_id=user_id,
        name=farm_data.name,
        location_lat=farm_data.location_lat,
        location_lng=farm_data.location_lng,
        address=farm_data.address,
        total_area_sqm=farm_data.total_area_sqm,
    )
    
    db.add(new_farm)
    await db.commit()
    await db.refresh(new_farm)
    
    return new_farm


@router.get("/", response_model=List[FarmSummary])
async def get_farms(
    skip: int = 0,
    limit: int = 100,
    db: AsyncSession = Depends(get_db)
):
    """
    Get all farms for the current user.
    
     Note: Currently returns all farms but will be changed later to filter by user_id 
    """
   
    result = await db.execute(select(Farm).offset(skip).limit(limit))
    farms = result.scalars().all()
    return farms


@router.get("/{farm_id}", response_model=FarmResponse)
async def get_farm(
    farm_id: int,
    db: AsyncSession = Depends(get_db)
):
    """
    Get a specific farm by ID
    """
    result = await db.execute(
        select(Farm).where(Farm.id == farm_id)
    )
    farm = result.scalar_one_or_none()
    
    if not farm:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Farm with id {farm_id} not found"
        )
    
    return farm


@router.put("/{farm_id}", response_model=FarmResponse)
async def update_farm(
    farm_id: int,
    farm_data: FarmUpdate,
    db: AsyncSession = Depends(get_db)
):
    """
    Update a farm's details.
    """
    result = await db.execute(
        select(Farm).where(Farm.id == farm_id)
    )
    farm = result.scalar_one_or_none()
    
    if not farm:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Farm with id {farm_id} not found"
        )
    
    # Update only provided fields
    update_data = farm_data.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(farm, field, value)
    
    await db.commit()
    await db.refresh(farm)
    
    return farm


@router.delete("/{farm_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_farm(
    farm_id: int,
    db: AsyncSession = Depends(get_db)
):
    """
    Delete a farm (and all its plots via cascade).
    """
    result = await db.execute(
        select(Farm).where(Farm.id == farm_id)
    )
    farm = result.scalar_one_or_none()
    
    if not farm:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Farm with id {farm_id} not found"
        )
    
    await db.delete(farm)
    await db.commit()
    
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
    
    new_plot = Plot(
        farm_id=farm_id,
        **plot_data.model_dump()
    )
    
    db.add(new_plot)
    await db.commit()
    await db.refresh(new_plot)
    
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
        select(Plot).where(Plot.id == plot_id, Plot.farm_id == farm_id)
    )
    plot = result.scalar_one_or_none()
    
    if not plot:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Plot with id {plot_id} not found in farm {farm_id}"
        )
    
    # Update only provided fields
    update_data = plot_data.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(plot, field, value)
    
    await db.commit()
    await db.refresh(plot)
    
    return plot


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
        select(Plot).where(Plot.id == plot_id, Plot.farm_id == farm_id)
    )
    plot = result.scalar_one_or_none()
    
    if not plot:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Plot with id {plot_id} not found in farm {farm_id}"
        )
    
    await db.delete(plot)
    await db.commit()
    
    return None
