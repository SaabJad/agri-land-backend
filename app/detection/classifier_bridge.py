import cv2
import numpy as np
import httpx
from .config import (
    CLASSIFIER_INPUT_SIZE,
    CLASSIFIER_NORMALIZATION_MEAN,
    CLASSIFIER_NORMALIZATION_STD,
    CLASSIFIER_ENDPOINT,
)

def preprocess_for_classifier(crop: np.ndarray) -> np.ndarray:
    resized = cv2.resize(crop, CLASSIFIER_INPUT_SIZE)
    processed = resized.astype(np.float32) / 255.0
    mean = np.array(CLASSIFIER_NORMALIZATION_MEAN)
    std  = np.array(CLASSIFIER_NORMALIZATION_STD)
    processed = (processed - mean) / std
    return processed

async def send_to_classifier(crop: np.ndarray) -> dict:
    # Guard — endpoint not set yet
    if not CLASSIFIER_ENDPOINT:
        return {
            "status": "pending",
            "message": "Classifier not connected yet."
        }
    processed = preprocess_for_classifier(crop)
    payload = {"image": processed.tolist()}
    async with httpx.AsyncClient() as client:
        try:
            response = await client.post(CLASSIFIER_ENDPOINT, json=payload)
            response.raise_for_status()
            return response.json()
        except httpx.RequestError as e:
            return {"status": "error", "message": f"Network error interacting with classifier: {str(e)}"}
        except httpx.HTTPStatusError as e:
             return {"status": "error", "message": f"Classifier returned error status: {e.response.status_code}"}
