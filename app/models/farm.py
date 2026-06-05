"""
Farm database model.
"""
from sqlalchemy import Column, Integer, String, Float, DateTime, ForeignKey, JSON
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from app.models.base import Base


class Farm(Base):
    __tablename__ = "farms"

    id = Column(Integer, primary_key=True, index=True)
    farm_identifier = Column(String(255), unique=True, index=True, nullable=False)

    user_id = Column(
        Integer,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False
    )

    name = Column(String(255), nullable=False)
    
    # Location
    country = Column(String(100), nullable=True)
    region = Column(String(100), nullable=True)
    district = Column(String(100), nullable=True)
    location_lat = Column(Float)
    location_lng = Column(Float)
    
    # Dimensions
    width = Column(Float, nullable=True)
    length = Column(Float, nullable=True)
    dimension_unit = Column(String(20), default="m")
    
    # JSON Data
    default_soil = Column(JSON, default={})
    raw_input_json = Column(JSON, default={})

    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    owner = relationship("User", back_populates="farms")
    plots = relationship(
        "Plot",
        back_populates="farm",
        cascade="all, delete-orphan"
    )

    def __repr__(self):
        return f"<Farm id={self.id} name={self.name}>"
