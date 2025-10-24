from __future__ import annotations
import os, asyncio, time
from typing import List, Dict, Any, Optional
import httpx
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

app = FastAPI(title="sightseeing-service", version="1.0.0", root_path=os.getenv("ROOT_PATH","/sightseeing"))

GOOGLE_MAPS_API_KEY = "AIzaSyCDXOmCn15dQA3DJjub7acGtNFVrPcQVDo"
TEXTSEARCH_URL = "https://places.googleapis.com/v1/places:searchText"
REQUEST_TIMEOUT = float(os.getenv("REQUEST_TIMEOUT_SECS", "10"))
CACHE_TTL_SEC = int(os.getenv("CACHE_TTL_SEC", "300"))
PAGINATION_DELAY_S = float(os.getenv("GOOGLE_PAGINATION_DELAY_SECS", "1.2"))

_cache: Dict[str, Dict[str, Any]] = {}

def cache_get(k: str) -> Optional[Any]:
    ent = _cache.get(k)
    if not ent: return None
    if time.time() - ent["ts"] > CACHE_TTL_SEC:
        _cache.pop(k, None); return None
    return ent["data"]

def cache_set(k: str, v: Any) -> None:
    _cache[k] = {"ts": time.time(), "data": v}

class SearchRequest(BaseModel):
    city: str
    prefs: Dict[str, Any] = Field(default_factory=dict)
    limit: int = Field(default=12, ge=1, le=25)

class Item(BaseModel):
    id: Optional[str] = None
    title: str
    place_id: Optional[str] = None
    lat: Optional[float] = None
    lng: Optional[float] = None
    day: int = 1
    dwell_min: Optional[int] = None
    tags: List[str] = Field(default_factory=list)

class SearchResponse(BaseModel):
    items: List[Item] = Field(default_factory=list)

@app.get("/health")
async def health(): return {"status": "ok"}

async def _google_search(city: str, limit: int, prefs: Dict[str, Any]) -> List[Dict[str, Any]]:
    if not GOOGLE_MAPS_API_KEY:
        return []

    # Build a human text query (Places v1 expects textQuery)
    kw = ""
    if prefs:
        diet = prefs.get("diet")
        cuisine = prefs.get("cuisine")
        if isinstance(diet, list):
            kw += " " + " ".join(diet)
        if isinstance(cuisine, list):
            kw += " " + " ".join(cuisine)

    query = f"tourist attractions in {city}{kw}".strip()

    # v1: POST + JSON body + headers; use languageCode
    headers = {
        "X-Goog-Api-Key": GOOGLE_MAPS_API_KEY,
        # Ask only for what we use; keeps payloads small and avoids “invalid field” errors
        "X-Goog-FieldMask": (
            "places.id,places.displayName,places.location,places.rating,places.types,nextPageToken"
        ),
    }

    out: List[Dict[str, Any]] = []
    next_page_token: Optional[str] = None

    async with httpx.AsyncClient(timeout=REQUEST_TIMEOUT) as cli:
        while len(out) < limit:
            body = {
                "textQuery": query,
                "languageCode": "en",
            }
            if next_page_token:
                body["pageToken"] = next_page_token

            r = await cli.post(TEXTSEARCH_URL, headers=headers, json=body)
            r.raise_for_status()
            data = r.json() or {}

            # v1 returns places[], not results[]
            places = data.get("places", []) or []
            out.extend(places)

            next_page_token = data.get("nextPageToken")
            if not next_page_token or not places:
                break

            # Respect server-side pagination pacing
            await asyncio.sleep(PAGINATION_DELAY_S)

    return out[:limit]


def _normalize(results: List[Dict[str, Any]]) -> List[Item]:
    items: List[Item] = []
    for i, p in enumerate(results):
        # v1 shapes
        pid = p.get("id")
        disp = p.get("displayName") or {}
        title = (disp.get("text") or "Sight").strip()

        loc = p.get("location") or {}
        lat = loc.get("latitude")
        lng = loc.get("longitude")

        rating = p.get("rating")
        types = p.get("types") or []
        tags = ["sightseeing"] + (types[:3] if isinstance(types, list) else [])

        if rating is not None:
            try:
                tags.append(f"rating:{float(rating)}")
            except Exception:
                pass

        items.append(Item(
            id=pid or f"sight-{i}",
            title=title,
            place_id=pid,
            lat=lat,
            lng=lng,
            day=1,
            dwell_min=90,
            tags=tags
        ))
    return items


@app.post("/search", response_model=SearchResponse)
async def search(req: SearchRequest) -> SearchResponse:
    print("Calling Search------------------API")
    city = (req.city or "").strip()
    if not city:
        raise HTTPException(400, "missing_city")
    ck = f"sights:{city}:{req.limit}:{hash(jsonable(req.prefs))}"
    cached = cache_get(ck)
    if cached:
        return SearchResponse(items=[Item(**x) for x in cached])
    raw = await _google_search(city, req.limit, req.prefs)
    items = _normalize(raw)
    cache_set(ck, [x.model_dump() for x in items])
    print("----------------------")
    print(items)
    return SearchResponse(items=items)

def jsonable(d: Dict[str, Any]) -> str:
    try:
        import json
        return json.dumps(d, sort_keys=True)
    except Exception:
        return str(d)

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8003)