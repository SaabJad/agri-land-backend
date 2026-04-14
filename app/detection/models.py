import uuid
from sqlalchemy import Column, String, Boolean, Float, JSON, DateTime, Integer, ForeignKey
from sqlalchemy.sql import func
from app.models.base import Base

class DetectionLog(Base):
    __tablename__ = "detection_logs"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()), index=True)
    image_filename = Column(String(255), nullable=True)
    is_corn = Column(Boolean, default=False, nullable=False)
    confidence = Column(Float, nullable=True)
    bbox_x1 = Column(Float, nullable=True)
    bbox_y1 = Column(Float, nullable=True)
    bbox_x2 = Column(Float, nullable=True)
    bbox_y2 = Column(Float, nullable=True)
    classification_result = Column(JSON, nullable=True)
    error_message = Column(String(500), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=True)
