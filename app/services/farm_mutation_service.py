from __future__ import annotations

from copy import deepcopy
from typing import Any, Dict

from app.models import Farm, Plot
from app.services.farm_identifier_service import ensure_farm_identifier


def deep_merge_json(existing: Any, updates: Any) -> Dict[str, Any]:
    base = deepcopy(existing) if isinstance(existing, dict) else {}
    if not isinstance(updates, dict):
        return base

    for key, value in updates.items():
        if isinstance(value, dict) and isinstance(base.get(key), dict):
            base[key] = deep_merge_json(base[key], value)
        else:
            base[key] = value
    return base


def apply_farm_update(farm: Farm, update_data: Dict[str, Any]) -> None:
    if "farm_identifier" in update_data and update_data["farm_identifier"]:
        farm.farm_identifier = update_data["farm_identifier"]

    for field in (
        "name",
        "country",
        "region",
        "district",
        "location_lat",
        "location_lng",
        "width",
        "length",
        "dimension_unit",
    ):
        if field in update_data:
            setattr(farm, field, update_data[field])

    if "default_soil" in update_data:
        farm.default_soil = deep_merge_json(farm.default_soil, update_data["default_soil"])

    ensure_farm_identifier(farm)
    sync_farm_raw_input_json(farm)


def apply_plot_update(plot: Plot, update_data: Dict[str, Any]) -> None:
    if "plot_identifier" in update_data:
        plot.plot_identifier = update_data["plot_identifier"]
        plot.external_plot_id = update_data["plot_identifier"]

    for field in (
        "width",
        "length",
        "dimension_unit",
        "status",
        "position_x",
        "position_y",
        "position_z",
    ):
        if field in update_data:
            setattr(plot, field, update_data[field])

    if "soil_details" in update_data:
        plot.soil_details = deep_merge_json(plot.soil_details, update_data["soil_details"])
    if "crop_details" in update_data:
        plot.crop_details = deep_merge_json(plot.crop_details, update_data["crop_details"])
    if "plot_metadata" in update_data:
        plot.plot_metadata = deep_merge_json(plot.plot_metadata, update_data["plot_metadata"])

    sync_plot_raw_input_json(plot)


def sync_farm_raw_input_json(farm: Farm) -> None:
    raw = deepcopy(farm.raw_input_json) if isinstance(farm.raw_input_json, dict) else {}
    farm_payload = raw.setdefault("farm", {})
    farm_payload["farmId"] = farm.farm_identifier
    farm_payload["name"] = farm.name
    farm_payload["location"] = {
        "country": farm.country,
        "region": farm.region,
        "district": farm.district,
        "latitude": farm.location_lat,
        "longitude": farm.location_lng,
    }
    farm_payload["dimensions"] = {
        "width": farm.width,
        "length": farm.length,
        "unit": farm.dimension_unit,
    }
    farm_payload["defaultSoil"] = deepcopy(farm.default_soil) if isinstance(farm.default_soil, dict) else {}
    farm.raw_input_json = raw


def sync_plot_raw_input_json(plot: Plot) -> None:
    farm = getattr(plot, "farm", None)
    if farm is None:
        return

    raw = deepcopy(farm.raw_input_json) if isinstance(farm.raw_input_json, dict) else {}
    raw_plots = raw.setdefault("plots", [])
    if not isinstance(raw_plots, list):
        raw_plots = []
        raw["plots"] = raw_plots

    plot_id = plot.external_plot_id or plot.plot_identifier
    plot_payload = None
    for existing_plot in raw_plots:
        if isinstance(existing_plot, dict) and existing_plot.get("plotId") == plot_id:
            plot_payload = existing_plot
            break

    if plot_payload is None:
        plot_payload = {}
        raw_plots.append(plot_payload)

    plot_payload["plotId"] = plot_id
    plot_payload["position"] = {
        "x": plot.position_x,
        "y": plot.position_y,
        "z": plot.position_z,
    }
    plot_payload["dimensions"] = {
        "width": plot.width,
        "length": plot.length,
        "unit": plot.dimension_unit,
    }
    plot_payload["soil"] = deepcopy(plot.soil_details) if isinstance(plot.soil_details, dict) else {}
    plot_payload["status"] = plot.status
    plot_payload["crop"] = deepcopy(plot.crop_details) if isinstance(plot.crop_details, dict) else {}
    farm.raw_input_json = raw
