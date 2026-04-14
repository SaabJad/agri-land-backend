import os
import logging
from .config import MODEL_PATH, CONFIDENCE_THRESHOLD, DETECTOR_INPUT_SIZE

logger = logging.getLogger(__name__)

# Lazy-load optional ML dependencies so the app starts even without them installed
try:
    import numpy as np
    import cv2
    from ultralytics import YOLO
    from .preprocessor import decode_and_preprocess, crop_corn_region
    _ML_AVAILABLE = True
except ImportError as e:
    logger.warning(f"ML dependencies not installed ({e}). Detection endpoint will be unavailable.")
    _ML_AVAILABLE = False

# Load model once at startup — not per request
model = None
if _ML_AVAILABLE and os.path.exists(MODEL_PATH):
    try:
        model = YOLO(MODEL_PATH)
        logger.info(f"Loaded YOLO model from {MODEL_PATH}")
    except Exception as e:
        logger.error(f"Failed to load YOLO model: {e}")
elif _ML_AVAILABLE:
    logger.warning(f"Model weights not found at {MODEL_PATH}. Detection will return errors until trained.")

def run_detection(image_bytes: bytes) -> dict:
    if not _ML_AVAILABLE:
        return {
            "is_corn": False,
            "detection": None,
            "crop": None,
            "error": "ML dependencies (cv2, ultralytics) not installed in this environment."
        }
    if model is None:
        return {
            "is_corn": False,
            "detection": None,
            "crop": None,
            "error": "Model weights missing. Please run train.py first."
        }

    # Decode original image to get its true dimensions for coordinate scaling
    nparr = np.frombuffer(image_bytes, np.uint8)
    orig_img = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
    orig_h, orig_w = orig_img.shape[:2]
    det_w, det_h = DETECTOR_INPUT_SIZE  # 640, 640

    preprocessed = decode_and_preprocess(image_bytes)
    results = model(preprocessed)

    detections = []
    for result in results:
        for box in result.boxes:
            conf = float(box.conf[0])
            label = model.names[int(box.cls[0])]
            if conf >= CONFIDENCE_THRESHOLD:
                # Coordinates are relative to the 640x640 input — scale to original
                x1, y1, x2, y2 = box.xyxy[0].tolist()
                x1 = x1 / det_w * orig_w
                y1 = y1 / det_h * orig_h
                x2 = x2 / det_w * orig_w
                y2 = y2 / det_h * orig_h
                detections.append({
                    "label": label,
                    "confidence": conf,
                    "bbox": {"x1": x1, "y1": y1, "x2": x2, "y2": y2}
                })

    if not detections:
        return {"is_corn": False, "detection": None, "crop": None}

    best = max(detections, key=lambda d: d["confidence"])
    crop = crop_corn_region(image_bytes, best["bbox"])

    return {
        "is_corn": True,
        "detection": best,
        "crop": crop
    }
