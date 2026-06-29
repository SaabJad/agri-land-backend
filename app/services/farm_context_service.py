from __future__ import annotations

from typing import Any, Dict, List, Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models import DiagnosisSession, Farm, Plot, User
from app.services.ai_context_service import AIContextError


def _as_dict(value: Any) -> Dict[str, Any]:
    return value if isinstance(value, dict) else {}


async def build_farm_context(
    db: AsyncSession,
    user_id: int,
    farm_id: Optional[int] = None,
    plot_id: Optional[int] = None,
) -> Dict[str, Any]:
    user = await _load_user_with_farms(db, user_id)
    farms = _select_farms(user=user, farm_id=farm_id, plot_id=plot_id)
    plots = [plot for farm in farms for plot in list(farm.plots or [])]
    if plot_id is not None:
        plots = [plot for plot in plots if plot.id == plot_id]

    diagnosis_summary = await _load_diagnosis_summary(db, [plot.id for plot in plots])
    context = {
        "user": {
            "id": user.id,
            "email": user.email,
            "full_name": user.full_name,
        },
        "farms": [_serialize_farm(farm, selected_plot_id=plot_id, diagnosis_summary=diagnosis_summary) for farm in farms],
        "scope": {
            "user_id": user_id,
            "farm_id": farm_id,
            "plot_id": plot_id,
        },
    }
    context["summary"] = summarize_context(context)
    return context


async def _load_user_with_farms(db: AsyncSession, user_id: int) -> User:
    result = await db.execute(
        select(User)
        .options(selectinload(User.farms).selectinload(Farm.plots))
        .where(User.id == user_id)
    )
    user = result.scalar_one_or_none()
    if user is None:
        raise AIContextError(f"User with id {user_id} not found", status_code=404)
    return user


def _select_farms(user: User, farm_id: Optional[int], plot_id: Optional[int]) -> List[Farm]:
    farms = list(user.farms or [])
    if farm_id is not None:
        farms = [farm for farm in farms if farm.id == farm_id]
        if not farms:
            raise AIContextError(f"Farm with id {farm_id} was not found for user {user.id}", status_code=404)

    if plot_id is not None:
        matching_farms = []
        for farm in farms:
            matching_plots = [plot for plot in list(farm.plots or []) if plot.id == plot_id]
            if matching_plots:
                farm.plots = matching_plots
                matching_farms.append(farm)
        if not matching_farms:
            raise AIContextError(f"Plot with id {plot_id} was not found for user {user.id}", status_code=404)
        farms = matching_farms

    return farms


async def _load_diagnosis_summary(db: AsyncSession, plot_ids: List[int]) -> Dict[int, List[Dict[str, Any]]]:
    if not plot_ids:
        return {}

    result = await db.execute(
        select(DiagnosisSession)
        .where(DiagnosisSession.plot_id.in_(plot_ids))
        .order_by(DiagnosisSession.created_at.desc(), DiagnosisSession.id.desc())
    )
    sessions = list(result.scalars().all())
    grouped: Dict[int, List[Dict[str, Any]]] = {}
    for session in sessions:
        grouped.setdefault(session.plot_id, []).append(
            {
                "id": session.id,
                "initial_prediction": session.initial_prediction,
                "initial_confidence": session.initial_confidence,
                "final_prediction": session.final_prediction,
                "final_confidence": session.final_confidence,
                "status": session.status.value if session.status else None,
            }
        )
    return grouped


def _serialize_farm(
    farm: Farm,
    selected_plot_id: Optional[int],
    diagnosis_summary: Dict[int, List[Dict[str, Any]]],
) -> Dict[str, Any]:
    plots = list(farm.plots or [])
    if selected_plot_id is not None:
        plots = [plot for plot in plots if plot.id == selected_plot_id]

    return {
        "id": farm.id,
        "farm_identifier": farm.farm_identifier,
        "name": farm.name,
        "location": {
            "country": farm.country,
            "region": farm.region,
            "district": farm.district,
            "latitude": farm.location_lat,
            "longitude": farm.location_lng,
        },
        "dimensions": {
            "width": farm.width,
            "length": farm.length,
            "unit": farm.dimension_unit,
        },
        "default_soil": _as_dict(farm.default_soil),
        "plots": [_serialize_plot(plot, diagnosis_summary.get(plot.id, [])) for plot in plots],
    }


def _serialize_plot(plot: Plot, diagnosis_sessions: List[Dict[str, Any]]) -> Dict[str, Any]:
    metadata = _as_dict(plot.plot_metadata)
    ai_data = _as_dict(metadata.get("ai"))
    return {
        "id": plot.id,
        "plot_identifier": plot.plot_identifier,
        "external_plot_id": plot.external_plot_id,
        "position": {
            "x": plot.position_x,
            "y": plot.position_y,
            "z": plot.position_z,
        },
        "dimensions": {
            "width": plot.width,
            "length": plot.length,
            "unit": plot.dimension_unit,
        },
        "status": plot.status,
        "soil_details": _as_dict(plot.soil_details),
        "crop_details": _as_dict(plot.crop_details),
        "computed": {
            "growth": _as_dict(ai_data.get("growth")),
            "weather": _as_dict(ai_data.get("weather")),
            "agronomy": _as_dict(ai_data.get("agronomy")),
            # These two were missing entirely - the LLM was never shown the real computed
            # irrigation/fertilization recommendation or harvest estimate, so "should I irrigate
            # now" / "what if I fertilize" had no real data to ground an answer in and could only
            # recite the static input fields (irrigation method, last-irrigated date) instead of
            # an actual recommendation.
            "irrigation_schedule": _as_dict(ai_data.get("irrigationSchedule")),
            "fertilization_schedule": _as_dict(ai_data.get("fertilizationSchedule")),
            "harvest": _as_dict(ai_data.get("harvest")),
        },
        "diagnosis_history": diagnosis_sessions,
    }


def summarize_context(context: Dict[str, Any]) -> Dict[str, Any]:
    farms = context.get("farms", [])
    plots = [plot for farm in farms for plot in farm.get("plots", [])]
    return {
        "farms_count": len(farms),
        "plots_count": len(plots),
        "farm_ids": [farm.get("farm_identifier") for farm in farms if farm.get("farm_identifier")],
        "plot_ids": [
            plot.get("external_plot_id") or plot.get("plot_identifier")
            for plot in plots
            if plot.get("external_plot_id") or plot.get("plot_identifier")
        ],
    }
