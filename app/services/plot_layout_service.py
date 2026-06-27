from __future__ import annotations

from typing import Tuple

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Farm, Plot

# Gap kept between adjacent plots, in the farm's own dimension_unit (meters for every farm
# created so far). Small enough that Unity's farmWorldScale shrinks it to a sliver, but non-zero
# so adjacent plots never touch/overlap due to float rounding.
PLOT_MARGIN = 1.0


async def compute_next_plot_position(
    db: AsyncSession, farm: Farm, new_width: float, new_length: float
) -> Tuple[float, float, float]:
    """
    Farmers are never asked where a plot sits - they only describe its size/crop/soil. This
    packs each new plot into the next free spot on the farm: immediately to the right of the
    previous plot, wrapping to a new row once a row would run past the farm's width. That keeps
    every farm gap-free and overlap-free without any manual placement, and gives Unity (which
    reads position_x/position_z verbatim) a real, known position for every plot.
    """
    result = await db.execute(
        select(Plot).where(Plot.farm_id == farm.id).order_by(Plot.id)
    )
    existing_plots = result.scalars().all()

    if not existing_plots:
        return (0.0, 0.0, 0.0)

    # Re-derive the current row from already-saved positions rather than storing extra packing
    # state: the last-created plot tells us which row is "current" (its position_z), and the
    # tallest/rightmost plot already in that row tells us where the next one starts.
    last_plot = existing_plots[-1]
    row_z = last_plot.position_z or 0.0
    row_plots = [p for p in existing_plots if (p.position_z or 0.0) == row_z]
    row_height = max((p.length or 0.0) for p in row_plots)
    row_right_edge = max((p.position_x or 0.0) + (p.width or 0.0) for p in row_plots)

    farm_width = farm.width or 0.0
    candidate_x = row_right_edge + PLOT_MARGIN

    if farm_width > 0 and candidate_x + new_width > farm_width:
        new_row_z = row_z + row_height + PLOT_MARGIN
        return (0.0, 0.0, new_row_z)

    return (candidate_x, 0.0, row_z)
