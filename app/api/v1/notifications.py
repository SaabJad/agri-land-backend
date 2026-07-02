from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.database import get_db
from app.models import DiagnosisSession, Farm, Plot

router = APIRouter(tags=["Notifications"])

DIAGNOSIS_LOOKBACK_DAYS = 7


@router.get("/farms/{farm_id}/notifications")
async def list_notifications(farm_id: int, db: AsyncSession = Depends(get_db)):
    """
    Derives real notification objects from data already computed for the farm's plots - low soil
    moisture (from the irrigation rule output), growth-stage transitions, recent diagnosis
    results, and hot/dry weather - instead of a fixed demo list.
    """
    result = await db.execute(
        select(Farm).options(selectinload(Farm.plots)).where(Farm.id == farm_id)
    )
    farm = result.scalar_one_or_none()
    if not farm:
        raise HTTPException(status_code=404, detail="Farm not found")

    notifications = []
    now = datetime.now(timezone.utc)

    # Build a sequential "Plot 1 / Plot 2 …" label for each plot — the identifier stored
    # in the DB is the auto-generated "P-<timestamp>" string which is meaningless to farmers.
    sorted_plots = sorted(farm.plots or [], key=lambda p: p.id)
    plot_seq = {p.id: i + 1 for i, p in enumerate(sorted_plots)}

    for plot in sorted_plots:
        metadata = plot.plot_metadata or {}
        ai_data = metadata.get("ai") or {}
        growth = ai_data.get("growth") or {}
        weather = ai_data.get("weather") or {}
        schedule = ai_data.get("irrigationSchedule") or {}
        plot_name = f"Plot {plot_seq[plot.id]}"

        if schedule.get("needsIrrigation"):
            notifications.append({
                "id": f"irrigation-{plot.id}",
                "type": "irrigation",
                "title": f"Low soil moisture — {plot_name}",
                "detail": schedule.get("reason", "Irrigation recommended."),
                "urgency": schedule.get("urgency", "medium"),
                "timestamp": now.isoformat(),
            })

        if growth.get("stageCode") and growth.get("previousStageCode") and growth["stageCode"] != growth["previousStageCode"]:
            notifications.append({
                "id": f"growth-{plot.id}-{growth['stageCode']}",
                "type": "growth",
                "title": f"Growth milestone — {plot_name}",
                "detail": f"Reached {growth.get('stage', growth['stageCode'])}.",
                "urgency": "low",
                "timestamp": now.isoformat(),
            })

        if weather.get("humidity") is not None and weather.get("tmax") is not None:
            if weather["humidity"] < 40 and weather["tmax"] > 30:
                notifications.append({
                    "id": f"weather-{plot.id}",
                    "type": "weather",
                    "title": f"Hot & dry conditions — {plot_name}",
                    "detail": "Increased water stress risk: low humidity with high temperature.",
                    "urgency": "medium",
                    "timestamp": now.isoformat(),
                })

        diag_result = await db.execute(
            select(DiagnosisSession)
            .where(DiagnosisSession.plot_id == plot.id)
            .where(DiagnosisSession.created_at >= now - timedelta(days=DIAGNOSIS_LOOKBACK_DAYS))
            .order_by(DiagnosisSession.created_at.desc())
            .limit(3)
        )
        for session in diag_result.scalars().all():
            raw = session.final_prediction or session.initial_prediction
            if not raw:
                continue
            # Clean up raw prediction strings like "symptom:Potassium_Deficiency" into
            # "Potassium Deficiency" — strip the "symptom:" prefix and convert underscores.
            cleaned = raw.replace("symptom:", "").replace("_", " ").strip().title()
            notifications.append({
                "id": f"diagnosis-{session.id}",
                "type": "diagnosis",
                "title": f"{cleaned} — {plot_name}",
                "detail": f"Active treatment needed for {cleaned}. Check your chatbot diagnosis for the full recommendation.",
                "urgency": "medium",
                "timestamp": (session.created_at or now).isoformat(),
            })

    notifications.sort(key=lambda n: n["timestamp"], reverse=True)
    return {"notifications": notifications}
