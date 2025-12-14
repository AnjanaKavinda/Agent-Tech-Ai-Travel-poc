# main.py
from __future__ import annotations
import os, time, json, asyncio, logging, uuid
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field, ValidationError

from utils import (
    Item,
    stable_json,
    google_search,
    normalize_items,
    resolve_text_to_coords,
    strip_ids_and_coordinates,
    diff_experiences_data,
    PlacesAPIError,  # surfaced from utils for clear mapping
)

# -----------------------------------------------------------------------------
# Logging setup
# -----------------------------------------------------------------------------
LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO").upper()
logging.basicConfig(
    level=getattr(logging, LOG_LEVEL, logging.INFO),
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
)
log = logging.getLogger("sightseeing-service")

def _ctx(extra: Dict[str, Any] | None = None, **kwargs) -> Dict[str, Any]:
    d = dict(extra or {})
    for k, v in kwargs.items():
        if v is not None:
            d[k] = v
    return d

# -----------------------------------------------------------------------------
# App
# -----------------------------------------------------------------------------
app = FastAPI(title="sightseeing-service", version="1.3.1", root_path="/sightseeing")

# -------- Env (no hardcoded keys here ideally)
GOOGLE_MAPS_API_KEY = os.getenv("GOOGLE_MAPS_API_KEY", "AIzaSyCDXOmCn15dQA3DJjub7acGtNFVrPcQVDo")
REQUEST_TIMEOUT = float(os.getenv("REQUEST_TIMEOUT_SECS", "12"))
CACHE_TTL_SEC = int(os.getenv("CACHE_TTL_SEC", "300"))
PAGINATION_DELAY_S = float(os.getenv("GOOGLE_PAGINATION_DELAY_SECS", "1.2"))

# Dynamic per-city sizing knobs
PLACES_PER_DAY = int(os.getenv("PLACES_PER_DAY", "6"))
MIN_PER_CITY   = int(os.getenv("MIN_PER_CITY", "6"))
MAX_PER_CITY   = int(os.getenv("MAX_PER_CITY", "24"))

GEMINI_GENERATE_KEY = os.getenv("GEMINI_GENERATE_KEY", "")
GEMINI_SUGGEST_KEY  = os.getenv("GEMINI_SUGGEST_KEY", "")

# -------- Cache (search fanout)
_cache: Dict[str, Dict[str, Any]] = {}

def cache_get(k: str) -> Optional[Any]:
    ent = _cache.get(k)
    if not ent:
        return None
    if time.time() - ent["ts"] > CACHE_TTL_SEC:
        _cache.pop(k, None)
        return None
    return ent["data"]

def cache_set(k: str, v: Any) -> None:
    _cache[k] = {"ts": time.time(), "data": v}

def cache_stats() -> Dict[str, Any]:
    return {"entries": len(_cache)}

# -----------------------------------------------------------------------------
# Request ID middleware
# -----------------------------------------------------------------------------
@app.middleware("http")
async def add_request_id(request: Request, call_next):
    req_id = request.headers.get("X-Request-Id") or str(uuid.uuid4())
    start = time.time()
    try:
        response = await call_next(request)
        duration_ms = int((time.time() - start) * 1000)
        log.info(
            "request_complete",
            extra=_ctx(
                method=request.method,
                path=str(request.url.path),
                status=response.status_code,
                duration_ms=duration_ms,
                request_id=req_id,
            ),
        )
        response.headers["X-Request-Id"] = req_id
        return response
    except Exception as e:
        duration_ms = int((time.time() - start) * 1000)
        log.error(
            "request_crashed",
            extra=_ctx(
                method=request.method,
                path=str(request.url.path),
                error_type=e.__class__.__name__,
                error=str(e),
                duration_ms=duration_ms,
                request_id=req_id,
            ),
            exc_info=True,
        )
        # Let global exception handlers below convert it to a JSON response
        raise

# -----------------------------------------------------------------------------
# Global exception handlers
# -----------------------------------------------------------------------------
@app.exception_handler(HTTPException)
async def http_exception_handler(req: Request, exc: HTTPException):
    req_id = req.headers.get("X-Request-Id")
    log.warning(
        "http_exception",
        extra=_ctx(
            path=req.url.path,
            status=exc.status_code,
            detail=str(exc.detail),
            request_id=req_id,
        ),
    )
    return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail})

@app.exception_handler(ValidationError)
async def validation_exception_handler(req: Request, exc: ValidationError):
    req_id = req.headers.get("X-Request-Id")
    log.warning(
        "validation_error",
        extra=_ctx(path=req.url.path, errors=exc.errors(), request_id=req_id),
    )
    return JSONResponse(status_code=422, content={"detail": exc.errors()})

@app.exception_handler(Exception)
async def unhandled_exception_handler(req: Request, exc: Exception):
    req_id = req.headers.get("X-Request-Id")
    log.error(
        "unhandled_exception",
        extra=_ctx(
            path=req.url.path,
            error_type=exc.__class__.__name__,
            error=str(exc),
            request_id=req_id,
        ),
        exc_info=True,
    )
    return JSONResponse(
        status_code=500,
        content={"detail": f"internal_error:{exc.__class__.__name__}:{str(exc)}"},
    )

# -----------------------------------------------------------------------------
# Schemas for endpoints
# -----------------------------------------------------------------------------
class SuggestExperienceRequest(BaseModel):
    user_id: str
    queries: List[str]

class SuggestExperienceResponse(BaseModel):
    user_id: str
    results: Dict[str, Any]

class DetailedExperiencesRequest(BaseModel):
    user_id: str
    user_preferences: List[str] = Field(default_factory=list)
    considerations: Optional[List[str]] = None
    add_experiences: Optional[List[str]] = None
    remove_experiences_ids: Optional[List[str]] = None
    add_countries: Optional[List[str]] = None
    remove_countries_ids: Optional[List[str]] = None
    add_regions: Optional[List[str]] = None
    remove_regions_ids: Optional[List[str]] = None
    add_cities: Optional[List[str]] = None
    remove_cities_ids: Optional[List[str]] = None

class DetailedExperiencesAgentResponse(BaseModel):
    user_id: str
    raw_response: Any
    summarized_response: Any
    updates: Any

class SearchRequest(BaseModel):
    city: str
    prefs: Dict[str, Any] = Field(default_factory=dict)
    limit: int = Field(default=12, ge=1, le=25)  # still honored if user overrides
    in_date: Optional[str] = None               # optional date-driven sizing
    out_date: Optional[str] = None

class SearchResponse(BaseModel):
    items: List[Item] = Field(default_factory=list)

class SearchSegment(BaseModel):
    city: str
    in_date: Optional[str] = None
    out_date: Optional[str] = None

class MultiSearchRequest(BaseModel):
    locations: List[SearchSegment]
    prefs: Dict[str, Any] = Field(default_factory=dict)

class MultiSearchResponse(BaseModel):
    results: Dict[str, List[Item]] = Field(default_factory=dict)

# -----------------------------------------------------------------------------
# Health + startup/shutdown
# -----------------------------------------------------------------------------
@app.get("/health")
async def health():
    return {"status": "ok", "cache": cache_stats()}

@app.on_event("startup")
async def _startup():
    log.info(
        "startup",
        extra=_ctx(
            version=app.version,
            cache_ttl_sec=CACHE_TTL_SEC,
            places_per_day=PLACES_PER_DAY,
            min_per_city=MIN_PER_CITY,
            max_per_city=MAX_PER_CITY,
        ),
    )
    if not GOOGLE_MAPS_API_KEY:
        log.warning("missing_google_maps_api_key")

@app.on_event("shutdown")
async def _shutdown():
    log.info("shutdown", extra=_ctx(cache=cache_stats()))

# -----------------------------------------------------------------------------
# Prompt loader (defensive)
# -----------------------------------------------------------------------------
def load_prompt(name: str) -> str:
    base = Path(__file__).parent / "prompts"
    path = base / f"{name}.txt"
    if not path.exists():
        raise HTTPException(
            status_code=500,
            detail={"error": "prompt_missing", "file": str(path)},
        )
    try:
        return path.read_text(encoding="utf-8")
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail={"error": "prompt_read_error", "file": str(path), "message": str(e)},
        )

# Initialize prompts once (fail-fast if missing)
SYSTEM_PROMPT = load_prompt("structured_gen")
SUGGEST_PROMPT = load_prompt("suggest")

# -----------------------------------------------------------------------------
# Gemini clients (lazy, with errors mapped)
# -----------------------------------------------------------------------------
_gemini_generate_client = None
_gemini_suggest_client = None

def _get_gemini_generate():
    global _gemini_generate_client
    if _gemini_generate_client is None:
        if not GEMINI_GENERATE_KEY:
            raise HTTPException(500, {"error": "gemini_generate_key_missing"})
        try:
            from google import genai
        except Exception as e:
            raise HTTPException(500, {"error": "gemini_sdk_import_error", "message": str(e)})
        try:
            _gemini_generate_client = genai.Client(api_key=GEMINI_GENERATE_KEY)
        except Exception as e:
            raise HTTPException(500, {"error": "gemini_client_init_failed", "message": str(e)})
    return _gemini_generate_client

def _get_gemini_suggest():
    global _gemini_suggest_client
    if _gemini_suggest_client is None:
        if not GEMINI_SUGGEST_KEY:
            raise HTTPException(500, {"error": "gemini_suggest_key_missing"})
        try:
            from google import genai
        except Exception as e:
            raise HTTPException(500, {"error": "gemini_sdk_import_error", "message": str(e)})
        try:
            _gemini_suggest_client = genai.Client(api_key=GEMINI_SUGGEST_KEY)
        except Exception as e:
            raise HTTPException(500, {"error": "gemini_client_init_failed", "message": str(e)})
    return _gemini_suggest_client

# -------- LLM calls (with structured failures + logs)
async def _gemini_generate_dataset(payload: Dict[str, Any]) -> List[Dict[str, Any]]:
    t0 = time.time()
    client = _get_gemini_generate()
    try:
        from google.genai import types
        inputs = [{"role": "user", "parts": [{"text": json.dumps(payload, ensure_ascii=False)}]}]
        resp = await client.aio.models.generate_content(
            model="gemini-2.5-flash",
            contents=inputs,
            config=types.GenerateContentConfig(
                system_instruction=SYSTEM_PROMPT,
                response_mime_type="application/json",
            ),
        )
        raw = resp.candidates[0].content.parts[0].text
        data = json.loads(raw)
        log.info("gemini_generate_ok", extra=_ctx(elapsed_ms=int((time.time()-t0)*1000)))
        return data
    except Exception as e:
        log.warning(
            "gemini_generate_failed",
            extra=_ctx(error_type=e.__class__.__name__, error=str(e), elapsed_ms=int((time.time()-t0)*1000)),
        )
        raise HTTPException(
            status_code=502,
            detail={"error": "gemini_generate_failed", "message": str(e)},
        )

async def _gemini_suggest(queries: List[str]) -> Dict[str, str]:
    t0 = time.time()
    client = _get_gemini_suggest()
    try:
        from google.genai import types
        inputs = [{"role": "user", "parts": [{"text": str(queries)}]}]
        resp = await client.aio.models.generate_content(
            model="gemini-2.5-flash",
            contents=inputs,
            config=types.GenerateContentConfig(
                system_instruction=SUGGEST_PROMPT,
                response_mime_type="application/json",
            ),
        )
        raw = resp.candidates[0].content.parts[0].text
        data = json.loads(raw)
        log.info("gemini_suggest_ok", extra=_ctx(elapsed_ms=int((time.time()-t0)*1000)))
        return data
    except Exception as e:
        log.warning(
            "gemini_suggest_failed",
            extra=_ctx(error_type=e.__class__.__name__, error=str(e), elapsed_ms=int((time.time()-t0)*1000)),
        )
        raise HTTPException(
            status_code=502,
            detail={"error": "gemini_suggest_failed", "message": str(e)},
        )

# -------- Old endpoints (stateful behavior preserved; robust error handling)
_user_state: Dict[str, Dict[str, Any]] = {}
_user_locks: Dict[str, asyncio.Lock] = {}
def _lock(user_id: str) -> asyncio.Lock:
    if user_id not in _user_locks:
        _user_locks[user_id] = asyncio.Lock()
    return _user_locks[user_id]

@app.post("/suggest_experiences", response_model=SuggestExperienceResponse)
async def suggest_experiences(req: SuggestExperienceRequest) -> SuggestExperienceResponse:
    log.info("suggest_experiences", extra=_ctx(user_id=req.user_id, queries=len(req.queries)))
    data = await _gemini_suggest(req.queries)
    return SuggestExperienceResponse(user_id=req.user_id, results=data)

@app.post("/plan_experiences", response_model=DetailedExperiencesAgentResponse)
async def plan_experiences(request: DetailedExperiencesRequest) -> DetailedExperiencesAgentResponse:
    uid = request.user_id
    log.info("plan_experiences_begin", extra=_ctx(user_id=uid))
    async with _lock(uid):
        state = _user_state.get(uid) or {"sample_experience_data": []}
        sample = state["sample_experience_data"]

        payload = {
            "sample_experience_data": sample,
            "user_preferences": request.user_preferences,
            "considerations": request.considerations,
            "add_experiences": request.add_experiences,
            "remove_experiences_ids": request.remove_experiences_ids,
            "add_countries": request.add_countries,
            "remove_countries_ids": request.remove_countries_ids,
            "add_regions": request.add_regions,
            "remove_regions_ids": request.remove_regions_ids,
            "add_cities": request.add_cities,
            "remove_cities_ids": request.remove_cities_ids,
        }

        updated = await _gemini_generate_dataset(payload)

        # Enrich verified fixed-location experiences with real coords via Places
        q_texts: List[str] = []
        exp_ids: List[str] = []
        for country in updated or []:
            for region in country.get("regions", []) or []:
                for city in region.get("cities", []) or []:
                    city_name = city.get("name")
                    for exp in city.get("experiences", []) or []:
                        if exp.get("fixed_location") is True:
                            name = exp.get("name")
                            if name and city_name:
                                q_texts.append(
                                    f"{name}, {city_name}, {region.get('name')}, {country.get('name')}"
                                )
                                exp_ids.append(exp.get("id"))

        async def _fetch(q: str):
            try:
                return await resolve_text_to_coords(q, GOOGLE_MAPS_API_KEY, REQUEST_TIMEOUT)
            except PlacesAPIError as e:
                log.info("resolve_text_to_coords_fail", extra=_ctx(query=q, status=e.status_code))
                return None
            except Exception as e:
                log.info("resolve_text_to_coords_error", extra=_ctx(query=q, error=str(e)))
                return None

        coords: List[Optional[Tuple[float, float]]] = []
        if q_texts:
            coords = await asyncio.gather(*[_fetch(q) for q in q_texts])

        id_to_coords: Dict[str, Optional[Tuple[float, float]]] = {eid: c for eid, c in zip(exp_ids, coords)}

        for country in updated or []:
            for region in country.get("regions", []) or []:
                for city in region.get("cities", []) or []:
                    for exp in city.get("experiences", []) or []:
                        eid = exp.get("id")
                        if not eid:
                            continue
                        c = id_to_coords.get(eid)
                        if c is None:
                            exp["fixed_location"] = False
                        else:
                            exp["coordinates"] = [float(c[0]), float(c[1])]

        summarized = strip_ids_and_coordinates(updated or [])
        updates = diff_experiences_data(sample or [], updated or [])
        state["sample_experience_data"] = updated
        _user_state[uid] = state

        log.info(
            "plan_experiences_done",
            extra=_ctx(
                user_id=uid,
                countries=len(updated or []),
            ),
        )
        return DetailedExperiencesAgentResponse(
            user_id=uid,
            raw_response=updated,
            summarized_response=summarized,
            updates=updates,
        )

# ------------------------- date helpers for dynamic sizing --------------------
from datetime import date as _date
def _parse_date(d: Optional[str]) -> Optional[_date]:
    if not d:
        return None
    try:
        return _date.fromisoformat(d)
    except Exception:
        return None

def _stay_days(in_date: Optional[str], out_date: Optional[str]) -> int:
    """Inclusive day count. Fallback to 1 if missing/invalid or negative."""
    din = _parse_date(in_date)
    dout = _parse_date(out_date)
    if not din or not dout:
        return 1
    delta = (dout - din).days + 1
    return max(1, delta)

def _limit_for_days(days: int) -> int:
    raw = days * PLACES_PER_DAY
    if raw < MIN_PER_CITY:
        return MIN_PER_CITY
    if raw > MAX_PER_CITY:
        return MAX_PER_CITY
    return raw

# -------- New /search (single city) with optional date-driven sizing
@app.post("/search", response_model=SearchResponse)
async def search(req: SearchRequest, request: Request) -> SearchResponse:
    t0 = time.time()
    city = (req.city or "").strip()
    if not city:
        raise HTTPException(400, {"error": "missing_city"})
    if not GOOGLE_MAPS_API_KEY:
        raise HTTPException(500, {"error": "missing_google_maps_api_key"})

    # If dates provided, compute dynamic limit; otherwise keep given/default.
    if req.in_date or req.out_date:
        days = _stay_days(req.in_date, req.out_date)
        dyn_limit = _limit_for_days(days)
    else:
        days = None
        dyn_limit = req.limit

    ck = f"sights:v2:{city}:{dyn_limit}:{stable_json(req.prefs)}:{req.in_date}:{req.out_date}"
    cached = cache_get(ck)
    if cached:
        log.info(
            "search_cache_hit",
            extra=_ctx(city=city, limit=dyn_limit, days=days, items=len(cached), request_id=request.headers.get("X-Request-Id")),
        )
        return SearchResponse(items=[Item(**x) for x in cached])

    try:
        raw = await google_search(
            city=city,
            limit=dyn_limit,
            prefs=req.prefs,
            api_key=GOOGLE_MAPS_API_KEY,
            timeout_secs=REQUEST_TIMEOUT,
            pagination_delay_s=PAGINATION_DELAY_S,
        )
    except PlacesAPIError as e:
        log.warning(
            "places_upstream_failed",
            extra=_ctx(city=city, status=e.status_code, detail=e.detail, request_id=request.headers.get("X-Request-Id")),
        )
        raise HTTPException(
            status_code=502,
            detail={
                "error": "places_upstream_failed",
                "upstream_status": e.status_code,
                "detail": e.detail,
            },
        )
    except Exception as e:
        log.error(
            "search_unexpected_failure",
            extra=_ctx(city=city, error_type=e.__class__.__name__, error=str(e), request_id=request.headers.get("X-Request-Id")),
            exc_info=True,
        )
        raise HTTPException(500, {"error": "search_unexpected_failure", "message": str(e)})

    items = normalize_items(raw or [])
    cache_set(ck, [x.model_dump() for x in items])

    log.info(
        "search_ok",
        extra=_ctx(
            city=city,
            requested_limit=req.limit,
            computed_limit=dyn_limit,
            days=days,
            items=len(items),
            elapsed_ms=int((time.time() - t0) * 1000),
            request_id=request.headers.get("X-Request-Id"),
        ),
    )
    return SearchResponse(items=items)

# -------- New /search_multi (multi-city) date-sized per segment
@app.post("/search_multi", response_model=MultiSearchResponse)
async def search_multi(req: MultiSearchRequest, request: Request) -> MultiSearchResponse:
    t0 = time.time()
    if not req.locations:
        return MultiSearchResponse(results={})
    if not GOOGLE_MAPS_API_KEY:
        raise HTTPException(500, {"error": "missing_google_maps_api_key"})

    results: Dict[str, List[Item]] = {}

    async def _one_city(seg: SearchSegment) -> Tuple[str, List[Item]]:
        city = (seg.city or "").strip()
        if not city:
            return "", []

        days = _stay_days(seg.in_date, seg.out_date)
        dyn_limit = _limit_for_days(days)

        ck = f"sights_multi:v2:{city}:{seg.in_date}:{seg.out_date}:{dyn_limit}:{stable_json(req.prefs)}"
        cached = cache_get(ck)
        if cached:
            log.info("multi_cache_hit", extra=_ctx(city=city, items=len(cached)))
            return city, [Item(**x) for x in cached]

        try:
            raw = await google_search(
                city=city,
                limit=dyn_limit,
                prefs=req.prefs,
                api_key=GOOGLE_MAPS_API_KEY,
                timeout_secs=REQUEST_TIMEOUT,
                pagination_delay_s=PAGINATION_DELAY_S,
            )
        except PlacesAPIError as e:
            log.warning("multi_city_fail", extra=_ctx(city=city, status=e.status_code))
            return city, []
        except Exception as e:
            log.warning("multi_city_error", extra=_ctx(city=city, error=str(e)))
            return city, []

        items = normalize_items(raw or [])
        cache_set(ck, [x.model_dump() for x in items])
        log.info("multi_city_ok", extra=_ctx(city=city, items=len(items), days=days, limit=dyn_limit))
        return city, items

    pairs = await asyncio.gather(*[asyncio.create_task(_one_city(seg)) for seg in req.locations])
    for city, items in pairs:
        if city:
            results[city] = items

    log.info(
        "search_multi_done",
        extra=_ctx(
            cities=len(results),
            elapsed_ms=int((time.time() - t0) * 1000),
            request_id=request.headers.get("X-Request-Id"),
        ),
    )
    return MultiSearchResponse(results=results)

if __name__ == "__main__":
    import uvicorn
    port = int(os.getenv("PORT", "8004"))
    log.info("starting_uvicorn", extra=_ctx(port=port))
    uvicorn.run(app, host="0.0.0.0", port=port)
