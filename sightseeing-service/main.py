from __future__ import annotations
import os, asyncio, time
from typing import List, Dict, Any, Optional
import httpx
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

app = FastAPI(title="sightseeing-service", version="1.0.0", root_path=os.getenv("ROOT_PATH","/sightseeing"))

GOOGLE_MAPS_API_KEY = os.getenv("GOOGLE_MAPS_API_KEY", "")
TEXTSEARCH_URL = "https://maps.googleapis.com/maps/api/place/textsearch/json"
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
    kw = ""
    if prefs:
        diet = prefs.get("diet"); cuisine = prefs.get("cuisine")
        if isinstance(diet, list):  kw += " " + " ".join(diet)
        if isinstance(cuisine, list): kw += " " + " ".join(cuisine)
    query = f"tourist attractions in {city}{kw}"
    params = {"query": query, "key": GOOGLE_MAPS_API_KEY, "language": "en"}
    out: List[Dict[str, Any]] = []
    async with httpx.AsyncClient(timeout=REQUEST_TIMEOUT) as cli:
        pagetoken = None
        while len(out) < limit:
            p = dict(params)
            if pagetoken:
                p["pagetoken"] = pagetoken
                await asyncio.sleep(PAGINATION_DELAY_S)
            r = await cli.get(TEXTSEARCH_URL, params=p)
            r.raise_for_status()
            data = r.json()
            out.extend(data.get("results", []))
            pagetoken = data.get("next_page_token")
            if not pagetoken or not data.get("results"):
                break
    return out[:limit]

def _normalize(results: List[Dict[str, Any]]) -> List[Item]:
    items: List[Item] = []
    for i, r in enumerate(results):
        title = r.get("name") or "Sight"
        pid = r.get("place_id")
        loc = (r.get("geometry") or {}).get("location") or {}
        lat, lng = loc.get("lat"), loc.get("lng")
        rating = r.get("rating")
        types = r.get("types") or []
        tags = ["sightseeing"] + types[:3]
        if rating: tags.append(f"rating:{rating}")
        items.append(Item(
            id=pid or f"sight-{i}",
            title=title, place_id=pid, lat=lat, lng=lng,
            day=1, dwell_min=90, tags=tags
        ))
    return items

@app.post("/search", response_model=SearchResponse)
async def search(req: SearchRequest) -> SearchResponse:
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
    return SearchResponse(items=items)

def jsonable(d: Dict[str, Any]) -> str:
    try:
        import json
        return json.dumps(d, sort_keys=True)
    except Exception:
        return str(d)
