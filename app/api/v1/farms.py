from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from typing import List
from sqlalchemy.orm import selectinload
import uuid

from app.core.database import get_db
from app.models import Farm, Plot, User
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
        name=farm_data.name,
        location_lat=farm_data.location_lat,
        location_lng=farm_data.location_lng,
        address=farm_data.address,
        total_area_sqm=farm_data.total_area_sqm,
    )
    
    db.add(new_farm)
    await db.commit()
    await db.refresh(new_farm)
    
 
    result = await db.execute(
        select(Farm)
        .options(selectinload(Farm.plots))
        .where(Farm.id == new_farm.id)
    )
    new_farm = result.scalar_one()
    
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
async def update_farm(
    farm_id: int,
    farm_data: FarmCreate,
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
    
    # Update fields
    farm.name = farm_data.name
    farm.location_lat = farm_data.location_lat
    farm.location_lng = farm_data.location_lng
    farm.address = farm_data.address
    farm.total_area_sqm = farm_data.total_area_sqm
    
    await db.commit()
    await db.refresh(farm)
    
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
    
    await db.delete(farm)
    await db.commit()
    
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
    
    # Exclude user_id since it's not a Plot column
    plot_dict = plot_data.model_dump(exclude={'user_id'})
    
    new_plot = Plot(
        farm_id=farm_id,
        **plot_dict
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
