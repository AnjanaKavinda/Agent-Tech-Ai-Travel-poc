# travel-planner-service/main.py
from __future__ import annotations
import os, asyncio, json, time, logging
from contextlib import asynccontextmanager
from datetime import date
from typing import Dict, Any, Optional, List, Callable, Tuple, Awaitable, Union

import httpx
from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field, model_validator
from redis import asyncio as redis_async

# ---- DB layer ---------------------------------------------------------------
from db.session import get_session, ping_db, ensure_schema
from repo import insert_itinerary, bulk_insert_items

# ---- LLM client (kept to avoid breaking imports) ----------------------------
from llm.gemini_client import GeminiClient  # noqa: F401

# ---- Old state utils (DO NOT REMOVE) ----------------------------------------
from utils import (
    call_microservice,
    save_user_state,
    save_user_state_changes,
    get_user_state,
    create_fresh_state,
    merge_diff_results,
    clean_conflicts_with_truth,

    # helpers you noted
    extract_place_id_from_maps_url,
    dedupe_and_sort_by_rating,
    compact_dict,

    # geo/time helpers
    coords_of,
)

# =============================================================================
# Logging
# =============================================================================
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

# =============================================================================
# Feature flags / env
# =============================================================================
USE_LLM = os.getenv("PLANNER_USE_LLM", "0").lower() in {"1", "true", "yes", "on"}
RESULT_LIMIT          = int(os.getenv("RESULT_LIMIT", "12"))
MAX_PARALLEL_CALLS    = int(os.getenv("MAX_PARALLEL_CALLS", "4"))
PER_CALL_TIMEOUT_SECS = float(os.getenv("PER_CALL_TIMEOUT_SECS", "10.0"))
SERVICE_TOKEN         = os.getenv("SERVICE_TOKEN", "internal")

# Dedicated knobs for Dining (the long pole)
DINING_TIMEOUT_SECS = float(os.getenv("DINING_TIMEOUT_SECS", "45.0"))
DINING_CONNECT_SECS = float(os.getenv("DINING_CONNECT_SECS", "5.0"))
DINING_RETRIES      = int(os.getenv("DINING_RETRIES", "1"))

# ---- Service URLs -----------------------------------------------------------
SIGHTSEEING_URL = os.getenv("SIGHTSEEING_URL", "http://localhost:8004/sightseeing")
DINING_URL      = os.getenv("DINING_URL", "http://localhost:8003/dining")
TRANSPORT_URL   = os.getenv("TRANSPORT_URL", "http://localhost:8007")  # transport-services

# =============================================================================
# HTTP client with retries
# =============================================================================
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
                            extra=_ctx(url=url, status=e.response.status_code, elapsed_ms=elapsed_ms, detail=str(detail)),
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
                                   attempt=attempt, retries=retries, elapsed_ms=elapsed_ms),
                    )
                    if attempt < retries:
                        await asyncio.sleep(backoff * (2 ** attempt))

        self._log.error(
            "POST failed (exhausted retries)",
            extra=_ctx(url=url, error_type=type(last_err).__name__, error=str(last_err)),
        )
        raise HTTPException(502, f"downstream_error:{type(last_err).__name__}:{last_err}")

HEADERS = {"X-Service-Auth": SERVICE_TOKEN}
sight_cli     = ServiceClient(SIGHTSEEING_URL, HEADERS)
dining_cli    = ServiceClient(DINING_URL, HEADERS)
transport_cli = ServiceClient(TRANSPORT_URL, HEADERS)

# =============================================================================
# Redis cache
# =============================================================================
REDIS_URL = os.getenv("REDIS_URL", "")
_redis: Optional[redis_async.Redis] = None

async def _get_redis() -> Optional[redis_async.Redis]:
    global _redis
    if not REDIS_URL:
        return None
    if _redis is None:
        _redis = redis_async.from_url(REDIS_URL, decode_responses=True)
        logger.info("Redis initialized", extra=_ctx(url=REDIS_URL))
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

async def cache_set(k: str, v: str, ttl: int = 600):
    r = await _get_redis()
    if not r:
        return
    try:
        await r.set(k, v, ex=ttl)
        logger.debug("cache_set", extra=_ctx(key=k, ttl=ttl))
    except Exception as e:
        logger.warning("cache_set error", extra=_ctx(key=k, error=str(e)))

# =============================================================================
# Schemas
# =============================================================================
class Segment(BaseModel):
    city: str
    in_date: date
    out_date: date

    @model_validator(mode="after")
    def _validate_dates(self) -> "Segment":
        if self.out_date < self.in_date:
            raise ValueError("segment.out_date must be on or after in_date")
        return self

class PlannerRequest(BaseModel):
    """
    You asked for:
      - destinations (multi-city) => `segments[]`
      - start dates -> per segment in_date
      - depart_date (legacy single-city)
      - pax
      - budget (optional)
      - prefs (optional)
      - experience_queries (optional)
    """
    user_id: str
    origin: Optional[str] = None

    # Legacy single-city (kept for back-compat)
    destination: Optional[str] = None
    depart_date: Optional[date] = None
    return_date: Optional[date] = None

    # New multi-city
    segments: List[Segment] = Field(default_factory=list)

    pax: int = 1
    budget: Optional[float] = None
    prefs: Dict[str, Any] = Field(default_factory=dict)
    experience_queries: List[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def validate_any(self) -> "PlannerRequest":
        # either segments[] OR legacy destination+dates
        if not self.segments:
            if not (self.destination and self.depart_date and self.return_date):
                raise ValueError("Provide either segments[] or destination+depart_date+return_date")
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

class PlannerResponse(BaseModel):
    itinerary: List[ItineraryItem] = Field(default_factory=list)
    errors: Dict[str, str] = Field(default_factory=dict)

# =============================================================================
# App + lifecycle
# =============================================================================
@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("planner startup")
    try:
        await ensure_schema()
        logger.info("db schema ensured")
    except Exception:
        logger.error("planner ensure_schema error", exc_info=True)

    yield

    logger.info("planner shutdown")
    global _redis
    if _redis:
        try:
            _redis.close()
            logger.info("redis closed")
        finally:
            _redis = None

app = FastAPI(title="travel-planner-service", version="1.3.1", lifespan=lifespan)

# Global exception handlers
@app.exception_handler(HTTPException)
async def http_exception_handler(req: Request, exc: HTTPException):
    logger.warning("HTTPException", extra=_ctx(endpoint=req.url.path, status=exc.status_code, detail=str(exc.detail)))
    return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail})

@app.exception_handler(Exception)
async def unhandled_exception_handler(req: Request, exc: Exception):
    logger.error("Unhandled exception", extra=_ctx(endpoint=req.url.path, error_type=exc.__class__.__name__, error=str(exc)), exc_info=True)
    return JSONResponse(status_code=500, content={"detail": f"internal_error:{exc.__class__.__name__}:{str(exc)}"})

@app.get("/health")
async def health():
    return {"status": "ok"}

@app.get("/ready")
async def ready():
    try:
        ok = await ping_db()
    except Exception as e:
        logger.warning("db ping failed", extra=_ctx(error=str(e)))
        ok = False
    if not ok:
        raise HTTPException(503, "db_unavailable")
    return {"status": "ready"}

# =============================================================================
# Normalizers (helpers)
# =============================================================================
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
        meta = compact_dict({
            "place_id": place_id,
            "map_url": r.get("map_url"),
            "directions_url": r.get("directions_url"),
            "types_raw": r.get("types"),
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

# =============================================================================
# Helpers
# =============================================================================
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

def _call_or_fallback(name: str, mod, args: List[Any], fb: Callable):
    if mod and hasattr(mod, name):
        return getattr(mod, name)(*args)
    return fb(*args)

def _merge_dedupe_fallback(*groups: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    out, seen = [], set()
    for g in groups:
        for it in g or []:
            key = str(it.get("id") or "").strip() or (it.get("title", "").strip().lower())
            if key in seen: continue
            seen.add(key); out.append(it)
    return out

def _rank_fallback(items: List[Dict[str, Any]], prefs: Dict[str, Any] | None = None) -> List[Dict[str, Any]]:
    iz = []
    for it in items:
        it2 = dict(it); it2["rank_score"] = float(it.get("score") or 0.0)
        iz.append(it2)
    iz.sort(key=lambda x: (x.get("rank_score", 0.0), x.get("score", 0.0), x.get("title", "")), reverse=True)
    return iz

def _build_dining_payload_for_segments(segments: List[Segment], prefs: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "locations": [{
            "city": s.city,
            "in_date": s.in_date.isoformat(),
            "out_date": s.out_date.isoformat(),
        } for s in segments],
        "user_preferences": {
            "diet": prefs.get("diet") if isinstance(prefs.get("diet"), list) else None,
            "cuisine": prefs.get("cuisine") if isinstance(prefs.get("cuisine"), list) else None,
            "extra_preferences": prefs.get("extra_preferences") if isinstance(prefs.get("extra_preferences"), dict) else None,
        }
    }

# =============================================================================
# NEW endpoint: /plan_experience (multi-city aggregator)
# =============================================================================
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
            destination=req.destination,
            depart=str(req.depart_date) if req.depart_date else None,
            return_date=str(req.return_date) if req.return_date else None,
            pax=req.pax,
            segments=len(req.segments) if req.segments else 0,
        ),
    )

    # Build segments from legacy params if needed
    segments: List[Segment] = list(req.segments or [])
    if not segments:
        segments = [Segment(city=req.destination or "", in_date=req.depart_date, out_date=req.return_date)]

    timeout_default = httpx.Timeout(PER_CALL_TIMEOUT_SECS, connect=2.0)
    headers = {"Idempotency-Key": idempotency_key} if idempotency_key else None
    sem = asyncio.Semaphore(MAX_PARALLEL_CALLS)

    async def _post(cli: ServiceClient, path: str, payload: Dict[str, Any],
                    tmo: Union[float, httpx.Timeout, None] = None, retries: int = 2, backoff: float = 0.4):
        async with sem:
            return await cli.post_json(path, json=payload, extra_headers=headers, timeout=tmo or timeout_default, retries=retries, backoff=backoff)

    # -------- 1) Dining: single batch call for all segments
    dining_payload = _build_dining_payload_for_segments(segments, req.prefs)
    dining_resp: Dict[str, Any] = {}
    try:
        dining_timeout = httpx.Timeout(DINING_TIMEOUT_SECS, connect=DINING_CONNECT_SECS)
        dining_resp = await dining_cli.post_json(
            "/suggest",
            json=dining_payload,
            extra_headers=headers,
            timeout=dining_timeout,
            retries=DINING_RETRIES,
            backoff=0.6,
        )
        logger.info(
            "dining batch ok",
            extra=_ctx(
                cities=[s.city for s in segments],
                locations=len(dining_payload["locations"]),
                timeout_total=DINING_TIMEOUT_SECS,
                timeout_connect=DINING_CONNECT_SECS,
                retries=DINING_RETRIES,
            ),
        )
    except HTTPException as e:
        logger.warning("dining http error", extra=_ctx(detail=str(e.detail)))
        dining_resp = {}
    except Exception as e:
        logger.error("dining error", extra=_ctx(error=str(e)), exc_info=True)
        dining_resp = {}

    # Per-city dining lists
    per_city_dining: Dict[str, List[Dict[str, Any]]] = {}
    if dining_resp:
        for s in segments:
            per_city_dining[s.city] = _normalize_dining_items_from_suggest(dining_resp, s.city, min(RESULT_LIMIT, 12))

    # -------- 2) Sightseeing: fanout per city
    per_city_sights: Dict[str, List[Dict[str, Any]]] = {}
    try:
        tasks: Dict[str, Awaitable[Any]] = {}
        for s in segments:
            hint_limit = min(RESULT_LIMIT, 12)
            tasks[s.city] = _post(sight_cli, "/search", {"city": s.city, "prefs": req.prefs, "limit": hint_limit})
        results, errs = await _gather(tasks)
        if errs:
            logger.warning("sightseeing sub-errors", extra=_ctx(errors=errs))
        for s in segments:
            raw = results.get(s.city) or {}
            per_city_sights[s.city] = _normalize_sight_items(raw, s.city)
    except HTTPException:
        raise
    except Exception as e:
        logger.error("sightseeing fanout error", extra=_ctx(error=str(e)), exc_info=True)

    # -------- 3) If everything’s empty, return graceful
    if not any(per_city_sights.values()) and not any(per_city_dining.values()):
        logger.warning("no candidates available", extra=_ctx(cities=[s.city for s in segments]))
        elapsed_ms = int((time.time() - t0) * 1000)
        logger.info("plan_experience complete", extra=_ctx(user_id=req.user_id, elapsed_ms=elapsed_ms))
        return PlannerResponse(itinerary=[], errors={"transport": "no_candidates"})

    # -------- 4) Prepare transport payload (multi-city)
    def _one(r: Dict[str, Any]) -> Dict[str, Any]:
        meta = r.get("meta") or {}
        ll = coords_of(r)
        lat = ll[0] if ll else None
        lng = ll[1] if ll else None
        tags_lower = [str(t).lower() for t in (r.get("tags") or [])]
        return {
            "id": r.get("id") or meta.get("place_id") or r.get("title"),
            "title": r.get("title"),
            "rating": float(r.get("rating") or r.get("score") or 0.0) if (r.get("rating") or r.get("score")) is not None else None,
            "lat": lat,
            "lng": lng,
            "tags": tags_lower,
            "map_url": meta.get("map_url") or meta.get("maps") or r.get("map_url"),
            "directions_url": meta.get("directions_url") or r.get("directions_url"),
            "dwell_min": int(r.get("dwell_min") or meta.get("dwell_min") or (60 if "dining" in tags_lower else 90)),
            "meta": meta,
        }

    candidate_segments = []
    for s in segments:
        candidate_segments.append({
            "city": s.city,
            "start_date": s.in_date.isoformat(),
            "end_date": s.out_date.isoformat(),
            "sightseeing": [_one(x) for x in per_city_sights.get(s.city, [])],
            "dining": [_one(x) for x in per_city_dining.get(s.city, [])],
        })

    # Back-compat with transport-service (expects `candidates`)
    transport_payload = {
        "user_id": req.user_id,
        "origin": req.origin,
        "pax": req.pax,
        "budget": req.budget,
        "prefs": req.prefs or {},
        # Keep both keys to satisfy old/new contracts:
        "segments": candidate_segments,       # internal
        "candidates": candidate_segments      # transport-service contract
    }

    # -------- 5) Call transport with graceful fallback on schema mismatch
    try:
        transport_resp = await transport_cli.post_json("/plan_from_candidates", transport_payload, timeout=120.0)
        logger.info("transport response ok", extra=_ctx(cities=[s.city for s in segments]))
    except HTTPException as e:
        # If 502 wrapping a 422 from transport complaining about `candidates`, retry with minimal
        detail_str = str(e.detail)
        if "422" in detail_str and "candidates" in detail_str.lower():
            minimal_payload = {
                "user_id": req.user_id,
                "pax": req.pax,
                "budget": req.budget,
                "prefs": req.prefs or {},
                "candidates": candidate_segments,
            }
            transport_resp = await transport_cli.post_json("/plan_from_candidates", minimal_payload, timeout=120.0)
        else:
            logger.warning("transport http error (no retry)", extra=_ctx(detail=detail_str))
            return PlannerResponse(itinerary=[], errors={"transport": detail_str})
    except Exception as e:
        logger.error("transport error", extra=_ctx(error=str(e)), exc_info=True)
        return PlannerResponse(itinerary=[], errors={"transport": f"{e.__class__.__name__}: {e}"})

    # -------- 6) Map transport (support multi-city and legacy shapes)
    def _map(resp: Dict[str, Any]) -> List[ItineraryItem]:
        out: List[ItineraryItem] = []

        def _mk(item: Dict[str, Any], fallback_day: int, city_fallback: str) -> Optional[ItineraryItem]:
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
            location = str(item.get("location") or item.get("city") or city_fallback)
            try:
                return ItineraryItem(day=day, start_time=start_time, end_time=end_time, title=title, location=location, tags=tags, meta=meta)
            except Exception:
                return None

        # Multi-city: {"segments":[{"city":"X","itinerary":[...]}, ...]}
        segs = resp.get("segments")
        if isinstance(segs, list) and segs:
            for seg in segs:
                city_name = seg.get("city") or "Unknown"
                it = seg.get("itinerary") or []
                for idx, item in enumerate(it, start=1):
                    x = _mk(item, item.get("day") or idx, city_name)
                    if x: out.append(x)
            if out:
                return out

        # Legacy single-city mappings (fallbacks)
        for key in ("itinerary",):
            it = resp.get(key)
            if isinstance(it, list):
                for idx, item in enumerate(it, start=1):
                    x = _mk(item, item.get("day") or idx, segments[0].city)
                    if x: out.append(x)
                if out:
                    return out

        for key in ("summarized_day_wise", "raw_day_wise", "day_wise"):
            blocks = resp.get(key)
            if isinstance(blocks, list):
                for block in blocks:
                    day = int(block.get("day") or 1) if isinstance(block, dict) else 1
                    items = (block or {}).get("items") if isinstance(block, dict) else None
                    if isinstance(items, list):
                        for it in items:
                            x = _mk(it, day, segments[0].city)
                            if x: out.append(x)
                if out:
                    return out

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
                        item = ItineraryItem(day=idx, start_time=start_time, end_time=end_time, title=str(title), location=segments[0].city, tags=[bn] if bn else [], meta=meta)
                        out.append(item)
                if out:
                    return out
        return out

    try:
        itinerary_items = _map(transport_resp or {})
        logger.info("mapped transport response", extra=_ctx(items=len(itinerary_items)))
    except Exception as e:
        logger.error("map transport response error", extra=_ctx(error=str(e)), exc_info=True)
        itinerary_items = []

    # -------- 7) Persist (non-fatal)
    try:
        async with get_session() as s:
            it_id = await insert_itinerary(s, req.user_id, ",".join([seg.city for seg in segments]), {
                **req.model_dump(),
                "transport_payload": transport_payload,
                "transport_response": transport_resp,
            })
            await bulk_insert_items(s, it_id, [i.model_dump() for i in itinerary_items])
            await s.commit()
            logger.info("persisted itinerary", extra=_ctx(user_id=req.user_id, cities=[seg.city for seg in segments], items=len(itinerary_items)))
    except Exception as e:
        logger.warning("planner db persist error", extra=_ctx(error=str(e)))

    elapsed_ms = int((time.time() - t0) * 1000)
    logger.info("plan_experience complete", extra=_ctx(user_id=req.user_id, elapsed_ms=elapsed_ms))
    return PlannerResponse(itinerary=itinerary_items, errors={})

# =============================================================================
# OLD endpoints (kept for full backward-compatibility with your FE)
# =============================================================================
from models import (
    SuggestExperienceRequest, SuggestExperienceResponse,
    PlanExperienceRequest, PlanExperienceResponse,
    ManageDayWiseItineraryRequest, ManageDayWiseItineraryResponse,
    GetUpdatedStateResponse, GetUpdatedStateRequest,
)

@app.post("/manage_day_wise_itinerary", response_model=ManageDayWiseItineraryResponse)
async def manage_day_wise_itinerary(req: ManageDayWiseItineraryRequest):
    logger.info("legacy manage_day_wise_itinerary called", extra=_ctx(user_id=req.user_id))
    state = get_user_state(req.user_id)
    updated_experiences_data = state.get("raw_experience_response")
    consolidated_updates_list = state.get("consolidated_updates_list")
    consolidated_updates_with_conflicts = merge_diff_results(consolidated_updates_list)
    final_consolidated_updates = clean_conflicts_with_truth(consolidated_updates_with_conflicts, updated_experiences_data)

    payload = {
        "user_id": req.user_id,
        "starting_location": req.user_starting_location,
        "considerations": req.considerations,
        "experiences": updated_experiences_data,
        "accomodations": [],
        "dinning": [],
        "flightis": [],
        "itinerary_country_updates": req.itinerary_country_updates,
        "new_countries_add": final_consolidated_updates["new_countries_add"],
        "countries_remove": final_consolidated_updates["countries_remove"],
        "itinerary_region_updates": req.itinerary_region_updates,
        "new_regions_add_by_country": final_consolidated_updates["new_regions_add_by_country"],
        "regions_remove_by_country": final_consolidated_updates["regions_remove_by_country"],
        "itinerary_city_updates": req.itinerary_city_updates,
        "new_cities_add_by_region": final_consolidated_updates["new_cities_add_by_region"],
        "cities_remove_by_region": final_consolidated_updates["cities_remove_by_region"],
        "itinerary_experience_updates": req.itinerary_experience_updates,
        "new_experiences_by_city": final_consolidated_updates["new_experiences_by_city"],
        "remove_experiences_by_city": final_consolidated_updates["remove_experiences_by_city"],
    }

    microservice_response = await call_microservice(f"{TRANSPORT_URL}/manage_day_wise_itinerary", payload=payload)

    await save_user_state(req.user_id, "raw_itinerary_response", microservice_response.get("raw_day_wise"))
    await save_user_state(req.user_id, "ideal_route_object", microservice_response.get("ideal_route_object"))

    return ManageDayWiseItineraryResponse(user_id=req.user_id, summarized_day_wise=microservice_response.get("summarized_day_wise"))

@app.post("/get_updated_state", response_model=GetUpdatedStateResponse)
async def get_updated_state(req: GetUpdatedStateRequest):
    logger.info("legacy get_updated_state called", extra=_ctx(user_id=req.user_id))
    state = get_user_state(req.user_id)
    if not state:
        state = await create_fresh_state(req.user_id)
    return GetUpdatedStateResponse(
        user_id=req.user_id,
        raw_experience_response=state.get("raw_experience_response"),
        raw_itinerary_response=state.get("raw_itinerary_response"),
        ideal_route_object=state.get("ideal_route_object"),
    )

# =============================================================================
if __name__ == "__main__":
    import uvicorn
    port = int(os.getenv("PORT", "8005"))
    logger.info("Starting travel-planner-service", extra=_ctx(port=port))
    uvicorn.run(app, host="0.0.0.0", port=port)
