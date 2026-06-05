import asyncio
import random
from datetime import datetime, timezone
from sqlalchemy import select
from sqlalchemy.orm.attributes import flag_modified

from app.core.database import AsyncSessionLocal
from app.models.plot import Plot
from app.services.cache_service import invalidate_farm_context_cache

async def compute_plot_ai_data(plot_id: int):
    """
    Simulates the AI computation for a specific plot's growth, weather, and agronomy data.
    Runs asynchronously and updates the Plot record.
    """
    # Small delay to simulate computation/external API calls
    await asyncio.sleep(2)
    
    async with AsyncSessionLocal() as session:
        result = await session.execute(select(Plot).where(Plot.id == plot_id))
        plot = result.scalar_one_or_none()
        
        if not plot:
            print(f"[AI Computation] Plot {plot_id} not found.")
            return

        print(f"[AI Computation] Computing data for plot {plot_id}...")

        # Get planting date to simulate realistic growth data if available
        crop_json = plot.crop_details or {}
        planting_date_str = crop_json.get("plantingDate")
        
        days_since_planting = 0
        if planting_date_str:
            try:
                # Remove 'Z' for fromisoformat or handle appropriately
                if planting_date_str.endswith("Z"):
                    planting_date_str = planting_date_str[:-1] + "+00:00"
                planting_date = datetime.fromisoformat(planting_date_str)
                now = datetime.now(timezone.utc)
                delta = now - planting_date
                days_since_planting = max(0, delta.days)
            except Exception as e:
                print(f"[AI Computation] Date parsing error: {e}")

        # Simulate Growth Stage
        growth_stages = ["Emergence", "Vegetative", "Flowering", "Yield Formation", "Ripening"]
        stage_idx = min(days_since_planting // 15, len(growth_stages) - 1)
        current_stage = growth_stages[stage_idx]

        # Simulate Weather Data (Randomized for realism)
        tmax = round(random.uniform(22.0, 35.0), 1)
        tmin = round(random.uniform(10.0, 20.0), 1)
        
        # Build AI Data Dictionary
        ai_data = {
            "ai": {
                "growth": {
                    "stage": current_stage,
                    "confidence": round(random.uniform(0.7, 0.98), 2),
                    "daysSincePlanting": days_since_planting
                },
                "weather": {
                    "tmax": tmax,
                    "tmin": tmin,
                    "humidity": random.randint(40, 80),
                    "rainfall": round(random.uniform(0.0, 15.0), 1)
                },
                "agronomy": {
                    "gdd": round((tmax + tmin) / 2 - 10, 1), # Simplified GDD formula
                    "cumulativeGdd": round(days_since_planting * 12.5, 1) # Fake cumulative
                }
            }
        }

        # Ensure plot_metadata is a dict
        if not isinstance(plot.plot_metadata, dict):
            plot.plot_metadata = {}

        # Update metadata and flag it as modified for SQLAlchemy to detect JSON change
        plot.plot_metadata.update(ai_data)
        flag_modified(plot, "plot_metadata")
        
        await session.commit()
        if plot.farm_id:
            await invalidate_farm_context_cache(plot_id=plot.id, farm_id=plot.farm_id)
        print(f"[AI Computation] Successfully saved AI data for plot {plot_id}.")
