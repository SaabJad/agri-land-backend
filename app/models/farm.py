"""
Farm database model.
"""
from sqlalchemy import Column, Integer, String, Float, DateTime, ForeignKey
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from app.models.base import Base


class Farm(Base):
    __tablename__ = "farms"

    id = Column(Integer, primary_key=True, index=True)

    user_id = Column(
        Integer,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False
    )

    name = Column(String(255), nullable=False)
    location_lat = Column(Float)
    location_lng = Column(Float)
    address = Column(String(500))
    total_area_sqm = Column(Float)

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