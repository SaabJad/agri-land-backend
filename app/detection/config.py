# ─────────────────────────────────────
# DETECTOR SETTINGS
# ─────────────────────────────────────
MODEL_PATH           = "ml_models/agri_ai_system/models/detection/corn_detector.pt"
CONFIDENCE_THRESHOLD = 0.5
DETECTOR_INPUT_SIZE  = (640, 640)

# ─────────────────────────────────────
# CLASSIFIER INTERFACE — LOCKED IN ✅
# ─────────────────────────────────────
CLASSIFIER_INPUT_SIZE         = (224, 224)
CLASSIFIER_COLOR_FORMAT       = "RGB"
CLASSIFIER_NORMALIZATION_MEAN = [0.485, 0.456, 0.406]
CLASSIFIER_NORMALIZATION_STD  = [0.229, 0.224, 0.225]
CLASSIFIER_INPUT_DTYPE        = "float32"
CLASSIFIER_BATCH_SUPPORT      = True
CLASSIFIER_ENDPOINT           = ""  # ⏳ fill when colleague confirms
