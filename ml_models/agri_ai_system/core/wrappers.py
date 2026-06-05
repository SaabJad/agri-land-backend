import cv2

from models.detection.detect_corn import load_model, detect_corn_debug
from models.classification.hybrid_symptom_classifier import predict_symptom_image
from models.classification.insect_classifier import predict_insect_image


# =============================
# DETECTION
# =============================
DETECTOR_MODEL_PATH = "models/detection/corn_detector.pt"
detector_model = load_model(DETECTOR_MODEL_PATH)


def run_detection(image_path: str) -> dict:
    return detect_corn_debug(image_path, detector_model)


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
    return predict_symptom_image(image_path)


def predict_insect(image_path: str) -> dict:
    return predict_insect_image(image_path)