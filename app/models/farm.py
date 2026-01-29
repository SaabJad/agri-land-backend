"""
Farm and Plot database models.

Team Note: These models represent the farm structure:
- Farm: A collection of plots owned by a user
- Plot: Individual farming area with crop and sensor data
"""
from sqlalchemy import Column, Integer, String, Float, DateTime, ForeignKey, Enum as SQLEnum, JSON
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
import enum

from app.core.database import Base


class SoilType(str, enum.Enum):
    """Soil type enumeration"""
    CLAY = "clay"
    SANDY = "sandy"
    LOAMY = "loamy"
    SILTY = "silty"
    PEATY = "peaty"
    CHALKY = "chalky"


class CropType(str, enum.Enum):
    """Crop type enumeration (expandable)"""
    TOMATO = "tomato"
    CUCUMBER = "cucumber"
    LETTUCE = "lettuce"
    PEPPER = "pepper"
    WHEAT = "wheat"
    CORN = "corn"
    POTATO = "potato"
    NONE = "none"  # For fallow plots


class Farm(Base):
    """
    Farm model representing a farmer's land.
    
    Relationships:
        - owner: The user who owns this farm
        - plots: Individual plots within this farm
    """
    __tablename__ = "farms"
    
    # Primary Key
    id = Column(Integer, primary_key=True, index=True)
    
    # Foreign Key
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    
    # Farm Details
    name = Column(String(255), nullable=False)
    location_lat = Column(Float, nullable=True)  # Latitude for weather API
    location_lng = Column(Float, nullable=True)  # Longitude for weather API
    address = Column(String(500), nullable=True)
    total_area_sqm = Column(Float, nullable=True)  # Total area in square meters
    
    # Timestamps
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), onupdate=func.now(), nullable=True)
    
    # Relationships
    owner = relationship("User", back_populates="farms")
    plots = relationship("Plot", back_populates="farm", cascade="all, delete-orphan")
    
    def __repr__(self):
        return f"<Farm(id={self.id}, name='{self.name}', user_id={self.user_id})>"


class Plot(Base):
    """
    Plot model representing an individual farming area within a farm.
    
    Team Note: This is the core entity for simulation and AI recommendations.
    Each plot has:
    - Physical properties (soil type, position)
    - Current crop
    - Real-time state (tracked in plot_states table - Week 2)
    """
    __tablename__ = "plots"
    
    # Primary Key
    id = Column(Integer, primary_key=True, index=True)
    
    # Foreign Key
    farm_id = Column(Integer, ForeignKey("farms.id", ondelete="CASCADE"), nullable=False)
    
    # Plot Identification
    plot_identifier = Column(String(50), nullable=False)  # e.g., "A1", "B2"
    
    # Physical Properties
    soil_type = Column(SQLEnum(SoilType), nullable=False, default=SoilType.LOAMY)
    area_sqm = Column(Float, nullable=False)  # Plot area in square meters
    
    # Current Crop
    crop_type = Column(SQLEnum(CropType), nullable=False, default=CropType.NONE)
    planting_date = Column(DateTime(timezone=True), nullable=True)
    expected_harvest_date = Column(DateTime(timezone=True), nullable=True)
    
    # 3D Position (for Unity visualization)
    position_x = Column(Float, default=0.0)
    position_y = Column(Float, default=0.0)
    position_z = Column(Float, default=0.0)
    
    # Additional metadata (flexible JSONB)
    # Example: {"irrigation_system": "drip", "notes": "Near water source"}
    metadata = Column(JSON, nullable=True, default={})
    
    # Timestamps
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), onupdate=func.now(), nullable=True)
    
    # Relationships
    farm = relationship("Farm", back_populates="plots")
    
    def __repr__(self):
        return f"<Plot(id={self.id}, identifier='{self.plot_identifier}', crop='{self.crop_type}')>"
