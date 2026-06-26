from fastapi import APIRouter
from app.api.v1 import ai, diagnosis, farms, irrigation, ml_predictions, notifications, unity_farms, users

api_router = APIRouter()

api_router.include_router(farms.router)
api_router.include_router(unity_farms.router)
api_router.include_router(users.router)
api_router.include_router(diagnosis.router)
api_router.include_router(ai.router)
api_router.include_router(ml_predictions.router)
api_router.include_router(irrigation.router)
api_router.include_router(notifications.router)

# Detection router requires cv2 + ultralytics (ML deps).
# In Docker (CRUD-only mode), these are not installed — skip gracefully.
try:
    from app.detection.router import router as detection_router
    api_router.include_router(detection_router)
except ImportError:
    pass
