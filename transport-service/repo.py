# transport-service/repo.py
from __future__ import annotations
from sqlalchemy.ext.asyncio import AsyncSession
from models import DayRoute, Leg

async def insert_day_route(session: AsyncSession, user_id: str, city: str | None, day: int, mode: str, totals: dict) -> str:
    r = DayRoute(user_id=user_id, city=city, day=day, mode=mode, totals=totals or {})
    session.add(r)
    await session.flush()
    return r.id

async def bulk_insert_legs(session: AsyncSession, route_id: str, legs: list[dict]) -> None:
    objs = [
        Leg(
            route_id=route_id,
            frm=l["from"],
            to=l["to"],
            mode=l["mode"],
            distance_m=int(l["distance_m"]),
            duration_sec=int(l["duration_sec"]),
        )
        for l in legs
    ]
    session.add_all(objs)
    await session.flush()
