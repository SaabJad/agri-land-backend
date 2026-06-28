from pydantic import BaseModel, Field, model_validator
from typing import Optional, List, Dict, Any
from datetime import datetime

# Plot Schemas

class PlotBase(BaseModel):
    """Base plot schema"""
    plot_identifier: Optional[str] = Field(None, alias="plotId", description="Plot ID (e.g., 'A1', 'B2')")
    soil_details: Optional[Dict] = Field(None, alias="soil")
    width: Optional[float] = 0.0
    length: Optional[float] = 0.0
    dimension_unit: Optional[str] = "m"
    crop_details: Optional[Dict] = Field(None, alias="crop")
    status: Optional[str] = "active"
    position_x: float = 0.0
    position_y: float = 0.0
    position_z: float = 0.0
    plot_metadata: Optional[Dict] = Field(default_factory=dict)

    @model_validator(mode='before')
    @classmethod
    def parse_nested_fields(cls, values: Any) -> Any:
        if isinstance(values, dict):
            if "dimensions" in values and isinstance(values["dimensions"], dict):
                dims = values.pop("dimensions")
                values["width"] = dims.get("width", values.get("width", 0.0))
                values["length"] = dims.get("length", values.get("length", 0.0))
                values["dimension_unit"] = dims.get("unit", values.get("dimension_unit", "m"))
            
            if "position" in values and isinstance(values["position"], dict):
                pos = values.pop("position")
                values["position_x"] = pos.get("x", values.get("position_x", 0.0))
                values["position_y"] = pos.get("y", values.get("position_y", 0.0))
                values["position_z"] = pos.get("z", values.get("position_z", 0.0))
        return values

    class Config:
        populate_by_name = True


class PlotCreate(PlotBase):
    """Schema for creating a new plot"""
    user_id: int = Field(..., description="ID of the user who owns the farm")


class PlotUpdate(BaseModel):
    """Schema for updating a plot"""
    plot_identifier: Optional[str] = Field(None, alias="plotId")
    soil_details: Optional[Dict] = Field(None, alias="soil")
    width: Optional[float] = None
    length: Optional[float] = None
    dimension_unit: Optional[str] = None
    crop_details: Optional[Dict] = Field(None, alias="crop")
    status: Optional[str] = None
    position_x: Optional[float] = None
    position_y: Optional[float] = None
    position_z: Optional[float] = None
    plot_metadata: Optional[Dict] = None
    
    @model_validator(mode='before')
    @classmethod
    def parse_nested_fields(cls, values: Any) -> Any:
        if isinstance(values, dict):
            if "dimensions" in values and isinstance(values["dimensions"], dict):
                dims = values.pop("dimensions")
                if "width" in dims: values["width"] = dims["width"]
                if "length" in dims: values["length"] = dims["length"]
                if "unit" in dims: values["dimension_unit"] = dims["unit"]
            
            if "position" in values and isinstance(values["position"], dict):
                pos = values.pop("position")
                if "x" in pos: values["position_x"] = pos["x"]
                if "y" in pos: values["position_y"] = pos["y"]
                if "z" in pos: values["position_z"] = pos["z"]
        return values

    class Config:
        populate_by_name = True


class PlotResponse(PlotBase):
    """Schema for plot responses"""
    id: int
    farm_id: int
    created_at: datetime
    updated_at: Optional[datetime]
    
    class Config:
        from_attributes = True
        populate_by_name = True


# Farm Schemas 

class FarmBase(BaseModel):
    """Base farm schema"""
    farm_identifier: Optional[str] = Field(None, alias="farmId", description="External Farm ID")
    name: str = Field(..., min_length=1, max_length=255)
    country: Optional[str] = None
    region: Optional[str] = None
    district: Optional[str] = None
    location_lat: Optional[float] = Field(None, ge=-90, le=90, description="Latitude")
    location_lng: Optional[float] = Field(None, ge=-180, le=180, description="Longitude")
    width: Optional[float] = 0.0
    length: Optional[float] = 0.0
    dimension_unit: Optional[str] = "m"
    default_soil: Optional[Dict] = Field(None, alias="defaultSoil")
    raw_input_json: Optional[Dict] = Field(default_factory=dict)

    @model_validator(mode='before')
    @classmethod
    def parse_nested_fields(cls, values: Any) -> Any:
        if isinstance(values, dict):
            if "location" in values and isinstance(values["location"], dict):
                loc = values.pop("location")
                values["country"] = loc.get("country", values.get("country"))
                values["region"] = loc.get("region", values.get("region"))
                values["district"] = loc.get("district", values.get("district"))
                values["location_lat"] = loc.get("latitude", values.get("location_lat"))
                values["location_lng"] = loc.get("longitude", values.get("location_lng"))
            
            if "dimensions" in values and isinstance(values["dimensions"], dict):
                dims = values.pop("dimensions")
                values["width"] = dims.get("width", values.get("width", 0.0))
                values["length"] = dims.get("length", values.get("length", 0.0))
                values["dimension_unit"] = dims.get("unit", values.get("dimension_unit", "m"))
        return values

    class Config:
        populate_by_name = True


class FarmCreate(FarmBase):
    """Schema for creating a new farm"""
    user_id: int = Field(..., description="ID of the user who owns this farm")

    # Required here (FarmBase/FarmUpdate leave it Optional) - location belongs to the farm, not
    # any individual plot, so it must be captured exactly once, at farm creation. Without it,
    # compute_plot_ai_data() can't fetch real NASA POWER weather for any plot in this farm and
    # falls back to random placeholder weather/growth-stage data for every one of them.
    location_lat: float = Field(..., ge=-90, le=90, description="Latitude (required)")
    location_lng: float = Field(..., ge=-180, le=180, description="Longitude (required)")


class FarmUpdate(BaseModel):
    """Schema for updating a farm"""
    farm_identifier: Optional[str] = Field(None, alias="farmId")
    name: Optional[str] = Field(None, min_length=1, max_length=255)
    country: Optional[str] = None
    region: Optional[str] = None
    district: Optional[str] = None
    location_lat: Optional[float] = Field(None, ge=-90, le=90)
    location_lng: Optional[float] = Field(None, ge=-180, le=180)
    width: Optional[float] = None
    length: Optional[float] = None
    dimension_unit: Optional[str] = None
    default_soil: Optional[Dict] = Field(None, alias="defaultSoil")
    
    @model_validator(mode='before')
    @classmethod
    def parse_nested_fields(cls, values: Any) -> Any:
        if isinstance(values, dict):
            if "location" in values and isinstance(values["location"], dict):
                loc = values.pop("location")
                if "country" in loc: values["country"] = loc["country"]
                if "region" in loc: values["region"] = loc["region"]
                if "district" in loc: values["district"] = loc["district"]
                if "latitude" in loc: values["location_lat"] = loc["latitude"]
                if "longitude" in loc: values["location_lng"] = loc["longitude"]
            
            if "dimensions" in values and isinstance(values["dimensions"], dict):
                dims = values.pop("dimensions")
                if "width" in dims: values["width"] = dims["width"]
                if "length" in dims: values["length"] = dims["length"]
                if "unit" in dims: values["dimension_unit"] = dims["unit"]
        return values

    class Config:
        populate_by_name = True


class FarmResponse(FarmBase):
    """Schema for farm responses"""
    id: int
    user_id: int
    created_at: datetime
    updated_at: Optional[datetime]
    plots: List[PlotResponse] = []  # Include plots in response
    
    class Config:
        from_attributes = True
        populate_by_name = True


class FarmSummary(FarmBase):
    """Schema for farm list (without plots)"""
    id: int
    user_id: int
    created_at: datetime
    
    class Config:
        from_attributes = True
        populate_by_name = True
