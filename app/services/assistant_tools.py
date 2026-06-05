"""
Assistant tool abstraction layer — Phase 3C.

Provides a thin `ToolResult` dataclass and `run_image_diagnosis_tool` that
wraps the existing ML pipeline (with mock fallback).

Both the diagnosis router (`app/api/v1/diagnosis.py`) and the assistant
service (`app/services/assistant_service.py`) import from here so the mock
logic lives in exactly one place.
"""
from __future__ import annotations

import random
from dataclasses import dataclass, field
from typing import Any, Dict, Optional


# ---------------------------------------------------------------------------
# ToolResult — serialisable output stored in assistant_messages.tool_calls_json
# ---------------------------------------------------------------------------

@dataclass
class ToolResult:
    tool_name: str
    success: bool
    output: Dict[str, Any] = field(default_factory=dict)
    error: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "tool_name": self.tool_name,
            "success": self.success,
            "output": self.output,
            "error": self.error,
        }


# ---------------------------------------------------------------------------
# Shared diagnosis helper (used by diagnosis.py router AND assistant service)
# ---------------------------------------------------------------------------

_MOCK_MAP: Dict[str, list] = {
    "symptom": [
        {"label": "Northern_Leaf_Blight", "confidence": 0.87},
        {"label": "Common_Rust", "confidence": 0.92},
        {"label": "Gray_Leaf_Spot", "confidence": 0.76},
    ],
    "insect": [
        {"label": "fall_armyworm", "confidence": 0.83},
        {"label": "aphid", "confidence": 0.78},
        {"label": "stem_borer", "confidence": 0.71},
    ],
}


def try_run_diagnosis(
    image_bytes: bytes,
    filename: str,
    diagnosis_type: str,
    plot_id: str,
) -> dict:
    """
    Run the real ML pipeline; fall back to a realistic mock when ML deps
    (torch / cv2 / ultralytics) are not installed.

    Returns a plain dict with keys:
        status, label, confidence, type, top3, detection, message, mocked
    """
    try:
        from app.services.ml_service import run_diagnosis

        result = run_diagnosis(image_bytes, filename, diagnosis_type, plot_id)
        result.setdefault("mocked", False)
        return result
    except RuntimeError as exc:
        pick = random.choice(_MOCK_MAP.get(diagnosis_type, _MOCK_MAP["symptom"]))
        return {
            "status": "success",
            "label": pick["label"],
            "confidence": pick["confidence"],
            "type": diagnosis_type,
            "top3": [],
            "detection": {},
            "message": f"[MOCK - ML unavailable: {exc}]",
            "mocked": True,
        }


# ---------------------------------------------------------------------------
# High-level assistant tool
# ---------------------------------------------------------------------------

def run_image_diagnosis_tool(
    image_bytes: bytes,
    filename: str,
    diagnosis_type: str = "symptom",
    plot_id: str = "unknown",
) -> ToolResult:
    """
    Assistant tool wrapper around the diagnosis ML pipeline.

    Calls `try_run_diagnosis` and packages the result as a `ToolResult`
    ready to be serialised into `assistant_messages.tool_calls_json`.
    """
    raw = try_run_diagnosis(
        image_bytes=image_bytes,
        filename=filename,
        diagnosis_type=diagnosis_type,
        plot_id=plot_id,
    )

    status = raw.get("status", "error")
    success = status in {"success", "need_closer_image"}

    output = {
        "status": status,
        "label": raw.get("label"),
        "confidence": raw.get("confidence", 0.0),
        "type": raw.get("type", diagnosis_type),
        "top3": raw.get("top3", []),
        "detection": raw.get("detection", {}),
        "message": raw.get("message", ""),
        "mocked": raw.get("mocked", False),
        "plot_id": plot_id,
    }

    error: Optional[str] = None
    if not success:
        error = raw.get("message") or f"Diagnosis failed with status: {status}"

    return ToolResult(
        tool_name="image_diagnosis",
        success=success,
        output=output,
        error=error,
    )
