from __future__ import annotations
from typing import List, Dict, Any, Optional

from sqlalchemy import select, delete
from sqlalchemy.ext.asyncio import AsyncSession

from models import Itinerary, ItineraryItem

async def insert_itinerary(s: AsyncSession, user_id: str, title: Optional[str] = None) -> Itinerary:
    it = Itinerary(user_id=user_id, title=title)
    s.add(it)
    await s.flush()
    return it

async def bulk_insert_items(s: AsyncSession, itinerary_id: str, items: List[Dict[str, Any]]) -> None:
    for it in items:
        s.add(
            ItineraryItem(
                itinerary_id=itinerary_id,
                day=it.get("day"),
                kind=it.get("kind"),
                payload=it.get("payload"),
            )
        )
    await s.flush()

async def get_itinerary(s: AsyncSession, itinerary_id: str) -> Optional[Itinerary]:
    q = await s.execute(select(Itinerary).where(Itinerary.id == itinerary_id))
    return q.scalar_one_or_none()

async def delete_itinerary(s: AsyncSession, itinerary_id: str) -> None:
    await s.execute(delete(ItineraryItem).where(ItineraryItem.itinerary_id == itinerary_id))
    await s.execute(delete(Itinerary).where(Itinerary.id == itinerary_id))
