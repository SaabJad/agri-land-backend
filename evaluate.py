from ultralytics import YOLO
import os

# ─────────────────────────────────────────────────────────────
# V5 Model — YOLOv8m, 50 epochs, corn_detector_v5_medium2
# ─────────────────────────────────────────────────────────────
WEIGHTS = "app/detection/weights/corn_detector.pt"
DATA    = "Maize-Detection-1/data.yaml"

# Performance baselines to beat
TARGET_MAP50      = 0.75
TARGET_PRECISION  = 0.80
TARGET_RECALL     = 0.75

if __name__ == '__main__':
    if not os.path.exists(WEIGHTS):
        print(f"❌ Weights not found at: {WEIGHTS}")
        print("   Run: python cleanup.py first to deploy the model.")
        exit(1)

    print(f"📦 Loading model: {WEIGHTS}")
    model = YOLO(WEIGHTS)

    metrics = model.val(data=DATA, split="test", workers=0)

    map50     = metrics.box.map50
    precision = metrics.box.mp
    recall    = metrics.box.mr

    print("\n====================================")
    print("   EVALUATION — V5 (YOLOv8m, 50ep)  ")
    print("====================================")
    print(f"mAP50:     {map50:.3f}   {'✅' if map50 >= TARGET_MAP50 else '❌'}")
    print(f"Precision: {precision:.3f}   {'✅' if precision >= TARGET_PRECISION else '❌'}")
    print(f"Recall:    {recall:.3f}   {'✅' if recall >= TARGET_RECALL else '❌'}")
    print("====================================")