# travel-planner-service/repo.py
from __future__ import annotations

import json
from typing import Any, Dict, List

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession


async def insert_itinerary(
    s: AsyncSession, user_id: str, city: str, request_payload: Dict[str, Any]
) -> int:
    """
    Persist the request context (as JSONB) and return the new itinerary id.
    NOTE: asyncpg with raw SQL + CAST(:param AS JSONB) expects a JSON **string**,
          not a Python dict.
    """
    sql = text(
        """
        INSERT INTO itineraries (user_id, city, request_payload)
        VALUES (:user_id, :city, CAST(:payload AS JSONB))
        RETURNING id
        """
    )
    res = await s.execute(
        sql,
        {
            "user_id": user_id,
            "city": city,
            "payload": json.dumps(request_payload),  # <-- important
        },
    )
    row = res.fetchone()
    return int(row[0]) if row else 0


async def bulk_insert_items(
    s: AsyncSession, itinerary_id: int, items: List[Dict[str, Any]]
) -> None:
    """
    Insert finalized itinerary items.
    We store tags as a native array (SQLAlchemy will adapt properly),
    and meta as JSONB (so we pass a JSON **string**).
    """
    if not items:
        return

    sql = text(
        """
        INSERT INTO itinerary_items
            (itinerary_id, day, start_time, end_time, title, location, tags, meta)
        VALUES
            (:itinerary_id, :day, :start_time, :end_time, :title, :location, :tags, CAST(:meta AS JSONB))
        """
    )

    for i in items:
        params = {
            "itinerary_id": itinerary_id,
            "day": int(i["day"]),
            "start_time": i["start_time"],
            "end_time": i["end_time"],
            "title": i["title"],
            "location": i["location"],
            "tags": i.get("tags") or [],
            # meta must be stringified for CAST(:meta AS JSONB)
            "meta": json.dumps(i.get("meta") or {}),
        }
        await s.execute(sql, params)
