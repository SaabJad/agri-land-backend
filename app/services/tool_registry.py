"""
app/services/tool_registry.py — Phase 3D

Single source of truth for all tools the AI Farm Advisor can describe to an
LLM and (in later phases) autonomously dispatch.

Phase 3D: tools are registered here and passed to the LLM in the system
prompt so the model can *mention* them and guide the user.  Actual execution
still happens only through explicit endpoints (e.g. POST /ai/chat/image).

Phase 4+: flip ``available=True`` on new tools and add dispatch logic to the
assistant flow.
"""
from __future__ import annotations

from typing import Any, Dict, List


# ---------------------------------------------------------------------------
# Registry
# ---------------------------------------------------------------------------

_REGISTRY: List[Dict[str, Any]] = [
    # -----------------------------------------------------------------------
    # Phase 3C / 3D — fully wired
    # -----------------------------------------------------------------------
    {
        "name": "image_diagnosis",
        "description": (
            "Analyze a plant photo to detect diseases or insect damage. "
            "The farmer must upload an image via POST /api/v1/ai/chat/image."
        ),
        "parameters": {
            "image": "The uploaded plant image file (JPEG / PNG).",
            "diagnosis_type": "'symptom' (default) or 'insect'.",
            "plot_id": "Optional plot identifier to ground the result in farm context.",
        },
        "trigger_intent": ["plant_problem", "image_diagnosis_request"],
        "available": True,
        "phase": "3C",
    },

    # -----------------------------------------------------------------------
    # Phase 4 stubs — described to LLM, not yet executable
    # -----------------------------------------------------------------------
    {
        "name": "weather_lookup",
        "description": (
            "Retrieve current and forecast weather data for the farm location "
            "using the NASA POWER API."
        ),
        "parameters": {
            "farm_id": "Farm identifier.",
            "days_ahead": "Number of forecast days (1–7).",
        },
        "trigger_intent": ["weather_advice"],
        "available": False,
        "phase": "4",
    },
    {
        "name": "growth_stage_estimator",
        "description": (
            "Estimate the current crop growth stage (e.g. V6, R3) based on "
            "planting date, GDD, and crop type stored in the plot records."
        ),
        "parameters": {
            "plot_id": "Plot identifier.",
        },
        "trigger_intent": ["crop_planning", "farm_status"],
        "available": False,
        "phase": "4",
    },
    {
        "name": "agronomy_calculator",
        "description": (
            "Calculate irrigation scheduling, nitrogen requirements, or ETc "
            "based on soil, crop, and weather data in the plot records."
        ),
        "parameters": {
            "plot_id": "Plot identifier.",
            "calculation_type": "'irrigation' | 'nitrogen' | 'etc'.",
        },
        "trigger_intent": ["irrigation_advice", "fertilization_advice"],
        "available": False,
        "phase": "4",
    },
    {
        "name": "unity_scenario_builder",
        "description": (
            "Generate a modified Unity farm layout payload for a what-if "
            "scenario (e.g. switching crops, changing plot layout)."
        ),
        "parameters": {
            "farm_id": "Farm identifier.",
            "scenario": "Description of the what-if scenario.",
        },
        "trigger_intent": ["what_if_scenario", "unity_visualization_request"],
        "available": False,
        "phase": "4",
    },
]


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def get_all_tools() -> List[Dict[str, Any]]:
    """Return the full registry (available and stubbed)."""
    return list(_REGISTRY)


def get_available_tools() -> List[Dict[str, Any]]:
    """Return only tools that are currently executable."""
    return [tool for tool in _REGISTRY if tool["available"]]


def get_tool_spec_for_llm() -> List[Dict[str, Any]]:
    """
    Return a compact list of tool specs suitable for injecting into an LLM
    system prompt.  Includes all tools so the model knows what's coming in
    Phase 4, but marks unavailable ones clearly.
    """
    specs = []
    for tool in _REGISTRY:
        status = "available" if tool["available"] else f"coming in Phase {tool['phase']}"
        specs.append(
            {
                "name": tool["name"],
                "description": tool["description"],
                "status": status,
            }
        )
    return specs


def get_tool_by_name(name: str) -> Dict[str, Any] | None:
    """Look up a tool by its registered name."""
    return next((tool for tool in _REGISTRY if tool["name"] == name), None)
