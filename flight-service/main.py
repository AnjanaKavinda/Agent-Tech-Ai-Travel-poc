from __future__ import annotations
import os, time
from typing import Dict, Any, List
from fastapi import FastAPI, Header, HTTPException
from pydantic import BaseModel
from shared.schemas.domain import FlightQuery, FlightOption

app = FastAPI(title="flight-service", version="0.2.0")

MOCK_MODE = os.getenv("MOCK_MODE", "true").lower() in ("1","true","yes")
CACHE_TTL = 60  # seconds

# naive in-memory idempotency cache
_cache: Dict[str, Dict[str, Any]] = {}

@app.get("/health")
async def health(): return {"status": "ok"}

@app.post("/search", response_model=List[Dict[str, Any]])
async def search(q: FlightQuery, idempotency_key: str | None = Header(default=None, alias="Idempotency-Key")):
    key = idempotency_key or f"{q.origin}-{q.destination}-{q.depart_date}-{q.return_date}-{q.pax}-{q.max_price}"
    now = time.time()
    if key in _cache and now - _cache[key]["ts"] < CACHE_TTL:
        return _cache[key]["data"]

    if MOCK_MODE:
        data = [
            FlightOption(
                id="FL001", price=710.0, carrier="TG",
                segments=[{"from": q.origin, "to": q.destination, "dep": f"{q.depart_date}T10:10", "arr": f"{q.depart_date}T15:25"}],
                meta={"provider": "amadeus-mock"}
            ).model_dump(),
            FlightOption(
                id="FL002", price=780.0, carrier="SQ",
                segments=[{"from": q.origin, "to": q.destination, "dep": f"{q.depart_date}T11:50", "arr": f"{q.depart_date}T17:05"}],
                meta={"provider": "amadeus-mock"}
            ).model_dump(),
        ]
    else:
        # TODO: Replace with real Amadeus call
        raise HTTPException(status_code=501, detail="live_provider_not_implemented")

    _cache[key] = {"ts": now, "data": data}
    return data
