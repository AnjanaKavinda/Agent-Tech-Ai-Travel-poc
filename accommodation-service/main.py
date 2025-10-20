from __future__ import annotations
import os, time
from typing import Dict, Any, List
from fastapi import FastAPI, Header, HTTPException
from shared.schemas.domain import HotelQuery, HotelOption

app = FastAPI(title="accommodation-service", version="0.2.0")

MOCK_MODE = os.getenv("MOCK_MODE", "true").lower() in ("1","true","yes")
CACHE_TTL = 60
_cache: Dict[str, Dict[str, Any]] = {}

@app.get("/health")
async def health(): return {"status": "ok"}

@app.post("/search", response_model=List[Dict[str, Any]])
async def search(q: HotelQuery, idempotency_key: str | None = Header(default=None, alias="Idempotency-Key")):
    key = idempotency_key or f"{q.city}-{q.checkin}-{q.checkout}-{q.guests}-{q.stars_min}-{q.max_price}"
    now = time.time()
    if key in _cache and now - _cache[key]["ts"] < CACHE_TTL:
        return _cache[key]["data"]

    if MOCK_MODE:
        data = [
            HotelOption(id="H001", name=f"{q.city} Grand", price=95.0, address=f"{q.city} Center", rating=4.3,
                        meta={"provider":"tripadvisor-mock"}).model_dump(),
            HotelOption(id="H002", name=f"{q.city} Riverside", price=120.0, address=f"{q.city} Riverside", rating=4.5,
                        meta={"provider":"tripadvisor-mock"}).model_dump(),
        ]
    else:
        # TODO: TripAdvisor/Booking.com integration
        raise HTTPException(status_code=501, detail="live_provider_not_implemented")

    _cache[key] = {"ts": now, "data": data}
    return data

