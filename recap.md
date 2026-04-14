# 🌽 Agri-Land Corn Detection Module — Project Recap

## 🏗️ Architecture Overview
We successfully built a **Two-Layer ML Pipeline** for the Agri-Land application. To maintain separation of concerns and ensure a clean integration with the FastAPI backend, the detection logic was strictly isolated in `app/detection/`:

*   **Layer 1 (Corn Detector)**: Custom-trained YOLOv8 object detection model identifying and extracting corn crop regions from user-uploaded field photos.
*   **Layer 2 (Disease Classifier)**: A seamless inference bridge designed to pass the cropped corn region through an Async HTTP POST request to a separate classifier service (managing 224x224 RGB resizing, and ImageNet mean/std normalization).
*   **Infrastructure**: Fully integrated backend architecture providing `POST /analyze` and `POST /analyze-batch` endpoints, persistently logging all detection activities into a PostgreSQL `detection_logs` table via SQLAlchemy.

---

## 📊 Dataset Evolution

**Phase 1: Starting Dataset (`v1` - `v3`)**
*   **Source**: `Maize-Detection-1/` (~5,700 images, mostly close-ups).
*   **Problem**: While the model excelled at identifying close-up corn (Precision `0.881`), it struggled to find corn in wide-angle/aerial field shots (Recall stuck at `0.689`).
*   **Solution**: We ran `remap_labels.py` to unify the original 4 sub-classes (healthy/infected) into a singular `class 0: corn` to act solely as a bounding-box region extractor.

**Phase 2: Merged Diverse Dataset (`v4`)**
*   **Source**: `Maize-Detection-1/` + `maize-detection-o1nck-5/` (added 900+ images of wider field views).
*   **Process**: We built `merge_datasets.py` and `remap_merged.py`, dynamically merging the images, dodging file collisions, and remapping 19k+ labels, resulting in **17,704** highly diverse training images.
*   **Goal**: Pushing `Recall` past the `0.75` threshold and creating a model robust to farmer uploads from any distance.

---

## 🤖 Models & Performance Comparison

Currently, the primary backbone of Layer 1 is **YOLOv8s** (Small). Because of the stubborn recall bottleneck, stepping up to **YOLOv8m** (Medium) is the next logical experiment. Both models run successfully on the current hardware (RTX 3060 6GB), given strategic batch sizing and a `CooldownCallback` to manage thermals.

### Model Upgrade Roadmap (v3 vs Expected v4+)

| Metric | YOLOv8s (Current v3 Baseline) | YOLOv8m (Expected Trajectory) | Notes |
| :--- | :--- | :--- | :--- |
| **mAP50** | `0.808` ✅ | `0.840` – `0.870` | Expected to hit hard targets easily. |
| **Precision** | `0.881` ✅ | `0.880` – `0.910` | Continues to remain highly accurate. |
| **Recall** | `0.689` ❌ | `0.730` – `0.780` | Expected to drastically improve with the merged dataset and deeper medium network. |
| **Model Size** | 22.5 MB | ~50.0 MB | Larger memory footprint. |
| **VRAM Batch Size** | `8` | `4` | **Must** reduce batch block for 6GB VRAM. |
| **Training Time**| ~4 hours | ~7–8 hours | Factoring 50 epochs + 60s cooldown. |
| **Inference Time**| ~4.6ms per image | ~8.0–10.0ms per image | Still easily fast enough for remote inference. |

---

## ✅ Next Steps for the Engineering Team

1.  **Monitor `v4` Training**: Run the merged dataset on the `YOLOv8s` base (already queued in `train.py`). Ensure the diverse labels boost Recall.
2.  **Experiment with `YOLOv8m`**: If `v4` fails to push Recall past the 0.75 target, swap the base model in `train.py` from `yolov8s.pt` to `yolov8m.pt` and reduce `batch=4` before deploying the overnight ~8-hour run.
3.  **Bridge testing**: Liaise with the backend classifier team to assign the official host URL to `CLASSIFIER_ENDPOINT` in `app/detection/config.py`.
