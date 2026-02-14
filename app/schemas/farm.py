from pydantic import BaseModel, Field
from typing import Optional, List, Dict
from datetime import datetime
from app.models.plot import SoilType, CropType


#Plot Schemas

class PlotBase(BaseModel):
    """Base plot schema"""
    plot_identifier: str = Field(..., description="Plot ID (e.g., 'A1', 'B2')")
    soil_type: SoilType = SoilType.LOAMY
    area_sqm: float = Field(..., gt=0, description="Plot area in square meters")
    crop_type: CropType = CropType.NONE
    planting_date: Optional[datetime] = None
    expected_harvest_date: Optional[datetime] = None
    position_x: float = 0.0
    position_y: float = 0.0
    position_z: float = 0.0
    plot_metadata: Optional[Dict] = Field(default_factory=dict)


class PlotCreate(PlotBase):
    """Schema for creating a new plot"""
    user_id: int = Field(..., description="ID of the user who owns the farm")


class PlotUpdate(BaseModel):
    """Schema for updating a plot"""
    plot_identifier: Optional[str] = None
    soil_type: Optional[SoilType] = None
    area_sqm: Optional[float] = Field(None, gt=0)
    crop_type: Optional[CropType] = None
    planting_date: Optional[datetime] = None
    expected_harvest_date: Optional[datetime] = None
    position_x: Optional[float] = None
    position_y: Optional[float] = None
    position_z: Optional[float] = None
    extra_metadata: Optional[Dict] = None


class PlotResponse(PlotBase):
    """Schema for plot responses"""
    id: int
    farm_id: int
    created_at: datetime
    updated_at: Optional[datetime]
    
    class Config:
        from_attributes = True


# Farm Schemas 

class FarmBase(BaseModel):
    """Base farm schema"""
    name: str = Field(..., min_length=1, max_length=255)
    location_lat: Optional[float] = Field(None, ge=-90, le=90, description="Latitude")
    location_lng: Optional[float] = Field(None, ge=-180, le=180, description="Longitude")
    address: Optional[str] = None
    total_area_sqm: Optional[float] = Field(None, gt=0)


class FarmCreate(FarmBase):
    """Schema for creating a new farm"""
    user_id: int = Field(..., description="ID of the user who owns this farm")


class FarmUpdate(BaseModel):
    """Schema for updating a farm"""
    name: Optional[str] = Field(None, min_length=1, max_length=255)
    location_lat: Optional[float] = Field(None, ge=-90, le=90)
    location_lng: Optional[float] = Field(None, ge=-180, le=180)
    address: Optional[str] = None
    total_area_sqm: Optional[float] = Field(None, gt=0)


class FarmResponse(FarmBase):
    """Schema for farm responses"""
    id: int
    user_id: int
    created_at: datetime
    updated_at: Optional[datetime]
    plots: List[PlotResponse] = []  # Include plots in response
    
    class Config:
        from_attributes = True


class FarmSummary(FarmBase):
    """Schema for farm list (without plots)"""
    id: int
    user_id: int
    created_at: datetime
    
    class Config:
        from_attributes = True
