"""
Backend wrapper for the agri_ai_system ML pipeline.

Handles:
- sys.path isolation so the ML module imports resolve correctly
- corn detection followed by symptom or insect classification
- temporary image lifecycle
- clean JSON-safe outputs back to the API layer
"""

from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

from app.core.ml_lock import ml_inference_lock

_AI_SYSTEM_DIR = Path(__file__).resolve().parents[2] / "ml_models" / "agri_ai_system"

if str(_AI_SYSTEM_DIR) not in sys.path:
    sys.path.insert(0, str(_AI_SYSTEM_DIR))


def _get_pipeline():
    """Import lazily so FastAPI can still boot without heavy ML packages."""
    try:
        from core.pipeline import classify_selected_model, detect_corn_only

        return detect_corn_only, classify_selected_model
    except ImportError as exc:
        raise RuntimeError(
            "ML pipeline unavailable. Install the real image inference stack into the same "
            "virtual environment that runs the backend, for example with "
            "`.venv\\Scripts\\python.exe -m pip install -r requirements-ml.txt`. "
            f"Original import error: {exc}"
        ) from exc


def run_diagnosis(
    image_bytes: bytes,
    filename: str,
    diagnosis_type: str,
    plot_id: str = "P01",
) -> dict:
    """
    Full diagnosis pipeline:
    1. Save uploaded bytes to a temp file
    2. Run corn detection
    3. Run symptom or insect classification
    4. Return a clean serializable result
    """
    if diagnosis_type not in {"symptom", "insect"}:
        return {
            "status": "error",
            "label": None,
            "confidence": 0.0,
            "type": diagnosis_type,
            "top3": [],
            "detection": {},
            "message": "Invalid diagnosis_type. Must be 'symptom' or 'insect'.",
        }

    detect_corn_only, classify_selected_model = _get_pipeline()

    suffix = Path(filename).suffix or ".jpg"
    temp_path = None

    try:
        with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as temp_file:
            temp_file.write(image_bytes)
            temp_path = temp_file.name

        # Serialize with any concurrent transcription/classification call — running two heavy
        # ML operations in memory at the same instant is what's been crashing the container
        # (see app/core/ml_lock.py), not the cost of either one alone.
        with ml_inference_lock:
            detection_result = detect_corn_only(temp_path, plot_id)

            if detection_result["status"] not in ("error", "not_corn"):
                crop = detection_result["detection"]["crop"]
                classification_result = classify_selected_model(crop, diagnosis_type)

        if detection_result["status"] == "error":
            return {
                "status": "error",
                "label": None,
                "confidence": 0.0,
                "type": diagnosis_type,
                "top3": [],
                "detection": detection_result.get("detection", {}),
                "message": detection_result.get("message", "Detection failed."),
            }

        if detection_result["status"] == "not_corn":
            return {
                "status": "not_corn",
                "label": None,
                "confidence": 0.0,
                "type": diagnosis_type,
                "top3": [],
                "detection": detection_result.get("detection", {}),
                "message": "No corn detected in the uploaded image.",
            }

        output = classification_result.get("result", {})
        status = classification_result.get("status", "error")

        return {
            "status": status,
            "label": output.get("prediction", "unknown"),
            "confidence": round(output.get("confidence", 0.0), 4),
            "type": diagnosis_type,
            "top3": output.get("top3", []),
            "source": output.get("source", ""),
            "note": output.get("note", ""),
            "detection": {
                "is_corn": detection_result["detection"]["is_corn"],
                "confidence": round(detection_result["detection"]["confidence"], 4),
                "bbox": detection_result["detection"]["bbox"],
            },
            "message": classification_result.get("message", ""),
        }

    except Exception as exc:
        return {
            "status": "error",
            "label": None,
            "confidence": 0.0,
            "type": diagnosis_type,
            "top3": [],
            "detection": {},
            "message": f"ML pipeline exception: {exc}",
        }

    finally:
        if temp_path and os.path.exists(temp_path):
            os.unlink(temp_path)
