from __future__ import annotations
import os, asyncio, json
from typing import Dict, Any, Optional, List, Callable

import httpx
from fastapi import FastAPI, Header, HTTPException
from pydantic import BaseModel, Field
from redis import asyncio as redis_async
from db.session import get_session, ping_db, ensure_schema

from llm.gemini_client import GeminiClient  # <— NEW import

# ------------------------------------------------------------------------------
# Feature flags / env
# ------------------------------------------------------------------------------
USE_LLM = os.getenv("PLANNER_USE_LLM", "0").lower() in {"1", "true", "yes", "on"}

# ------------------------------------------------------------------------------
# Downstream client with retries
# ------------------------------------------------------------------------------
class ServiceClient:
    def __init__(self, base_url: str, default_headers: Optional[Dict[str, str]] = None):
        self.base_url = base_url.rstrip("/")
        self.default_headers = default_headers or {}

    async def post_json(
        self,
        path: str,
        json: Dict[str, Any],
        extra_headers: Optional[Dict[str, str]] = None,
        timeout: Optional[httpx.Timeout] = None,
        retries: int = 2,
        backoff: float = 0.4,
    ) -> Any:
        url = f"{self.base_url}{path}"
        headers = {**self.default_headers, **(extra_headers or {})}
        timeout = timeout or httpx.Timeout(8.0, connect=2.0)
        last_err = None
        async with httpx.AsyncClient(timeout=timeout) as cli:
            for attempt in range(retries + 1):
                try:
                    r = await cli.post(url, json=json, headers=headers)
                    r.raise_for_status()
                    return r.json()
                except Exception as e:
                    last_err = e
                    await asyncio.sleep(backoff * (2 ** attempt))
        raise HTTPException(502, f"downstream_error:{type(last_err).__name__}:{last_err}")

# ------------------------------------------------------------------------------
# Repo / app
# ------------------------------------------------------------------------------
from repo import insert_itinerary, bulk_insert_items

app = FastAPI(title="travel-planner-service", version="1.0.2")

SERVICE_TOKEN = os.getenv("SERVICE_TOKEN", "internal")
HEADERS = {"X-Service-Auth": SERVICE_TOKEN}

# SIGHTSEEING_URL = os.getenv("SIGHTSEEING_URL", "http://sightseeing-service:8000")
# DINING_URL      = os.getenv("DINING_URL", "http://dining-service:8000")
# TRANSPORT_URL   = os.getenv("TRANSPORT_URL", "http://transport-service:8000")

SIGHTSEEING_URL = os.getenv("SIGHTSEEING_URL", "http://localhost:8004")
DINING_URL      = os.getenv("DINING_URL", "http://localhost:8003")
TRANSPORT_URL   = os.getenv("TRANSPORT_URL", "http://localhost:8005")

sight_cli     = ServiceClient(SIGHTSEEING_URL, HEADERS)
dining_cli    = ServiceClient(DINING_URL, HEADERS)
transport_cli = ServiceClient(TRANSPORT_URL, HEADERS)

RESULT_LIMIT          = int(os.getenv("RESULT_LIMIT", "12"))
MAX_PARALLEL_CALLS    = int(os.getenv("MAX_PARALLEL_CALLS", "4"))
PER_CALL_TIMEOUT_SECS = float(os.getenv("PER_CALL_TIMEOUT_SECS", "10.0"))

REDIS_URL = os.getenv("REDIS_URL", "")
_redis: Optional[redis_async.Redis] = None

async def _get_redis() -> Optional[redis_async.Redis]:
    global _redis
    if not REDIS_URL:
        return None
    if _redis is None:
        _redis = redis_async.from_url(REDIS_URL, decode_responses=True)
    return _redis

async def cache_get(k: str) -> Optional[str]:
    r = await _get_redis()
    return await r.get(k) if r else None

async def cache_set(k: str, v: str, ttl: int = 600):
    r = await _get_redis()
    if r:
        await r.set(k, v, ex=ttl)

@app.on_event("shutdown")
async def shutdown():
    global _redis
    if _redis:
        try:
            _redis.close()
        finally:
            _redis = None

# ------------------------------------------------------------------------------
# Schemas
# ------------------------------------------------------------------------------
class PlannerRequest(BaseModel):
    user_id: str
    origin: Optional[str] = None
    destination: Optional[str] = None
    depart_date: Optional[str] = None
    return_date: Optional[str] = None
    pax: int = 1
    budget: Optional[float] = None
    prefs: Dict[str, Any] = Field(default_factory=dict)
    experience_queries: List[str] = Field(default_factory=list)

class ItineraryItem(BaseModel):
    day: int
    start_time: str
    end_time: str
    title: str
    location: str
    tags: List[str] = Field(default_factory=list)
    meta: Dict[str, Any] = Field(default_factory=dict)

class PlannerResponse(BaseModel):
    itinerary: List[ItineraryItem] = Field(default_factory=list)
    errors: Dict[str, str] = Field(default_factory=dict)

# ------------------------------------------------------------------------------
# Health + startup
# ------------------------------------------------------------------------------
@app.get("/health")
async def health():
    return {"status": "ok"}

@app.get("/ready")
async def ready():
    try:
        ok = await ping_db()
    except Exception:
        ok = False
    if not ok:
        raise HTTPException(503, "db_unavailable")
    return {"status": "ready"}

@app.on_event("startup")
async def _startup():
    try:
        await ensure_schema()
    except Exception as e:
        print("planner ensure_schema error:", e)

# ------------------------------------------------------------------------------
# Helpers
# ------------------------------------------------------------------------------
def _get_system_prompt() -> str:
    return ("You are an expert travel planner. Return only JSON "
            "{'itinerary':[{'day':1,'start_time':'09:00','end_time':'11:00','title':'...',"
            "'location':'<city>','tags':['sightseeing'|'dining']}]}")

def _normalize_sight_items(raw: Any, city: str) -> List[Dict[str, Any]]:
    items: List[Dict[str, Any]] = []
    if isinstance(raw, dict):
        raw_list = raw.get("items")
        if raw_list is None:
            raw_list = raw.get("results")
        if raw_list is None:
            raw_list = []
    elif isinstance(raw, list):
        raw_list = raw
    else:
        raw_list = []

    for r in raw_list:
        if not isinstance(r, dict):
            continue
        title = r.get("title") or r.get("name") or "Sight"
        lat = r.get("lat")
        lng = r.get("lng")
        if lat is None or lng is None:
            loc = (r.get("geometry") or {}).get("location") if isinstance(r, dict) else None
            if isinstance(loc, dict):
                lat = loc.get("lat", lat)
                lng = loc.get("lng", lng)

        score = float(r.get("score") or r.get("rating") or 0.0)
        src_tags = r.get("tags") or r.get("types") or []
        tags = [str(t).lower() for t in src_tags if t is not None]
        if "sightseeing" not in tags:
            tags.append("sightseeing")
        rid = r.get("id") or r.get("place_id") or title.lower()

        items.append({
            "id": rid,
            "title": title,
            "score": score,
            "location": city,
            "tags": tags,
            "lat": lat,
            "lng": lng,
            "meta": r,
        })
    return items

def _normalize_dining_items_from_suggest(resp: Dict[str, Any], city: str, limit: int) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    restaurants = (resp or {}).get("restaurants") or []
    for city_block in restaurants:
        rec = (city_block or {}).get("recommendations") or {}
        for bucket in ("breakfast", "lunch", "dinner"):
            for r in rec.get(bucket, [])[:limit]:
                title = r.get("name") or "Restaurant"
                out.append({
                    "id": r.get("Maps_url") or title.lower(),
                    "title": title,
                    "score": float(r.get("rating") or 0.0),
                    "location": city,
                    "tags": ["dining"],
                    "lat": r.get("location_latitude"),
                    "lng": r.get("location_longitude"),
                    "meta": {
                        "type": r.get("type"), "price": r.get("price"), "address": r.get("address"),
                        "lat": r.get("location_latitude"), "lng": r.get("location_longitude"),
                        "phone": r.get("phone_number"), "url": r.get("business_url"),
                        "maps": r.get("Maps_url"), "bucket": bucket,
                        "open_hours": r.get("open_hours"), "details": r.get("details"),
                        "description": r.get("description"),
                    }
                })
    seen, dedup = set(), []
    for it in out:
        k = it["id"]
        if k in seen:
            continue
        seen.add(k); dedup.append(it)
    return dedup[:limit]

async def _gather(tasks: Dict[str, asyncio.Task]) -> tuple[Dict[str, Any], Dict[str, str]]:
    res, errs = {}, {}
    for name, t in tasks.items():
        try:
            res[name] = await t
        except Exception as e:
            errs[name] = str(e)
    return res, errs

def _call_or_fallback(name: str, mod, args: List[Any], fb: Callable):
    if mod and hasattr(mod, name):
        return getattr(mod, name)(*args)
    return fb(*args)

def _merge_dedupe_fallback(*groups: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    out, seen = [], set()
    for g in groups:
        for it in g or []:
            key = str(it.get("id") or "").strip() or (it.get("title", "").strip().lower())
            if key in seen:
                continue
            seen.add(key); out.append(it)
    return out

def _rank_fallback(items: List[Dict[str, Any]], prefs: Dict[str, Any] | None = None) -> List[Dict[str, Any]]:
    iz = []
    for it in items:
        it2 = dict(it); it2["rank_score"] = float(it.get("score") or 0.0)
        iz.append(it2)
    iz.sort(key=lambda x: (x.get("rank_score", 0.0), x.get("score", 0.0), x.get("title", "")), reverse=True)
    return iz

# ------------------------------------------------------------------------------
# LLM composition using the separate client
# ------------------------------------------------------------------------------
def _llm_enabled() -> bool:
    return USE_LLM and GeminiClient.available() and (
        os.getenv("GOOGLE_GEMINI_API_KEY") or os.getenv("GOOGLE_GEMINI_API_KEY")
    )

async def _compose_day_one(city: str, items: List[Dict[str, Any]]) -> List[ItineraryItem] | None:
    # if not _llm_enabled():
    #     return None

    client = GeminiClient.from_env()
    prompt = f"""{_get_system_prompt()}
City: {city}
Candidates: {json.dumps(items, ensure_ascii=False)}
Return ONLY JSON:
{{"itinerary":[{{"day":1,"start_time":"09:00","end_time":"11:00","title":"...", "location":"{city}","tags":["sightseeing"]}},{{"day":1,"start_time":"12:30","end_time":"13:30","title":"...", "location":"{city}","tags":["dining"]}}]}}
"""
    try:
        data = await client.generate_json(prompt)
        its = data.get("itinerary") or []
        return [ItineraryItem(**i) for i in its if isinstance(i, dict)]
    except Exception:
        return None

def _fallback_day_one(city: str, items: List[Dict[str, Any]]) -> List[ItineraryItem]:
    sight = next((x for x in items if "sightseeing" in [t.lower() for t in x.get("tags", [])]), None) or (items[0] if items else None)
    dine  = next((x for x in items if "dining" in [t.lower() for t in x.get("tags", [])]), None)
    out: List[ItineraryItem] = []
    if sight:
        out.append(ItineraryItem(day=1, start_time="09:00", end_time="11:00",
                                 title=sight.get("title","Sight"), location=city,
                                 tags=["sightseeing"], meta={"lat": sight.get("lat"), "lng": sight.get("lng")}))
    if dine:
        out.append(ItineraryItem(day=1, start_time="12:30", end_time="13:30",
                                 title=dine.get("title","Lunch"), location=city,
                                 tags=["dining"], meta={"lat": dine.get("lat"), "lng": dine.get("lng")}))
    return out

# ------------------------------------------------------------------------------
# Endpoint
# ------------------------------------------------------------------------------
@app.post("/plan_experience", response_model=PlannerResponse)
async def plan_experience(
    req: PlannerRequest,
    idempotency_key: Optional[str] = Header(default=None, alias="Idempotency-Key")
):
    if not req.destination:
        raise HTTPException(400, "destination_required")

    city = req.destination
    timeout = httpx.Timeout(PER_CALL_TIMEOUT_SECS, connect=2.0)
    headers = {"Idempotency-Key": idempotency_key} if idempotency_key else None
    sem = asyncio.Semaphore(MAX_PARALLEL_CALLS)

    async def _post(cli: ServiceClient, path: str, payload: Dict[str, Any]):
        async with sem:
            return await cli.post_json(path, json=payload, extra_headers=headers, timeout=timeout)

    fan_key = f"planner:fan:v2:{city}:{hash(json.dumps(req.prefs, sort_keys=True))}:{RESULT_LIMIT}"
    cached = await cache_get(fan_key)
    if cached:
        try:
            fanout = json.loads(cached)
            sights_items, dining_items = fanout.get("sights", []), fanout.get("dining", [])
        except Exception:
            sights_items = dining_items = []
    else:
        sight_payload = {"city": city, "prefs": req.prefs, "limit": min(RESULT_LIMIT, 12)}
        dining_payload = {
            "locations": [{
                "city": city,
                "in_date": req.depart_date or "2025-01-01",
                "out_date": req.return_date or (req.depart_date or "2025-01-01"),
            }],
            "user_preferences": {
                "diet": req.prefs.get("diet") if isinstance(req.prefs.get("diet"), list) else None,
                "cuisine": req.prefs.get("cuisine") if isinstance(req.prefs.get("cuisine"), list) else None,
                "extra_preferences": req.prefs.get("extra_preferences") if isinstance(req.prefs.get("extra_preferences"), dict) else None
            }
        }
        tasks = {
            "sights_raw": asyncio.create_task(_post(sight_cli, "/search", sight_payload)),
            "dining_raw": asyncio.create_task(_post(dining_cli, "/suggest", dining_payload)),
        }
        results, _ = await _gather(tasks)
        sights_items = _normalize_sight_items(results.get("sights_raw"), city)
        dining_items = _normalize_dining_items_from_suggest(results.get("dining_raw") or {}, city, min(RESULT_LIMIT, 12))
        await cache_set(fan_key, json.dumps({"sights": sights_items, "dining": dining_items}), ttl=300)

    try:
        import utilities as planner_utils  # optional
    except Exception:
        planner_utils = None

    merged = _call_or_fallback("merge_deduplicate_items", planner_utils, [sights_items, dining_items], _merge_dedupe_fallback)
    merged = _call_or_fallback("clamp_budget", planner_utils, [merged, req.budget], lambda items, budget: items)
    ranked = _call_or_fallback("score_and_rank_results", planner_utils, [merged, req.prefs], _rank_fallback)
    top    = _call_or_fallback("select_top_k", planner_utils, [ranked, min(RESULT_LIMIT, 12)], lambda items, k: items[:k])

    itinerary = await _compose_day_one(city, top[:8])
    if not itinerary:
        itinerary = _fallback_day_one(city, top)

    # Persist (non-fatal)
    try:
        async with get_session() as s:
            it_id = await insert_itinerary(s, req.user_id, city, req.model_dump())
            await bulk_insert_items(s, it_id, [i.model_dump() for i in itinerary])
            await s.commit()
    except Exception as e:
        print("planner db error:", e)

    # Optional transport notification (non-fatal)
    def _lookup_coords(title: str) -> Optional[Dict[str, float]]:
        for src in top:
            if str(src.get("title","")).strip().lower() == title.strip().lower():
                lat, lng = src.get("lat"), src.get("lng")
                if isinstance(lat, (int, float)) and isinstance(lng, (int, float)):
                    return {"lat": float(lat), "lng": float(lng)}
        return None

    transport_items: List[Dict[str, Any]] = []
    for it in itinerary:
        coords = (_lookup_coords(it.title) or
                  ({"lat": it.meta.get("lat"), "lng": it.meta.get("lng")} if it.meta else None))
        if coords and coords.get("lat") is not None and coords.get("lng") is not None:
            transport_items.append({
                "id": None,
                "title": it.title,
                "lat": coords["lat"],
                "lng": coords["lng"],
                "day": it.day,
                "dwell_min": 60 if ("dining" in [t.lower() for t in it.tags]) else 90,
                "tags": it.tags,
            })

    if transport_items:
        try:
            asyncio.create_task(transport_cli.post_json("/manage_day_wise_itinerary", {
                "user_id": req.user_id, "city": city,
                "items": transport_items
            }))
        except Exception:
            pass

    return PlannerResponse(itinerary=itinerary, errors={})

# ------------------------------------------------------------------------------
if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8005)
