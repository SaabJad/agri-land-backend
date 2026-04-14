from pydantic import BaseModel
from datetime import datetime
from typing import Optional, Dict, Any

class BoundingBox(BaseModel):
    x1: float
    y1: float
    x2: float
    y2: float

class DetectionResponse(BaseModel):
    detection_id: str
    is_corn: bool
    confidence: Optional[float] = None
    bounding_box: Optional[BoundingBox] = None
    classification_result: Optional[Dict[str, Any]] = None
    message: str
    timestamp: datetime

class DetectionErrorResponse(BaseModel):
    is_corn: bool = False
    message: str = "No clear corn region detected."
    suggestion: str = "Please take a closer image of your corn crop."
