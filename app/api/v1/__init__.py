from fastapi import APIRouter
from app.api.v1 import farms, users

api_router = APIRouter()

api_router.include_router(farms.router)
api_router.include_router(users.router)

# Detection router requires cv2 + ultralytics (ML deps).
# In Docker (CRUD-only mode), these are not installed — skip gracefully.
try:
    from app.detection.router import router as detection_router
    api_router.include_router(detection_router)
except ImportError:
    pass
