import cv2
import numpy as np
import os
import sys

# Add project root to path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "../../../")))

try:
    from ml_models.serving.corn_detector import CornDetector, CLASSIFIER_CONFIG
except ImportError:
    print("Error: Could not import CornDetector. Make sure the path is correct.")
    sys.exit(1)

class MockBox:
    def __init__(self, xyxy, conf):
        self.xyxy = [np.array(xyxy)]
        self.conf = [np.array(conf)]

class MockResult:
    def __init__(self, boxes):
        self.boxes = boxes

class MockYOLO:
    """A mock model to demonstrate the detector logic without ultralytics installed."""
    def __call__(self, image):
        h, w = image.shape[:2]
        # Simulate two corn plant detections
        return [MockResult([
            MockBox([int(w*0.1), int(h*0.1), int(w*0.3), int(h*0.3)], 0.95),
            MockBox([int(w*0.5), int(h*0.4), int(w*0.8), int(h*0.7)], 0.88),
        ])]

def run_demo():
    # 1. Load an image (using the generated sample)
    image_path = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../../sample_corn_field.png"))
    if not os.path.exists(image_path):
        # Create a dummy image if sample doesn't exist
        print(f"Sample image not found at {image_path}, creating a dummy green image.")
        image = np.zeros((1000, 1000, 3), dtype=np.uint8)
        image[:, :, 1] = 128 # Greenish
    else:
        image = cv2.imread(image_path)

    # 2. Initialize Detector with Mock Model
    print("Initializing CornDetector with Mock YOLO model...")
    model = MockYOLO()
    detector = CornDetector(model)

    # 3. Configure Seconde Layer requirements
    print("\n--- Setting Second-Layer Config ---")
    CLASSIFIER_CONFIG["input_size"] = (224, 224)
    CLASSIFIER_CONFIG["color_mode"] = "RGB"
    CLASSIFIER_CONFIG["normalization"] = "0-1"
    print(f"Config: {CLASSIFIER_CONFIG}")

    # 4. Perform Detection
    print("\n--- Running Detection ---")
    result = detector.detect(image)

    # 5. Show Results
    detections = result["detections"]
    print(f"Found {len(detections)} corn plants.")

    for i, det in enumerate(detections):
        print(f"\nDetection {i+1}:")
        print(f"  BBox: {det['bbox']}")
        print(f"  Confidence: {det['confidence']}")
        print(f"  Crop shape: {det['crop'].shape}")
        print(f"  Pixel range: {np.min(det['crop'])} to {np.max(det['crop'])}")

if __name__ == "__main__":
    run_demo()
