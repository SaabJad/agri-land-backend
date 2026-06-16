import asyncio
from sqlalchemy import select
from app.core.database import AsyncSessionLocal
from app.models import User, Farm, Plot

async def main():
    async with AsyncSessionLocal() as session:
        output = []
        # Get users
        res = await session.execute(select(User))
        users = res.scalars().all()
        output.append(f"Users: {[(u.id, u.email, u.full_name) for u in users]}")

        # Get farms
        res = await session.execute(select(Farm))
        farms = res.scalars().all()
        output.append("Farms:")
        for f in farms:
            output.append(f"  Farm: id={f.id}, identifier={f.farm_identifier}, name={f.name}, user_id={f.user_id}, default_soil={f.default_soil}")

        # Get plots
        res = await session.execute(select(Plot))
        plots = res.scalars().all()
        output.append("Plots:")
        for p in plots:
            output.append(f"  Plot: id={p.id}, identifier={p.plot_identifier}, external_id={p.external_plot_id}, farm_id={p.farm_id}, crop_details={p.crop_details}, soil_details={p.soil_details}, plot_metadata={p.plot_metadata}")
            
        with open("db_dump.txt", "w", encoding="utf-8") as f_out:
            f_out.write("\n".join(output))
        print("Done writing to db_dump.txt")

if __name__ == '__main__':
    asyncio.run(main())
