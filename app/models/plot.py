"""
Plot database model.
"""
import enum
from sqlalchemy import (
    Column,
    Integer,
    String,
    Float,
    DateTime,
    ForeignKey,
    Enum as SQLEnum,
    JSON
)
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from app.models.base import Base


class SoilType(str, enum.Enum):
    CLAY = "clay"
    SANDY = "sandy"
    LOAMY = "loamy"
    SILTY = "silty"
    PEATY = "peaty"
    CHALKY = "chalky"


class CropType(str, enum.Enum):
    TOMATO = "tomato"
    CUCUMBER = "cucumber"
    LETTUCE = "lettuce"
    PEPPER = "pepper"
    WHEAT = "wheat"
    CORN = "corn"
    POTATO = "potato"
    NONE = "none"


class Plot(Base):
    __tablename__ = "plots"

    id = Column(Integer, primary_key=True, index=True)

    farm_id = Column(
        Integer,
        ForeignKey("farms.id", ondelete="CASCADE"),
        nullable=False
    )

    plot_identifier = Column(String(50), nullable=False)
    external_plot_id = Column(String(255), unique=True, index=True, nullable=True)

    soil_details = Column(JSON, default={})
    
    dimension_unit = Column(String(20), default="m")
    width = Column(Float, nullable=True)
    length = Column(Float, nullable=True)

    status = Column(String(50), nullable=True, default="active")

    crop_details = Column(JSON, default={})

    position_x = Column(Float, default=0.0)
    position_y = Column(Float, default=0.0)
    position_z = Column(Float, default=0.0)

    plot_metadata = Column(JSON, default={})

    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    farm = relationship("Farm", back_populates="plots")

    def __repr__(self):
        return f"<Plot id={self.id} identifier={self.plot_identifier}>"