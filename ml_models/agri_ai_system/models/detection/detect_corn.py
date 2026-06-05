import os
import sys
import cv2
import numpy as np

MODEL_PATH = "models/detection/corn_detector.pt"
CONFIDENCE_THRESHOLD = 0.35


def load_model(model_path: str):
    from ultralytics import YOLO
    from pathlib import Path
    
    # Resolve path relative to this file's directory if it's a relative path
    p = Path(model_path)
    if not p.is_absolute():
        # Models are usually in ../../models relative to this file
        # But let's try a more robust approach:
        # Check if it exists as is (CWD)
        if not p.exists():
            # Try relative to the agri_ai_system root
            base_dir = Path(__file__).resolve().parents[2]
            p = base_dir / model_path
            
    if not p.exists():
        raise FileNotFoundError(f"Model weights not found at: {p}")
        
    return YOLO(str(p))


def detect_corn_debug(image_path: str, model) -> dict:
    original = cv2.imread(image_path)
    if original is None:
        return {
            "is_corn": False,
            "confidence": 0.0,
            "bbox": None,
            "crop": None,
            "error": f"Could not read image: {image_path}"
        }

    # Let YOLO handle preprocessing internally
    results = model(image_path, verbose=False)

    detections = []
    for result in results:
        if result.boxes is None:
            continue

        for box in result.boxes:
            conf = float(box.conf[0])
            if conf < CONFIDENCE_THRESHOLD:
                continue

            x1, y1, x2, y2 = box.xyxy[0].tolist()

            detections.append({
                "confidence": conf,
                "bbox": {
                    "x1": x1,
                    "y1": y1,
                    "x2": x2,
                    "y2": y2
                }
            })

    if not detections:
        return {
            "is_corn": False,
            "confidence": 0.0,
            "bbox": None,
            "crop": None,
            "error": None
        }

    best = max(detections, key=lambda d: d["confidence"])
    b = best["bbox"]

    rgb_original = cv2.cvtColor(original, cv2.COLOR_BGR2RGB)

    x1 = max(0, int(b["x1"]))
    y1 = max(0, int(b["y1"]))
    x2 = min(original.shape[1], int(b["x2"]))
    y2 = min(original.shape[0], int(b["y2"]))

    crop = rgb_original[y1:y2, x1:x2]

    return {
        "is_corn": True,
        "confidence": best["confidence"],
        "bbox": {
            "x1": x1,
            "y1": y1,
            "x2": x2,
            "y2": y2
        },
        "crop": crop,
        "error": None
    }


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python models\\detection\\detect_corn.py path_to_image")
        sys.exit(1)

    image_path = sys.argv[1]
    model = load_model(MODEL_PATH)
    result = detect_corn_debug(image_path, model)

    print("\n=== DETECTION RESULT ===")
    print({
        "is_corn": result["is_corn"],
        "confidence": result["confidence"],
        "bbox": result["bbox"],
        "error": result["error"]
    })

    if result["crop"] is not None and result["crop"].size > 0:
        crop_bgr = cv2.cvtColor(result["crop"], cv2.COLOR_RGB2BGR)
        os.makedirs("debug_outputs", exist_ok=True)
        out_path = "debug_outputs/detected_crop.jpg"
        cv2.imwrite(out_path, crop_bgr)
        print(f"Saved crop to: {out_path}")
    else:
        print("No crop saved.")