import gc
import cv2

from models.detection.detect_corn import load_model, detect_corn_debug
from models.classification.hybrid_symptom_classifier import predict_symptom_image
from models.classification.insect_classifier import predict_insect_image


# =============================
# DETECTION — lazy-loaded singleton
# =============================
DETECTOR_MODEL_PATH = "models/detection/corn_detector.pt"
_detector_model = None


def _get_detector():
    global _detector_model
    if _detector_model is None:
        _detector_model = load_model(DETECTOR_MODEL_PATH)
    return _detector_model


def run_detection(image_path: str) -> dict:
    result = detect_corn_debug(image_path, _get_detector())
    gc.collect()
    return result


def save_crop_temporarily(crop, output_path="temp_crop.jpg"):
    if crop is None or getattr(crop, "size", 0) == 0:
        raise ValueError("Crop is empty or None.")

    crop_bgr = cv2.cvtColor(crop, cv2.COLOR_RGB2BGR)
    cv2.imwrite(output_path, crop_bgr)
    return output_path


# =============================
# CLASSIFICATION
# =============================
def predict_symptom(image_path: str) -> dict:
    result = predict_symptom_image(image_path)
    gc.collect()
    return result


def predict_insect(image_path: str) -> dict:
    result = predict_insect_image(image_path)
    gc.collect()
    return result