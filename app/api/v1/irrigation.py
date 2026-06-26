from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm.attributes import flag_modified

from app.core.database import get_db
from app.models import Plot
from app.services.cache_service import invalidate_farm_context_cache

router = APIRouter(tags=["Irrigation"])


class IrrigationLogCreate(BaseModel):
    amountMm: float
    irrigatedAt: Optional[str] = None  # ISO date/datetime; defaults to now if omitted


@router.post("/plots/{plot_id}/irrigation-log")
async def log_irrigation(plot_id: int, body: IrrigationLogCreate, db: AsyncSession = Depends(get_db)):
    """
    Records a farmer-logged irrigation event. Stored in the existing plot_metadata JSON column
    (no migration needed) - the next compute_plot_ai_data() run reads lastIrrigatedAt from here to
    inform the rule-based irrigation schedule.
    """
    result = await db.execute(select(Plot).where(Plot.id == plot_id))
    plot = result.scalar_one_or_none()
    if not plot:
        raise HTTPException(status_code=404, detail="Plot not found")

    irrigated_at = body.irrigatedAt or datetime.now(timezone.utc).isoformat()

    if not isinstance(plot.plot_metadata, dict):
        plot.plot_metadata = {}
    log = plot.plot_metadata.get("irrigationLog") or {}
    history = log.get("history") or []
    history.append({"amountMm": body.amountMm, "irrigatedAt": irrigated_at})
    plot.plot_metadata["irrigationLog"] = {
        "lastIrrigatedAt": irrigated_at,
        "lastAmountMm": body.amountMm,
        "history": history[-30:],  # capped, same spirit as the agronomy history cap
    }
    flag_modified(plot, "plot_metadata")

    await db.commit()
    if plot.farm_id:
        await invalidate_farm_context_cache(plot_id=plot.id, farm_id=plot.farm_id)

    return {"ok": True, "lastIrrigatedAt": irrigated_at, "lastAmountMm": body.amountMm}


@router.get("/plots/{plot_id}/irrigation-log")
async def get_irrigation_log(plot_id: int, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Plot).where(Plot.id == plot_id))
    plot = result.scalar_one_or_none()
    if not plot:
        raise HTTPException(status_code=404, detail="Plot not found")

    log = (plot.plot_metadata or {}).get("irrigationLog") or {}
    schedule = (plot.plot_metadata or {}).get("ai", {}).get("irrigationSchedule") or {}
    return {
        "lastIrrigatedAt": log.get("lastIrrigatedAt"),
        "lastAmountMm": log.get("lastAmountMm"),
        "history": log.get("history", []),
        "schedule": schedule,
    }
