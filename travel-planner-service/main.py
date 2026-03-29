# travel-planner-service/main.py
from __future__ import annotations

import os, asyncio, json, time, logging, re
from contextlib import asynccontextmanager
from datetime import date, timedelta
from typing import Dict, Any, Optional, List, Callable, Tuple, Awaitable, Union

import httpx
import uvicorn
from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field, model_validator
from redis import asyncio as redis_async

# ---- DB layer ---------------------------------------------------------------
from db.session import get_session, ping_db, ensure_schema
from repo import insert_itinerary, bulk_insert_items

# ---- LLM client (kept to avoid breaking imports) ----------------------------
from llm.gemini_client import GeminiClient  # noqa: F401

# ---- Accommodation suggester (new feature) ----------------------------------
from accommodation_suggester import AccommodationSuggester

# ---- Old state utils (kept for legacy endpoints) ----------------------------
from utils import (
    call_microservice,
    save_user_state,
    get_user_state,
    create_fresh_state,
    merge_diff_results,
    clean_conflicts_with_truth,

    # helpers used in the new planner too
    extract_place_id_from_maps_url,
    dedupe_and_sort_by_rating,
    compact_dict,
    coords_of,
)
from dotenv import load_dotenv

load_dotenv()
# ==============================================================================
# Logging
# ==============================================================================
LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO").upper()
logging.basicConfig(
    level=getattr(logging, LOG_LEVEL, logging.INFO),
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
)
logger = logging.getLogger("travel-planner")

def _ctx(extra: Dict[str, Any] | None = None, **kwargs) -> Dict[str, Any]:
    d = dict(extra or {})
    d.update({k: v for k, v in kwargs.items() if v is not None})
    return d

# ==============================================================================
# Feature flags / env
# ==============================================================================
RESULT_LIMIT          = int(os.getenv("RESULT_LIMIT", "12"))
MAX_PARALLEL_CALLS    = int(os.getenv("MAX_PARALLEL_CALLS", "4"))
PER_CALL_TIMEOUT_SECS = float(os.getenv("PER_CALL_TIMEOUT_SECS", "10.0"))
SERVICE_TOKEN         = os.getenv("SERVICE_TOKEN", "internal")

# ---- Service URLs ------------------------------------------------------------
SIGHTSEEING_URL = os.getenv("SIGHTSEEING_URL", "http://localhost:8007/sightseeing")
DINING_URL      = os.getenv("DINING_URL", "http://localhost:8008/dining")
TRANSPORT_URL   = os.getenv("TRANSPORT_URL", "http://localhost:8010")  # transport-services

# ==============================================================================
# HTTP client with retries
# ==============================================================================
class ServiceClient:
    def __init__(self, base_url: str, default_headers: Optional[Dict[str, str]] = None):
        self.base_url = base_url.rstrip("/")
        self.default_headers = default_headers or {}
        self._log = logging.getLogger(f"travel-planner.ServiceClient[{self.base_url}]")

    def _mk_timeout(self, t: Union[float, httpx.Timeout, None]) -> httpx.Timeout:
        if isinstance(t, httpx.Timeout):
            return t
        return httpx.Timeout((t or 60.0), connect=10.0)

    async def post_json(
        self,
        path: str,
        json: Dict[str, Any],
        extra_headers: Optional[Dict[str, str]] = None,
        timeout: Union[float, httpx.Timeout, None] = None,
        retries: int = 2,
        backoff: float = 0.4,
    ) -> Any:
        url = f"{self.base_url}{path}"
        headers = {**self.default_headers, **(extra_headers or {})}
        timeout_obj = self._mk_timeout(timeout)

        last_err = None
        async with httpx.AsyncClient(timeout=timeout_obj) as cli:
            for attempt in range(retries + 1):
                t0 = time.time()
                try:
                    self._log.debug("POST begin", extra=_ctx(url=url, attempt=attempt, retries=retries))
                    r = await cli.post(url, json=json, headers=headers)
                    elapsed_ms = int((time.time() - t0) * 1000)
                    try:
                        r.raise_for_status()
                        self._log.info("POST ok", extra=_ctx(url=url, status=r.status_code, elapsed_ms=elapsed_ms))
                        return r.json()
                    except httpx.HTTPStatusError as e:
                        try:
                            detail = e.response.json()
                        except Exception:
                            detail = e.response.text
                        self._log.warning(
                            "POST http_error",
                            extra=_ctx(url=url, status=e.response.status_code, elapsed_ms=elapsed_ms, detail=str(detail))
                        )
                        raise HTTPException(502, f"downstream_error:{e.response.status_code}:{detail}") from e
                except httpx.HTTPStatusError:
                    raise
                except Exception as e:
                    elapsed_ms = int((time.time() - t0) * 1000)
                    last_err = e
                    self._log.warning(
                        "POST exception (will retry if attempts remain)",
                        extra=_ctx(url=url, error_type=e.__class__.__name__, error=str(e),
                                   attempt=attempt, retries=retries, elapsed_ms=elapsed_ms)
                    )
                    if attempt < retries:
                        await asyncio.sleep(backoff * (2 ** attempt))

        self._log.error("POST failed (exhausted retries)", extra=_ctx(url=url, error_type=type(last_err).__name__, error=str(last_err)))
        raise HTTPException(502, f"downstream_error:{type(last_err).__name__}:{last_err}")

HEADERS = {"X-Service-Auth": SERVICE_TOKEN}
sight_cli     = ServiceClient(SIGHTSEEING_URL, HEADERS)
dining_cli    = ServiceClient(DINING_URL, HEADERS)
transport_cli = ServiceClient(TRANSPORT_URL, HEADERS)

# ==============================================================================
# Accommodation Suggester (new feature)
# ==============================================================================
accommodation_suggester = AccommodationSuggester()
logger.info("Accommodation suggester initialized")

# ==============================================================================
# Redis cache (optional) with connection pooling and health check
# ==============================================================================
REDIS_URL = os.getenv("REDIS_URL", "")
_redis: Optional[redis_async.Redis] = None
_redis_health_checked: float = 0.0
REDIS_HEALTH_CHECK_INTERVAL = 60.0  # seconds

async def _get_redis() -> Optional[redis_async.Redis]:
    """Get Redis client with health check and automatic reconnection."""
    global _redis, _redis_health_checked
    if not REDIS_URL:
        return None
    
    now = time.time()
    
    # Check if we need to reconnect (no client or health check interval passed)
    if _redis is None or (now - _redis_health_checked) > REDIS_HEALTH_CHECK_INTERVAL:
        try:
            if _redis is None:
                # Create new connection with connection pooling
                _redis = redis_async.from_url(
                    REDIS_URL,
                    decode_responses=True,
                    socket_connect_timeout=2.0,
                    socket_timeout=2.0,
                    max_connections=10,
                )
                logger.info("Redis connection pool created", extra=_ctx(url=REDIS_URL))
            
            # Perform health check
            await _redis.ping()
            _redis_health_checked = now
            logger.debug("Redis health check passed", extra=_ctx(url=REDIS_URL))
            
        except Exception as e:
            logger.warning("Redis connection failed", extra=_ctx(error=str(e), url=REDIS_URL))
            if _redis:
                try:
                    await _redis.close()
                except Exception:
                    pass
                _redis = None
            return None
    
    return _redis

async def cache_get(k: str) -> Optional[str]:
    r = await _get_redis()
    if not r:
        return None
    try:
        v = await r.get(k)
        logger.debug("cache_get", extra=_ctx(key=k, hit=bool(v)))
        return v
    except Exception as e:
        logger.warning("cache_get error", extra=_ctx(key=k, error=str(e)))
        return None

async def cache_set(k: str, v: str, ttl: int = 300):
    r = await _get_redis()
    if not r:
        return
    try:
        await r.set(k, v, ex=ttl)
        logger.debug("cache_set", extra=_ctx(key=k, ttl=ttl))
    except Exception as e:
        logger.warning("cache_set error", extra=_ctx(key=k, error=str(e)))

# ==============================================================================
# Schemas
# ==============================================================================
class PlannerRequest(BaseModel):
    user_id: str
    origin: Optional[str] = None
    # Accept string or list for multi-city
    destination: Union[str, List[str]]
    depart_date: date
    return_date: date
    pax: int = Field(default=1, ge=1, le=50, description="Number of passengers (1-50)")
    budget: Optional[float] = Field(default=None, ge=0.0, description="Budget in USD, must be non-negative")
    prefs: Dict[str, Any] = Field(default_factory=dict)
    
    # NEW: Accommodation suggestions flag
    include_accommodations: bool = Field(
        default=False, 
        description="Include accommodation suggestions in the response"
    )
    
    # NEW: Trip context for accommodation preferences (optional)
    trip_context: Optional[Dict[str, Any]] = Field(
        default=None,
        description="Full trip context with accommodation_preference, budget breakdown, travelers, etc."
    )

    @model_validator(mode="after")
    def validate_dates(self) -> "PlannerRequest":
        if self.return_date < self.depart_date:
            raise ValueError("return_date must be on or after depart_date")
        return self

class ItineraryItem(BaseModel):
    day: int
    start_time: str
    end_time: str
    title: str
    location: str
    tags: List[str] = Field(default_factory=list)
    meta: Dict[str, Any] = Field(default_factory=dict)

class AccommodationSummary(BaseModel):
    """Summary of accommodation suggestions"""
    total_cities: int = 0
    total_nights: int = 0
    estimated_accommodation_cost: float = 0.0
    accommodation_budget: Optional[float] = None
    within_budget: Optional[bool] = None
    min_rating_filter: float = 3.5
    budget_per_night: Optional[float] = None

class PlannerResponse(BaseModel):
    itinerary: List[ItineraryItem] = Field(default_factory=list)
    errors: Dict[str, str] = Field(default_factory=dict)
    
    # NEW: Accommodation suggestions
    accommodations: Optional[Dict[str, List[Dict[str, Any]]]] = Field(
        default=None,
        description="Accommodation suggestions keyed by 'City_DayX-Y'"
    )
    accommodation_summary: Optional[AccommodationSummary] = Field(
        default=None,
        description="Summary of accommodation costs and budget"
    )

# ==============================================================================
# App + lifecycle
# ==============================================================================
@asynccontextmanager
async def lifespan(app: FastAPI):
    # startup
    logger.info("planner startup")
    try:
        await ensure_schema()
    except Exception as e:
        logger.warning("planner ensure_schema error (will run without persistence): %s", str(e))

    yield

    # shutdown
    logger.info("planner shutdown")
    global _redis
    if _redis:
        try:
            _redis.close()
            logger.info("redis closed")
        finally:
            _redis = None

app = FastAPI(title="travel-planner-service", version="1.3.0", lifespan=lifespan)

# Global exception handlers
@app.exception_handler(HTTPException)
async def http_exception_handler(req: Request, exc: HTTPException):
    logger.warning("HTTPException", extra=_ctx(endpoint=req.url.path, status=exc.status_code, detail=str(exc.detail)))
    return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail})

@app.exception_handler(Exception)
async def unhandled_exception_handler(req: Request, exc: Exception):
    logger.error(
        "Unhandled exception",
        extra=_ctx(endpoint=req.url.path, error_type=exc.__class__.__name__, error=str(exc)),
        exc_info=True,
    )
    return JSONResponse(status_code=500, content={"detail": f"internal_error:{exc.__class__.__name__}:{str(exc)}"})

@app.get("/health")
async def health():
    return {"status": "ok"}

@app.get("/ready")
async def ready():
    """
    Readiness check. Service is ready if:
    - Database is available (if configured), OR
    - Running in no-persistence mode
    """
    from db.session import DB_ENABLED
    
    if not DB_ENABLED:
        logger.info("Service ready (no-persistence mode)")
        return {"status": "ready", "persistence": False}
    
    try:
        ok = await ping_db()
    except Exception as e:
        logger.warning("db ping failed", extra=_ctx(error=str(e)))
        ok = False
    
    if not ok:
        raise HTTPException(503, "db_unavailable")
    
    return {"status": "ready", "persistence": True}

# ==============================================================================
# Normalizers (sightseeing / dining) — unchanged behavior
# ==============================================================================
def _normalize_sight_items(raw: Any, city: str) -> List[Dict[str, Any]]:
    raw_list: List[Dict[str, Any]] = []
    if isinstance(raw, dict):
        raw_list = raw.get("items") or raw.get("results") or raw.get("data") or []
    elif isinstance(raw, list):
        raw_list = raw

    def _rating_from(r: Dict[str, Any]) -> float | None:
        if isinstance(r.get("rating"), (int, float)):
            return float(r["rating"])
        for t in r.get("tags") or []:
            if isinstance(t, str) and t.startswith("rating:"):
                try:
                    return float(t.split(":", 1)[1])
                except Exception:
                    pass
        return None

    items: List[Dict[str, Any]] = []
    for r in raw_list:
        if not isinstance(r, dict):
            continue

        title = r.get("title") or r.get("name") or "Sight"
        lat = r.get("lat"); lng = r.get("lng")
        if (lat is None or lng is None) and isinstance(r.get("geometry"), dict):
            loc = (r["geometry"] or {}).get("location") or {}
            lat = loc.get("lat", lat); lng = loc.get("lng", lng)

        place_id = r.get("place_id") or r.get("id")
        rid = place_id or (title.strip().lower())

        src_tags = r.get("tags") or r.get("types") or []
        tags = [str(t).lower() for t in src_tags if t is not None]
        if "sightseeing" not in tags:
            tags.append("sightseeing")

        rating = _rating_from(r)
        dwell_min = None
        try:
            if r.get("dwell_min") is not None:
                dwell_min = int(r["dwell_min"])
        except Exception:
            dwell_min = None

        score = float(r.get("score") or rating or 0.0)

        # ✅ Extract images from sightseeing service response
        images = r.get("images") or []

        meta = compact_dict({
            "place_id": place_id,
            "map_url": r.get("map_url"),
            "directions_url": r.get("directions_url"),
            "types_raw": r.get("types"),
            "images": images,  # ✅ Add images to meta
            "raw": r,
        })

        items.append({
            "id": rid,
            "title": title,
            "location": city,
            "score": score,
            "rating": rating,
            "dwell_min": dwell_min,
            "tags": tags,
            "lat": lat,
            "lng": lng,
            "images": images,  # ✅ Also add to top level for easy access
            "meta": meta,
        })

    cleaned = dedupe_and_sort_by_rating(items)
    logger.info("normalize_sight_items", extra=_ctx(city=city, count=len(cleaned)))
    return cleaned

def _normalize_dining_items_from_suggest(resp: Dict[str, Any], city: str, limit: int) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    restaurants = (resp or {}).get("restaurants") or []
    for city_block in restaurants:
        rec = (city_block or {}).get("recommendations") or {}
        for bucket in ("breakfast", "lunch", "dinner"):
            for r in (rec.get(bucket) or []):
                title = r.get("name") or "Restaurant"
                maps_url = r.get("Maps_url")
                place_id = extract_place_id_from_maps_url(maps_url)
                rid = place_id or maps_url or title.strip().lower()

                lat = r.get("location_latitude")
                lng = r.get("location_longitude")
                try:
                    rating = float(r["rating"]) if r.get("rating") is not None else None
                except Exception:
                    rating = None
                price = r.get("price")

                tags = ["dining", bucket]
                if r.get("type"):
                    tags.extend([t.strip().lower() for t in str(r["type"]).split() if t.strip()])

                score = float(rating or 0.0)

                meta = compact_dict({
                    "bucket": bucket,
                    "type": r.get("type"),
                    "price": price,
                    "address": r.get("address"),
                    "phone": r.get("phone_number"),
                    "url": r.get("business_url"),
                    "maps": maps_url,
                    "place_id": place_id,
                    "directions_url": r.get("directions_url"),
                    "open_hours": r.get("open_hours"),
                    "details": r.get("details"),
                    "description": r.get("description"),
                    "raw": r,
                })

                out.append({
                    "id": rid,
                    "title": title,
                    "location": city,
                    "score": score,
                    "rating": rating,
                    "price": price,
                    "tags": tags,
                    "lat": lat,
                    "lng": lng,
                    "meta": meta,
                })

    cleaned = dedupe_and_sort_by_rating(out)[:limit]
    logger.info("normalize_dining_items", extra=_ctx(city=city, count=len(cleaned)))
    return cleaned

# ==============================================================================
# Small helpers
# ==============================================================================
async def _gather(tasks: Dict[str, Awaitable[Any]]) -> Tuple[Dict[str, Any], Dict[str, str]]:
    res: Dict[str, Any] = {}
    errs: Dict[str, str] = {}
    for name, t in tasks.items():
        try:
            res[name] = await t
        except Exception as e:
            errs[name] = f"{e.__class__.__name__}: {e}"
            logger.warning("task failed", extra=_ctx(task=name, error_type=e.__class__.__name__, error=str(e)))
    return res, errs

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

def _build_dining_payload(city: str, req: 'PlannerRequest') -> Dict[str, Any]:
    return {
        "locations": [{
            "city": city,
            "in_date": req.depart_date.isoformat(),
            "out_date": req.return_date.isoformat(),
        }],
        "user_preferences": {
            "diet": req.prefs.get("diet") if isinstance(req.prefs.get("diet"), list) else None,
            "cuisine": req.prefs.get("cuisine") if isinstance(req.prefs.get("cuisine"), list) else None,
            "extra_preferences": req.prefs.get("extra_preferences") if isinstance(req.prefs.get("extra_preferences"), dict) else None
        }
    }

def _build_transport_candidates(
    city: str,
    start_date: date,
    end_date: date,
    sights: List[Dict[str, Any]],
    dining: List[Dict[str, Any]],
) -> Dict[str, Any]:
    def _one(r: Dict[str, Any]) -> Dict[str, Any]:
        meta = r.get("meta") or {}
        ll = coords_of(r)
        lat = ll[0] if ll else None
        lng = ll[1] if ll else None
        tags_lower = [str(t).lower() for t in (r.get("tags") or [])]
        
        # Extract images from various possible locations
        images = []
        raw_r = meta.get("raw") or {}
        if meta.get("images") and isinstance(meta.get("images"), list):
            images = meta["images"][:3]
        elif r.get("images") and isinstance(r.get("images"), list):
            images = r["images"][:3]
        elif raw_r.get("photos") and isinstance(raw_r.get("photos"), list):
            # Google Places API format
            images = [p.get("url") or p.get("photo_reference") for p in raw_r.get("photos", [])[:3]]
            images = [img for img in images if img]  # Remove None values
        elif meta.get("image_url"):
            images = [meta["image_url"]]
        elif raw_r.get("image_url"):
            images = [raw_r["image_url"]]
        
        # Get place_id for Maps URL
        place_id = meta.get("place_id") or r.get("place_id")
        map_url = meta.get("map_url") or meta.get("maps") or r.get("map_url")
        
        # Generate Maps URL if we have place_id but no map_url
        if place_id and not map_url:
            map_url = f"https://www.google.com/maps/place/?q=place_id:{place_id}"
        elif not map_url and lat and lng:
            # Fallback to coordinates
            map_url = f"https://www.google.com/maps/search/?api=1&query={lat},{lng}"
        
        # Extract other enriched data
        description = (
            r.get("description") or
            meta.get("description") or 
            meta.get("details") or
            raw_r.get("description") or
            raw_r.get("editorial_summary", {}).get("overview") or
            ""
        )
        
        operation_hours = (
            r.get("operation_hours") or
            meta.get("operation_hours") or
            meta.get("open_hours") or
            raw_r.get("opening_hours", {}).get("weekday_text") or
            raw_r.get("current_opening_hours", {}).get("weekday_text")
        )
        
        # Get rating
        rating = None
        if r.get("rating") is not None:
            try:
                rating = float(r["rating"])
            except (ValueError, TypeError):
                pass
        elif r.get("score") is not None:
            try:
                rating = float(r["score"])
            except (ValueError, TypeError):
                pass
        
        return {
            "id": r.get("id") or place_id or r.get("title"),
            "title": r.get("title"),
            "rating": rating,
            "lat": lat,
            "lng": lng,
            "tags": tags_lower,
            "images": images,  # ✅ Now includes extracted images
            "place_id": place_id,  # ✅ Explicit place_id
            "description": description[:500] if description else "",  # ✅ Truncate long descriptions
            "operation_hours": operation_hours,  # ✅ Operating hours
            "price": r.get("price") or meta.get("price"),  # ✅ Price (mainly for dining)
            "phone": meta.get("phone") or raw_r.get("formatted_phone_number"),  # ✅ Contact
            "address": meta.get("address") or raw_r.get("formatted_address"),  # ✅ Address
            "map_url": map_url,
            "directions_url": meta.get("directions_url") or r.get("directions_url"),
            "dwell_min": int(r.get("dwell_min") or meta.get("dwell_min") or (60 if "dining" in tags_lower else 90)),
            "meta": meta,
        }

    cand = {
        "city": city,
        "start_date": start_date.isoformat(),
        "end_date": end_date.isoformat(),
        "sightseeing": [_one(x) for x in sights],
        "dining": [_one(x) for x in dining],
    }
    logger.info("transport candidates built", extra=_ctx(city=city, sights=len(cand["sightseeing"]), dining=len(cand["dining"])))
    return cand

def _map_transport_to_itinerary(resp: Dict[str, Any], city: str) -> List[ItineraryItem]:
    out: List[ItineraryItem] = []

    def _mk(item: Dict[str, Any], fallback_day: int) -> Optional[ItineraryItem]:
        if not isinstance(item, dict):
            return None
        day = int(item.get("day") or fallback_day or 1)
        start_time = str(item.get("start_time") or "09:00")
        end_time   = str(item.get("end_time") or "10:00")
        title = str(item.get("title") or item.get("name") or "Activity")
        tags = [str(t).lower() for t in (item.get("tags") or [])]
        meta = item.get("meta") or {}

        if "lat" in item and "lng" in item:
            meta = {**meta, "lat": item.get("lat"), "lng": item.get("lng")}

        location = str(item.get("location") or item.get("city") or city)
        try:
            return ItineraryItem(
                day=day,
                start_time=start_time,
                end_time=end_time,
                title=title,
                location=location,
                tags=tags,
                meta=meta
            )
        except Exception:
            return None

    # 1) direct itinerary
    if isinstance(resp, dict) and isinstance(resp.get("itinerary"), list):
        for it in resp["itinerary"]:
            x = _mk(it, it.get("day") if isinstance(it, dict) else 1)
            if x: out.append(x)
        return out

    # 2) summarized_day_wise / raw_day_wise / day_wise as LIST
    for key in ("summarized_day_wise", "raw_day_wise", "day_wise"):
        blocks = resp.get(key)
        if isinstance(blocks, list):
            for block in blocks:
                day = int(block.get("day") or 1) if isinstance(block, dict) else 1
                items = (block or {}).get("items") if isinstance(block, dict) else None
                if isinstance(items, list):
                    for it in items:
                        x = _mk(it, day)
                        if x: out.append(x)
            if out:
                return out

    # 3) raw_day_wise / day_wise as DICT
    for key in ("raw_day_wise", "day_wise"):
        daymap = resp.get(key)
        if isinstance(daymap, dict):
            block_start = {"morning": "09:00", "afternoon": "13:00", "evening": "18:00", "night": "20:00"}
            block_end   = {"morning": "12:00", "afternoon": "17:00", "evening": "20:00", "night": "22:00"}
            for idx, (day_label, day_data) in enumerate(daymap.items(), start=1):
                blocks = (day_data or {}).get("blocks", [])
                for b in blocks or []:
                    bn = (b.get("block_name") or "").lower()
                    start_time = block_start.get(bn, "09:00")
                    end_time   = block_end.get(bn, "10:00")
                    title = b.get("title") or b.get("block_name") or "Block"
                    exps = b.get("experiences") or []
                    if isinstance(exps, list) and exps:
                        first = exps[0]
                        if isinstance(first, dict) and first.get("name"):
                            title = first["name"]
                    meta = {k: v for k, v in b.items() if k not in {"title", "block_name"}}
                    item = ItineraryItem(
                        day=idx,
                        start_time=start_time,
                        end_time=end_time,
                        title=str(title),
                        location=city,
                        tags=[bn] if bn else [],
                        meta=meta
                    )
                    out.append(item)
            if out:
                return out

    return out

# ==============================================================================
# Multi-city helpers
# ==============================================================================
def _split_destinations(dest: Union[str, List[str]]) -> List[str]:
    """Allow 'A and B' / 'A, B' / ['A','B'] -> ['A','B']"""
    if isinstance(dest, list):
        return [d.strip() for d in dest if d and str(d).strip()]
    parts = re.split(r"\s*(?:,|/|\|)\s*|(?:\s+and\s+)", str(dest).strip(), flags=re.IGNORECASE)
    return [p for p in (x.strip() for x in parts) if p]

def _split_date_range(start: date, end: date, n: int) -> List[tuple[date, date]]:
    days = (end - start).days + 1
    if n <= 1 or days <= 1:
        return [(start, end)]
    base, extra = divmod(days, n)
    out = []
    cur = start
    for i in range(n):
        span = base + (1 if i < extra else 0)
        seg_end = cur + timedelta(days=span - 1)
        out.append((cur, seg_end))
        cur = seg_end + timedelta(days=1)
    return out

def clone_with(req: PlannerRequest, **updates) -> PlannerRequest:
    """Pydantic v2/v1 friendly clone with updates."""
    if hasattr(req, "model_copy"):
        return req.model_copy(update=updates)  # type: ignore[attr-defined]
    return req.copy(update=updates)  # type: ignore[call-arg]

# ==============================================================================
# NEW endpoint: /plan_experience (now multi-city aware)
# ==============================================================================
@app.post("/plan_experience", response_model=PlannerResponse)
async def plan_experience(
    req: PlannerRequest,
    idempotency_key: Optional[str] = Header(default=None, alias="Idempotency-Key")
):
    t0 = time.time()
    logger.info(
        "plan_experience received",
        extra=_ctx(
            user_id=req.user_id,
            destination=str(req.destination),
            depart=str(req.depart_date),
            return_date=str(req.return_date),
            pax=req.pax
        )
    )

    # Validate
    if not req.destination:
        raise HTTPException(400, "destination_required")
    if req.return_date < req.depart_date:
        raise HTTPException(400, "invalid_date_range")

    # Normalize destinations into a list
    cities = _split_destinations(req.destination)
    if not cities:
        raise HTTPException(400, "destination_required")

    timeout = httpx.Timeout(PER_CALL_TIMEOUT_SECS, connect=2.0)
    headers = {"Idempotency-Key": idempotency_key} if idempotency_key else None
    sem = asyncio.Semaphore(MAX_PARALLEL_CALLS)

    async def _post(cli: ServiceClient, path: str, payload: Dict[str, Any], tmo: Union[float, httpx.Timeout, None] = None):
        async with sem:
            return await cli.post_json(path, json=payload, extra_headers=headers, timeout=tmo or timeout)

    # --------------- Single-city path (unchanged behavior) -------------------
    if len(cities) == 1:
        city = cities[0]

        # cache key
        fan_key = (
            f"planner:fan:v3:{city}:{req.depart_date.isoformat()}:{req.return_date.isoformat()}:"
            f"{hash(json.dumps(req.prefs, sort_keys=True))}:{RESULT_LIMIT}"
        )

        sights_items: List[Dict[str, Any]] = []
        dining_items: List[Dict[str, Any]] = []

        cached = await cache_get(fan_key)
        if cached:
            try:
                fanout = json.loads(cached)
                sights_items, dining_items = fanout.get("sights", []), fanout.get("dining", [])
                logger.info("fanout cache hit", extra=_ctx(key=fan_key, sights=len(sights_items), dining=len(dining_items)))
            except Exception as e:
                logger.warning("fanout cache parse error", extra=_ctx(key=fan_key, error=str(e)))

        if not sights_items or not dining_items:
            sight_payload  = {"city": city, "prefs": req.prefs, "limit": min(RESULT_LIMIT, 12)}
            dining_payload = _build_dining_payload(city, req)
            tasks = {
                "sights_raw": asyncio.create_task(_post(sight_cli, "/search", sight_payload)),
                "dining_raw": asyncio.create_task(_post(dining_cli, "/suggest", dining_payload)),
            }
            try:
                results, errs = await _gather(tasks)
                if errs:
                    logger.warning("fanout sub-errors", extra=_ctx(errors=errs))
                sights_items = _normalize_sight_items(results.get("sights_raw"), city)
                dining_items = _normalize_dining_items_from_suggest(results.get("dining_raw") or {}, city, min(RESULT_LIMIT, 12))
                await cache_set(fan_key, json.dumps({"sights": sights_items, "dining": dining_items}), ttl=300)
                logger.info("fanout fresh", extra=_ctx(sights=len(sights_items), dining=len(dining_items)))
            except HTTPException:
                raise
            except Exception as e:
                logger.error("planner fanout error", extra=_ctx(error=str(e)), exc_info=True)

        if not sights_items and not dining_items:
            logger.warning("no candidates available", extra=_ctx(city=city))
            elapsed_ms = int((time.time() - t0) * 1000)
            logger.info("plan_experience complete", extra=_ctx(user_id=req.user_id, elapsed_ms=elapsed_ms))
            return PlannerResponse(itinerary=[], errors={"transport": "no_candidates: sightseeing and dining lists are empty"})

        # Merge, deduplicate, and rank candidates
        # ✅ FIX: Pass lists as separate arguments, not as a list of lists
        merged = _merge_dedupe_fallback(sights_items, dining_items)
        ranked = _rank_fallback(merged, req.prefs)
        selected = ranked[:min(RESULT_LIMIT, 12)]

        candidates = _build_transport_candidates(
            city=city,
            start_date=req.depart_date,
            end_date=req.return_date,
            sights=sights_items,
            dining=dining_items,
        )
        if not (candidates.get("sightseeing") or candidates.get("dining")):
            logger.warning("transport short-circuit: empty candidates", extra=_ctx(city=city))
            elapsed_ms = int((time.time() - t0) * 1000)
            logger.info("plan_experience complete", extra=_ctx(user_id=req.user_id, elapsed_ms=elapsed_ms))
            return PlannerResponse(itinerary=[], errors={"transport": "no_candidates: nothing to plan"})

        transport_payload = {
            "user_id": req.user_id,
            "city": city,
            "date_range": {"start_date": req.depart_date.isoformat(), "end_date": req.return_date.isoformat()},
            "candidates": candidates,
            "prefs": req.prefs or {},
            "budget": req.budget,
            "pax": req.pax,
            "origin": req.origin,
        }

        try:
            logger.debug("calling transport service", extra=_ctx(city=city, payload=transport_payload))
            transport_resp = await transport_cli.post_json("/plan_from_candidates", transport_payload, timeout=120.0)
            logger.info("transport response ok", extra=_ctx(city=city))
        except HTTPException as e:
            logger.warning("transport http error", extra=_ctx(error=str(e.detail)))
            return PlannerResponse(itinerary=[], errors={"transport": str(e.detail)})
        except Exception as e:
            logger.error("transport error", extra=_ctx(error=str(e)), exc_info=True)
            return PlannerResponse(itinerary=[], errors={"transport": f"{e.__class__.__name__}: {e}"})

        try:
            itinerary_items = _map_transport_to_itinerary(transport_resp or {}, city)
            logger.info("mapped transport response", extra=_ctx(items=len(itinerary_items)))
        except Exception as e:
            logger.error("map transport response error", extra=_ctx(error=str(e)), exc_info=True)
            itinerary_items = []

        # Persist (optional - only if DB is enabled)
        from db.session import DB_ENABLED
        if DB_ENABLED:
            try:
                async with get_session() as s:
                    it_id = await insert_itinerary(s, req.user_id, city, {
                        **req.model_dump(),
                        "transport_payload": transport_payload,
                        "transport_response": transport_resp,
                    })
                    await bulk_insert_items(s, it_id, [i.model_dump() for i in itinerary_items])
                    await s.commit()
                    logger.info("persisted itinerary", extra=_ctx(user_id=req.user_id, city=city, items=len(itinerary_items)))
            except Exception as e:
                logger.warning("planner db persist error", extra=_ctx(error=str(e)))
        else:
            logger.debug("DB disabled, skipping persistence")

        # ============= NEW: Accommodation Suggestions =============
        accommodations_data = None
        accommodation_summary_data = None
        
        if req.include_accommodations:
            logger.info("🏨 Fetching accommodation suggestions for single-city itinerary...")
            try:
                # Convert itinerary items to dict format for suggester
                # ✅ FIX: Deduplicate by day number - send one entry per day, not per activity
                seen_days = set()
                itinerary_dicts = []
                for item in itinerary_items:
                    if item.day not in seen_days:
                        seen_days.add(item.day)
                        itinerary_dicts.append({
                            'day': item.day,
                            'date': req.depart_date.isoformat() if item.day == 1 else 
                                    (req.depart_date + timedelta(days=item.day-1)).isoformat(),
                            'city': city,
                            'location': item.location,
                            'title': item.title
                        })
                
                # Get trip context or build minimal one
                trip_ctx = req.trip_context or {
                    'budget': {'total': req.budget or 0},
                    'duration_days': (req.return_date - req.depart_date).days + 1,
                    'travelers': {'adults': req.pax, 'children': 0},
                    'accommodation_preference': req.prefs.get('accommodation', {})
                }
                # ✅ FIX: Always ensure duration_days is present and correct
                if not trip_ctx.get('duration_days'):
                    trip_ctx['duration_days'] = (req.return_date - req.depart_date).days + 1
                
                # Call accommodation suggester
                accommodation_result = await accommodation_suggester.suggest_accommodations_for_itinerary(
                    itinerary=itinerary_dicts,
                    trip_context=trip_ctx
                )
                
                accommodations_data = accommodation_result.get('suggestions', {})
                summary = accommodation_result.get('summary', {})
                accommodation_summary_data = AccommodationSummary(**summary)
                
                logger.info(
                    f"✓ Accommodation suggestions added: {len(accommodations_data)} locations, "
                    f"${summary.get('estimated_accommodation_cost', 0):.2f} estimated cost"
                )
                
            except Exception as e:
                logger.error(f"Failed to fetch accommodation suggestions: {e}", exc_info=True)
                # Don't fail the whole request, just skip accommodations
        
        elapsed_ms = int((time.time() - t0) * 1000)
        logger.info("plan_experience complete", extra=_ctx(user_id=req.user_id, elapsed_ms=elapsed_ms))
        return PlannerResponse(
            itinerary=itinerary_items, 
            errors={},
            accommodations=accommodations_data,
            accommodation_summary=accommodation_summary_data
        )

    # --------------- Multi-city path (PARALLEL processing) -------------------
    segments = _split_date_range(req.depart_date, req.return_date, len(cities))
    
    async def process_city_segment(city: str, seg_start: date, seg_end: date, segment_idx: int):
        """Process a single city segment and return its itinerary items."""
        # Build a per-segment cloned request
        req_seg = clone_with(req, depart_date=seg_start, return_date=seg_end)

        # Cache key per city segment
        fan_key = (
            f"planner:fan:v3:{city}:{seg_start.isoformat()}:{seg_end.isoformat()}:"
            f"{hash(json.dumps(req.prefs, sort_keys=True))}:{RESULT_LIMIT}"
        )

        sights_items: List[Dict[str, Any]] = []
        dining_items: List[Dict[str, Any]] = []

        cached = await cache_get(fan_key)
        if cached:
            try:
                fanout = json.loads(cached)
                sights_items, dining_items = fanout.get("sights", []), fanout.get("dining", [])
                logger.info("fanout cache hit", extra=_ctx(key=fan_key, sights=len(sights_items), dining=len(dining_items), city=city))
            except Exception as e:
                logger.warning("fanout cache parse error", extra=_ctx(key=fan_key, city=city, error=str(e)))

        if not sights_items or not dining_items:
            sight_payload  = {"city": city, "prefs": req.prefs, "limit": min(RESULT_LIMIT, 12)}
            dining_payload = _build_dining_payload(city, req_seg)
            tasks = {
                "sights_raw": asyncio.create_task(_post(sight_cli, "/search", sight_payload)),
                "dining_raw": asyncio.create_task(_post(dining_cli, "/suggest", dining_payload)),
            }
            results, errs = await _gather(tasks)
            if errs:
                logger.warning("fanout sub-errors", extra=_ctx(city=city, errors=errs))
            sights_items = _normalize_sight_items(results.get("sights_raw"), city)
            dining_items = _normalize_dining_items_from_suggest(results.get("dining_raw") or {}, city, min(RESULT_LIMIT, 12))
            await cache_set(fan_key, json.dumps({"sights": sights_items, "dining": dining_items}), ttl=300)
            logger.info("fanout fresh", extra=_ctx(city=city, sights=len(sights_items), dining=len(dining_items)))

        if not sights_items and not dining_items:
            logger.warning("no candidates for city segment", extra=_ctx(city=city))
            return {"city": city, "segment_idx": segment_idx, "items": [], "error": "no_candidates"}

        # Compose candidates & call transport per segment
        candidates = _build_transport_candidates(city, seg_start, seg_end, sights_items, dining_items)
        transport_payload = {
            "user_id": req.user_id,
            "city": city,
            "date_range": {"start_date": seg_start.isoformat(), "end_date": seg_end.isoformat()},
            "candidates": candidates,
            "prefs": req.prefs or {},
            "budget": req.budget,
            "pax": req.pax,
            "origin": req.origin,
        }

        try:
            logger.debug("calling transport service for segment", extra=_ctx(city=city, payload=transport_payload))
            transport_resp = await transport_cli.post_json("/plan_from_candidates", transport_payload, timeout=120.0)
            logger.debug("transport segment response received", extra=_ctx(city=city, response=transport_resp))
            logger.info("transport segment ok", extra=_ctx(city=city))
        except Exception as e:
            logger.warning("transport segment error", extra=_ctx(city=city, error=str(e)))
            return {"city": city, "segment_idx": segment_idx, "items": [], "error": str(e)}

        items = _map_transport_to_itinerary(transport_resp or {}, city)
        logger.debug("mapped itinerary items for segment", extra=_ctx(city=city, items=len(items)))
        
        return {"city": city, "segment_idx": segment_idx, "items": items, "error": None}
    
    # Process all cities in parallel
    logger.info("starting parallel multi-city processing", extra=_ctx(cities=cities, segments=len(segments)))
    segment_tasks = [
        process_city_segment(city, seg_start, seg_end, idx)
        for idx, (city, (seg_start, seg_end)) in enumerate(zip(cities, segments))
    ]
    segment_results = await asyncio.gather(*segment_tasks, return_exceptions=True)
    
    # Consolidate results and rebase day numbers
    all_items: List[ItineraryItem] = []
    day_offset = 0
    
    for result in segment_results:
        if isinstance(result, Exception):
            logger.error("segment processing exception", extra=_ctx(error=str(result)), exc_info=result)
            continue
        
        if result.get("error"):
            logger.warning("segment had error", extra=_ctx(city=result["city"], error=result["error"]))
            continue
        
        items = result["items"]
        
        # Rebase day numbers so next city starts after the previous
        if day_offset:
            rebased = []
            for it in items:
                rebased.append(it.model_copy(update={"day": it.day + day_offset}) if hasattr(it, "model_copy")
                               else ItineraryItem(**{**it.dict(), "day": it.day + day_offset}))
            items = rebased

        all_items.extend(items)
        if items:
            day_offset = max(day_offset, max(i.day for i in items))
    
    logger.info("parallel processing complete", extra=_ctx(total_items=len(all_items), cities=cities))

    # Persist the whole trip (cities joined with "|") - optional, only if DB enabled
    from db.session import DB_ENABLED
    if DB_ENABLED:
        try:
            async with get_session() as s:
                it_id = await insert_itinerary(s, req.user_id, "|".join(cities), {
                    **req.model_dump(),
                    "cities": cities,
                    "segments": [{"city": c, "start": a.isoformat(), "end": b.isoformat()} for c, (a, b) in zip(cities, segments)],
                })
                await bulk_insert_items(s, it_id, [i.model_dump() for i in all_items])
                await s.commit()
                logger.info("persisted itinerary (multi-city)", extra=_ctx(user_id=req.user_id, cities=cities, items=len(all_items)))
        except Exception as e:
            logger.warning("planner db persist error (multi-city)", extra=_ctx(error=str(e)))
    else:
        logger.debug("DB disabled, skipping persistence (multi-city)")

    # ============= NEW: Accommodation Suggestions (Multi-City) =============
    accommodations_data = None
    accommodation_summary_data = None
    
    if req.include_accommodations and all_items:
        logger.info("🏨 Fetching accommodation suggestions for multi-city itinerary...")
        try:
            # Convert itinerary items to dict format for suggester
            # ✅ FIX: Deduplicate by day number - send one entry per day, not per activity
            seen_days = set()
            itinerary_dicts = []
            for item in all_items:
                if item.day not in seen_days:
                    seen_days.add(item.day)
                    itinerary_dicts.append({
                        'day': item.day,
                        'date': (req.depart_date + timedelta(days=item.day-1)).isoformat(),
                        'city': item.location.split(',')[0].strip() if ',' in item.location else item.location,
                        'location': item.location,
                        'title': item.title
                    })
            
            # Get trip context or build minimal one
            trip_ctx = req.trip_context or {
                'budget': {'total': req.budget or 0},
                'duration_days': (req.return_date - req.depart_date).days + 1,
                'travelers': {'adults': req.pax, 'children': 0},
                'accommodation_preference': req.prefs.get('accommodation', {})
            }
            # ✅ FIX: Always ensure duration_days is present and correct
            if not trip_ctx.get('duration_days'):
                trip_ctx['duration_days'] = (req.return_date - req.depart_date).days + 1
            
            # Call accommodation suggester
            accommodation_result = await accommodation_suggester.suggest_accommodations_for_itinerary(
                itinerary=itinerary_dicts,
                trip_context=trip_ctx
            )
            
            accommodations_data = accommodation_result.get('suggestions', {})
            summary = accommodation_result.get('summary', {})
            accommodation_summary_data = AccommodationSummary(**summary)
            
            logger.info(
                f"✓ Accommodation suggestions added: {len(accommodations_data)} locations, "
                f"${summary.get('estimated_accommodation_cost', 0):.2f} estimated cost"
            )
            
        except Exception as e:
            logger.error(f"Failed to fetch accommodation suggestions: {e}", exc_info=True)
            # Don't fail the whole request, just skip accommodations

    elapsed_ms = int((time.time() - t0) * 1000)
    logger.info("plan_experience complete (multi-city)", extra=_ctx(user_id=req.user_id, elapsed_ms=elapsed_ms))
    return PlannerResponse(
        itinerary=all_items, 
        errors={},
        accommodations=accommodations_data,
        accommodation_summary=accommodation_summary_data
    )

# ==============================================================================
if __name__ == "__main__":
    import uvicorn
    port = int(os.getenv("PORT", "8005"))
    logger.info("Starting travel-planner-service", extra=_ctx(port=port))
    uvicorn.run(app, host="0.0.0.0", port=port)
