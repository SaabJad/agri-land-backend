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
            "Runs automatically when the farmer uploads an image — results are provided in a [System note]."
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
    # weather_lookup, growth_stage_estimator, and agronomy_calculator used to be listed here as
    # Phase 4 stubs ("coming soon"). They no longer need a registry entry: the real computed
    # weather, growth stage, irrigation_schedule, and fertilization_schedule are now included
    # directly in the FARM CONTEXT section of the system prompt (see farm_context_service.py /
    # llm_prompt_builder.py) for every plot. There's nothing left to "dispatch" - the model just
    # reads the answer out of context, the same way it already does for soil or crop type. Listing
    # them as tools here was actively wrong: it told the LLM to say "not yet available" for
    # questions ("should I irrigate now?", "what's my growth stage?") it could already answer
    # correctly from context.
    # -----------------------------------------------------------------------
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
