from __future__ import annotations
from typing import Dict, Any, List
from sqlalchemy.ext.asyncio import AsyncSession

async def insert_day_route(s: AsyncSession, user_id: str, city: str | None, day: int, mode: str, totals: Dict[str, Any]) -> int:
    res = await s.execute("""
      INSERT INTO day_routes(user_id, city, day, mode, totals)
      VALUES (:u, :c, :d, :m, :t::jsonb) RETURNING id
    """, {"u": user_id, "c": city, "d": day, "m": mode, "t": totals})
    return res.scalar_one()

async def bulk_insert_legs(s: AsyncSession, route_id: int, legs: List[Dict[str, Any]]) -> None:
    if not legs: return
    await s.execute("""
      INSERT INTO route_legs(route_id, frm, to, mode, distance_m, duration_sec)
      SELECT :rid, x.frm, x.to, x.mode, x.distance_m, x.duration_sec
      FROM jsonb_to_recordset(:payload::jsonb) AS x(frm text, to text, mode text, distance_m int, duration_sec int)
    """, {"rid": route_id, "payload": legs})
