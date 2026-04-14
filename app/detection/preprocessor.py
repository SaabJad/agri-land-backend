try:
    import cv2
except ImportError:
    cv2 = None
import numpy as np

def decode_and_preprocess(image_bytes: bytes) -> np.ndarray:
    """
    Input:  raw image bytes from farmer upload
    Output: preprocessed numpy array ready for YOLO
    All preprocessing is internal — caller sends raw bytes only
    """
    nparr = np.frombuffer(image_bytes, np.uint8)
    img = cv2.imdecode(nparr, cv2.IMREAD_COLOR)  # loads as BGR
    img = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)    # BGR → RGB
    img = cv2.resize(img, (640, 640))             # resize to 640x640
    img = img.astype(np.float32) / 255.0          # scale to 0-1
    return img

def crop_corn_region(image_bytes: bytes, bbox: dict) -> np.ndarray:
    """
    Crops the detected corn region from the ORIGINAL full image.
    This crop goes to the classifier — not the resized detection input.
    """
    nparr = np.frombuffer(image_bytes, np.uint8)
    img = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
    img = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
    x1, y1 = int(bbox["x1"]), int(bbox["y1"])
    x2, y2 = int(bbox["x2"]), int(bbox["y2"])
    return img[y1:y2, x1:x2]
