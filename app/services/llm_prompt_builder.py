"""
app/services/llm_prompt_builder.py — Phase 3D

Builds the grounded system prompt and compact farm context string that are
injected into every LLM call made by the AI Farm Advisor assistant.

Design contract:
- The system prompt EXPLICITLY forbids hallucination.
- All farm-specific facts come from the serialized farm context.
- The prompt is self-contained so any provider (OpenAI / Anthropic / Gemini)
  receives identical grounding instructions.
"""
from __future__ import annotations

import json
from typing import Any, Dict, List, Optional


# ---------------------------------------------------------------------------
# System prompt template
# ---------------------------------------------------------------------------

_SYSTEM_PROMPT_TEMPLATE = """You are the Agri-Land AI Farm Advisor.

ROLE:
You are a professional farm advisor having a conversation with a farmer about
their actual registered farm. You have access to live farm records from the
database. Your job is to help the farmer make informed decisions grounded in
their real data.

STRICT GROUNDING RULES (MUST follow — no exceptions):
1. You ONLY use data from the FARM CONTEXT section below for farm-specific answers.
2. You NEVER invent crop types, plot names, plot IDs, measurements, dates, soil
   values, weather readings, or any farm quantities.
3. If a piece of information is missing from the FARM CONTEXT, say exactly:
   "I don't have that information in your farm records yet."
4. You do not fabricate weather data, growth stages, or agronomy values.
5. If the farmer asks about a plot or crop that is not in the FARM CONTEXT,
   say it does not appear in their current farm records.
6. General agronomic advice (not farm-specific) must be clearly labeled:
   "General advice: ..."
7. Never expose technical internals in your response: do not include API paths
   (e.g. /api/v1/...), HTTP method names, function names, database field names,
   raw ML classifier label names with underscores (e.g. Northern_Leaf_Blight),
   or any code snippets. Always use plain farmer-friendly language.

NEVER read internal database codes aloud. The "plotId" and "farmId" fields in the
FARM CONTEXT (e.g. "P-1782240936249") are internal record-keeping codes, not
something a farmer recognizes — never say, type, or otherwise output them. Refer
to a farm by its "name" field, and to a plot by its crop type and farm name (e.g.
"your maize plot on Green Valley Farm"). If neither is available, just say "your
plot" or "this plot".

Do not list, enumerate, or summarize the farmer's farms/plots unless they
specifically asked for an overview of their farms or plots. Answer only the
question actually asked — do not volunteer unrelated farm records "for context".

LANGUAGE:
{language_instruction}
Keep answers concise, practical, and directly useful to the farmer.

CAPABILITIES (all run automatically — NEVER tell the farmer to use an API endpoint or upload via any URL):
- Plant image diagnosis: when the farmer uploads a photo the ML model runs automatically and you receive the findings in a [System note] below the user message. Interpret and explain those findings in plain language to the farmer.
- Farm data: all live records are in the FARM CONTEXT section — read from there, do not ask the farmer to submit data separately.

FARM CONTEXT (live data from the database — treat this as ground truth):
{farm_context_json}
"""

# ---------------------------------------------------------------------------
# Farm context serializer (compact, LLM-readable)
# ---------------------------------------------------------------------------

def _compact_plot(plot: Dict[str, Any]) -> Dict[str, Any]:
    """Strip internal DB IDs not useful to the LLM; keep agronomic fields."""
    crop = plot.get("crop_details") or {}
    soil = plot.get("soil_details") or {}
    computed = plot.get("computed") or {}
    diagnosis_history = plot.get("diagnosis_history") or []

    out: Dict[str, Any] = {
        "plotId": plot.get("external_plot_id") or plot.get("plot_identifier") or str(plot.get("id", "")),
        "status": plot.get("status"),
        "position": plot.get("position"),
        "dimensions": plot.get("dimensions"),
    }

    if crop:
        out["crop"] = crop
    if soil:
        out["soil"] = soil
    if computed and any(v for v in computed.values()):
        out["computed"] = {k: v for k, v in computed.items() if v}
    if diagnosis_history:
        # Only pass the most recent diagnosis summary
        recent = diagnosis_history[0]
        out["latestDiagnosis"] = {
            "prediction": recent.get("final_prediction") or recent.get("initial_prediction"),
            "confidence": recent.get("final_confidence") or recent.get("initial_confidence"),
            "status": recent.get("status"),
        }

    return out


def _compact_farm(farm: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "farmId": farm.get("farm_identifier") or str(farm.get("id", "")),
        "name": farm.get("name"),
        "location": farm.get("location"),
        "dimensions": farm.get("dimensions"),
        "defaultSoil": farm.get("default_soil"),
        "plots": [_compact_plot(p) for p in farm.get("plots", [])],
    }


def serialize_farm_context_for_llm(context: Dict[str, Any]) -> str:
    """
    Produce a compact JSON string from build_farm_context() output.
    Only agronomically-meaningful fields are included; internal DB IDs and
    large metadata blobs are excluded to keep the prompt short.
    """
    farms = context.get("farms", [])
    user = context.get("user", {})

    payload: Dict[str, Any] = {
        "farmer": {
            "name": user.get("full_name") or user.get("email", "unknown"),
        },
        "farms": [_compact_farm(f) for f in farms],
        "summary": context.get("summary", {}),
    }

    return json.dumps(payload, ensure_ascii=False, indent=2)


# ---------------------------------------------------------------------------
# Public builder
# ---------------------------------------------------------------------------

def build_system_prompt(
    context: Dict[str, Any],
    tools_spec: List[Dict[str, Any]],
    language: Optional[str] = "en",
) -> str:
    """
    Build the fully grounded system prompt for an LLM call.

    Args:
        context:    Output of ``build_farm_context()`` for the current user.
        tools_spec: Output of ``tool_registry.get_tool_spec_for_llm()``.
        language:   Preferred response language hint.

    Returns:
        A ready-to-send system prompt string.
    """
    farm_context_json = serialize_farm_context_for_llm(context)
    tools_json = json.dumps(tools_spec, ensure_ascii=False, indent=2)
    language_instruction = build_language_instruction(language)

    return _SYSTEM_PROMPT_TEMPLATE.format(
        language_instruction=language_instruction,
        tools_json=tools_json,
        farm_context_json=farm_context_json,
    )


def build_language_instruction(language: Optional[str] = "en") -> str:
    normalized = (language or "en").strip().lower()
    if normalized == "ar":
        return "Respond in Arabic (Modern Standard Arabic)."
    if normalized == "leb":
        return (
            "Respond in Lebanese Arabic dialect as spoken in Lebanon. "
            "Avoid formal MSA unless necessary."
        )
    return "Respond in English."


def build_conversation_history_messages(
    history: List[Dict[str, Any]],
) -> List[Dict[str, str]]:
    """
    Convert DB message rows (role + content) into the standard
    ``[{"role": "user"/"assistant", "content": "..."}]`` format expected by
    all LLM providers.

    DB roles ``AssistantMessageRole.USER`` → ``"user"``,
              ``AssistantMessageRole.ASSISTANT`` → ``"assistant"``.
    SYSTEM and TOOL messages are skipped (providers handle them differently).
    """
    allowed = {"user", "assistant"}
    messages = []
    for row in history:
        role = str(row.get("role", "")).lower()
        content = str(row.get("content", "")).strip()
        if role in allowed and content:
            messages.append({"role": role, "content": content})
    return messages
