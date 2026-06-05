from __future__ import annotations

from app.models.farm import Farm


def generated_farm_identifier(farm_id: int) -> str:
    return f"FARM-{farm_id}"


def ensure_farm_identifier(farm: Farm) -> None:
    if farm.farm_identifier and farm.farm_identifier.strip():
        farm.farm_identifier = farm.farm_identifier.strip()
        return

    if farm.id is None:
        raise ValueError("Farm must be flushed before generating farm_identifier")

    farm.farm_identifier = generated_farm_identifier(farm.id)
