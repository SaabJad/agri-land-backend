import cv2
import numpy as np
import logging

# ─────────────────────────────────────────────────────────────────────────────
# Classifier Configuration Placeholder (Second Layer Compatibility)
# ─────────────────────────────────────────────────────────────────────────────
# All values remain None or unset until provided by the second-layer team.
# This ensures flexibility for future integration without modifying detection logic.
# ─────────────────────────────────────────────────────────────────────────────
CLASSIFIER_CONFIG = {
    "input_size": None,    # tuple: (width, height) e.g., (224, 224)
    "color_mode": None,    # str: "RGB", "BGR", "GRAY"
    "normalization": None, # str: "0-1", "z-score"
    "input_format": None,  # str: "numpy", "tensor"
}

DETECTION_THRESHOLD = 0.5

logger = logging.getLogger(__name__)

class CornDetector:
    """
    First-layer object detection module for corn crops.
    Detects corn crops in farm images and extracts regions for secondary
    layer classification (e.g., disease detection).
    """

    def __init__(self, model):
        """
        Initialize the detector with a YOLO-based model.
        Args:
            model: A loaded instance of a YOLO detection model (e.g., from ultralytics).
        """
        self.model = model

    def detect(self, image, threshold=None):
        """
        Detect corn crops in the provided image.
        
        Args:
            image: Input image as a numpy array (BGR).
            threshold: Optional override for the detection threshold.
            
        Returns:
            dict: {
                "detections": [
                    {
                        "bbox": [x1, y1, x2, y2],
                        "confidence": float,
                        "crop": numpy.ndarray (preprocessed according to CLASSIFIER_CONFIG)
                    },
                    ...
                ]
            }
        """
        conf_limit = threshold if threshold is not None else DETECTION_THRESHOLD
        
        # Run inference using the YOLO model
        # Normally model(image) returns a list of Results objects
        results = self.model(image)

        outputs = []

        for r in results:
            if not hasattr(r, 'boxes'):
                continue
                
            for box in r.boxes:
                # Get confidence score
                conf = float(box.conf[0])

                # Filter detections using the configurable threshold
                if conf < conf_limit:
                    continue

                # Extract bounding box coordinates [x1, y1, x2, y2]
                x1, y1, x2, y2 = map(int, box.xyxy[0])
                
                # Boundary safety checks
                h, w = image.shape[:2]
                x1, y1 = max(0, x1), max(0, y1)
                x2, y2 = min(w, x2), min(h, y2)
                
                # Check for valid box dimensions
                if (x2 - x1) <= 0 or (y2 - y1) <= 0:
                    continue

                # Extract the crop region (clean and tight around the corn)
                crop = image[y1:y2, x1:x2]

                # Pass through the optional preprocessing layer
                processed_crop = self._prepare_crop(crop)

                outputs.append({
                    "bbox": [x1, y1, x2, y2],
                    "confidence": round(conf, 4),
                    "crop": processed_crop
                })

        return {"detections": outputs}

    def _prepare_crop(self, crop):
        """
        Optional preprocessing layer for classifier compatibility.
        Controlled by the module-level CLASSIFIER_CONFIG.
        Ensures crops follow the specific requirements of the second-layer model.
        """
        if crop is None or crop.size == 0:
            return crop

        # 1. Resizing
        if CLASSIFIER_CONFIG.get("input_size"):
            crop = cv2.resize(crop, CLASSIFIER_CONFIG["input_size"])

        # 2. Color mode conversion
        if CLASSIFIER_CONFIG.get("color_mode") == "RGB":
            # Convert BGR to RGB
            crop = cv2.cvtColor(crop, cv2.COLOR_BGR2RGB)
        elif CLASSIFIER_CONFIG.get("color_mode") == "GRAY":
            # Convert BGR to Grayscale
            crop = cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY)

        # 3. Normalization
        if CLASSIFIER_CONFIG.get("normalization") == "0-1":
            crop = crop.astype(np.float32) / 255.0

        return crop

def load_corn_model(weights_path="yolov8n.pt"):
    """
    Utility function to load a YOLO model.
    By default, it attempts to load ultralytics YOLOv8.
    """
    try:
        from ultralytics import YOLO
        return YOLO(weights_path)
    except ImportError:
        logger.error("'ultralytics' library not found. Please install it.")
        return None
