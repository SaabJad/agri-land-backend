from __future__ import annotations

from typing import Any, Dict, Iterable

from app.models import Farm, Plot


def _as_dict(value: Any) -> Dict[str, Any]:
    return value if isinstance(value, dict) else {}


def _unity_unit(*units: str | None) -> str:
    for unit in units:
        if unit:
            normalized = unit.strip()
            if normalized.lower() in {"m", "meter", "metre", "meters", "metres"}:
                return "meters"
            return normalized
    return "meters"


def _plot_soil_payload(plot: Plot) -> Dict[str, Any]:
    soil = _as_dict(plot.soil_details)
    use_default = soil.get("useDefault", soil.get("use_default"))

    if use_default is True:
        return {"useDefault": True}

    payload: Dict[str, Any] = {"useDefault": False}
    if "type" in soil:
        payload["type"] = soil.get("type")
    if "state" in soil:
        payload["state"] = soil.get("state")

    return payload


def _plot_id(plot: Plot) -> str | None:
    return plot.external_plot_id or plot.plot_identifier


# Unity's MaizePlotCropSpawner only renders a plot if crop.type == "maize" (case-sensitive
# after .ToLower()) AND crop.spacing is non-null. Farms created before the frontend started
# sending these two fields have crop_details stored without them, so they silently render
# nothing in Unity even though they're otherwise valid, real farms. Heal that here at the
# payload boundary rather than via a one-off DB backfill, so every existing + future corn/maize
# plot renders regardless of when it was created.
_DEFAULT_MAIZE_SPACING = {"rowSpacingCm": 75, "plantSpacingCm": 20}


def _plot_crop_payload(plot: Plot) -> Dict[str, Any]:
    crop = dict(_as_dict(plot.crop_details))
    if not crop:
        return crop

    crop_type = str(crop.get("type") or "").strip().lower()
    if crop_type in {"corn", "maize"}:
        crop["type"] = "maize"
        if not crop.get("spacing"):
            crop["spacing"] = dict(_DEFAULT_MAIZE_SPACING)

    return crop


# Real-meter gap Unity's FieldGenerator/MaizePlotCropSpawner leave between adjacent plots laid
# out side-by-side along X (position.x and dimensions.width are both scaled by the same
# farmWorldScale factor, so this is in the same unit space as plot.width).
_PLOT_GAP_M = 1.0


def build_unity_farm_payload(farm: Farm) -> Dict[str, Any]:
    farm_unit = _unity_unit(farm.dimension_unit)
    plots = _sorted_plots(farm.plots)

    # Position.x and the farm's overall dimensions are recomputed here rather than trusted from
    # storage, so every plot always lays out side-by-side without overlapping and the terrain
    # Unity generates always fits all of them — farms whose plots were created before this offset
    # logic existed have stale position_x (just an array index, not a real offset) and a stale
    # farm width/length (a fixed 1000x1000 regardless of plot count), which is exactly what caused
    # plots to render merged into one field, and other plots' crops to render past the edge of the
    # generated terrain.
    offsets_x: list[float] = []
    running_x = 0.0
    for p in plots:
        offsets_x.append(running_x)
        running_x += (p.width or 200.0) + _PLOT_GAP_M
    total_plots_width = max(0.0, running_x - _PLOT_GAP_M) if plots else 0.0
    max_plot_length = max((p.length or 150.0) for p in plots) if plots else 0.0

    return {
        "farm": {
            "farmId": farm.farm_identifier,
            "name": farm.name,
            "location": {
                "country": farm.country,
                "region": farm.region,
                "district": farm.district,
                "latitude": farm.location_lat,
                "longitude": farm.location_lng,
            },
            "dimensions": {
                "width": max(farm.width or 0.0, total_plots_width, 200.0),
                "length": max(farm.length or 0.0, max_plot_length, 150.0),
                "unit": farm_unit,
            },
            "defaultSoil": _as_dict(farm.default_soil),
        },
        "plots": [
            build_unity_plot_payload(plot, farm_unit, offset_x)
            for plot, offset_x in zip(plots, offsets_x)
        ],
    }


def build_unity_plot_payload(plot: Plot, farm_unit: str = "meters", offset_x: float | None = None) -> Dict[str, Any]:
    return {
        "plotId": _plot_id(plot),
        "position": {
            "x": offset_x if offset_x is not None else (plot.position_x or 0),
            "y": plot.position_y or 0,
            "z": plot.position_z or 0,
        },
        "dimensions": {
            "width": plot.width,
            "length": plot.length,
            "unit": _unity_unit(plot.dimension_unit, farm_unit),
        },
        "soil": _plot_soil_payload(plot),
        "status": plot.status or "active",
        "crop": _plot_crop_payload(plot),
    }


def build_unity_computed_payload(farm: Farm) -> Dict[str, Any]:
    return {
        "computed": {
            "plots": [build_unity_plot_computed_payload(plot) for plot in _sorted_plots(farm.plots)]
        }
    }


def build_unity_plot_computed_payload(plot: Plot) -> Dict[str, Any]:
    ai_data = _as_dict(_as_dict(plot.plot_metadata).get("ai"))
    # The real chatbot-generated treatment plan (specific products/instructions/reasoning, from
    # ml_models/agri_ai_system/core/treatment_engine.py) is persisted under chatbot_memory, a
    # separate top-level key from "ai" - it was never surfaced here before, so Unity's What-If
    # pest/disease tab had no way to use it and fell back to its own generic stress-only estimate.
    chatbot_memory = _as_dict(_as_dict(plot.plot_metadata).get("chatbot_memory"))
    return {
        "plotId": _plot_id(plot),
        "growth": _as_dict(ai_data.get("growth")),
        "weather": _as_dict(ai_data.get("weather")),
        "agronomy": _as_dict(ai_data.get("agronomy")),
        "harvest": _as_dict(ai_data.get("harvest")),
        "irrigationSchedule": _as_dict(ai_data.get("irrigationSchedule")),
        "fertilizationSchedule": _as_dict(ai_data.get("fertilizationSchedule")),
        "history": ai_data.get("history") or [],
        "latestDiagnosis": _as_dict(ai_data.get("latestDiagnosis")) or None,
        "treatmentPlan": _as_dict(chatbot_memory.get("lastRecommendation")) or None,
        "activeTreatmentTask": _as_dict(ai_data.get("activeTreatmentTask")) or None,
    }


def build_unity_full_payload(farm: Farm) -> Dict[str, Any]:
    payload = build_unity_farm_payload(farm)
    payload.update(build_unity_computed_payload(farm))
    return payload


def _sorted_plots(plots: Iterable[Plot]) -> list[Plot]:
    return sorted(plots or [], key=lambda plot: (plot.external_plot_id or plot.plot_identifier or "", plot.id or 0))
