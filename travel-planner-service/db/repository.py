from sqlalchemy.ext.asyncio import AsyncSession
from .models import Itinerary, ItineraryItem

async def insert_itinerary(session: AsyncSession, user_id: str, city: str, params: dict) -> str:
    it = Itinerary(user_id=user_id, city=city, params=params or {})
    session.add(it)
    await session.flush()
    return it.id

async def bulk_insert_items(session: AsyncSession, it_id: str, items: list[dict]):
    rows = []
    for i in items:
        rows.append(ItineraryItem(
            itinerary_id=it_id,
            day=i["day"], start_time=i["start_time"], end_time=i["end_time"],
            title=i["title"], location=i.get("location",""), tags=i.get("tags", []), meta=i.get("meta", {})
        ))
    session.add_all(rows)
    await session.flush()
