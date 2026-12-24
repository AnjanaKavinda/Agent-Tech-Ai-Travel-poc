from __future__ import annotations
import os, time, json, asyncio, logging

import httpx
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from datetime import date

from fastapi import FastAPI, HTTPException
from fastapi.responses import RedirectResponse
from pydantic import BaseModel, Field
from redis import asyncio as redis_async

from utils import (
    Item,
    stable_json,
    google_search,
    normalize_items,
    PHOTO_NAME_RE,
    resolve_photo_uri,
    resolve_text_to_coords,
    strip_ids_and_coordinates,
    diff_experiences_data,
    PlacesAPIError,  # surfaced from utils for clear mapping
    validate_place_accuracy,  # ✅ NEW: Place validation
    enhance_query_specificity,  # ✅ NEW: Query enhancement
    calculate_distance_km,  # ✅ NEW: Distance calculation
)
from dotenv import load_dotenv

load_dotenv()
# -------- Logging setup
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("sightseeing-service")

app = FastAPI(title="sightseeing-service", version="1.2.1", root_path="/sightseeing")

# -------- Environment variables (no hardcoded keys)
GOOGLE_MAPS_API_KEY = os.getenv("GOOGLE_MAPS_API_KEY", "")
REQUEST_TIMEOUT = float(os.getenv("REQUEST_TIMEOUT_SECS", "12"))
CACHE_TTL_SEC = int(os.getenv("CACHE_TTL_SEC", "300"))
PAGINATION_DELAY_S = float(os.getenv("GOOGLE_PAGINATION_DELAY_SECS", "1.2"))
REDIS_URL = os.getenv("REDIS_URL", "redis://redis:6379/5")

GEMINI_GENERATE_KEY = os.getenv("GEMINI_GENERATE_KEY", "")
GEMINI_SUGGEST_KEY  = os.getenv("GEMINI_SUGGEST_KEY", "")

# Model configuration for LLM calls
SIGHTSEEING_MODEL = os.getenv("SIGHTSEEING_MODEL", "gemini-2.5-flash")

# Validate required environment variables
if not GOOGLE_MAPS_API_KEY:
    logger.warning("GOOGLE_MAPS_API_KEY not configured - /search endpoint will fail")
if not GEMINI_GENERATE_KEY:
    logger.warning("GEMINI_GENERATE_KEY not configured - /plan_experiences will fail")
if not GEMINI_SUGGEST_KEY:
    logger.warning("GEMINI_SUGGEST_KEY not configured - /suggest_experiences will fail")

# -------- Redis Cache (replaces in-memory cache)
_redis: Optional[redis_async.Redis] = None

async def get_redis() -> Optional[redis_async.Redis]:
    """Get or create Redis connection"""
    global _redis
    if not REDIS_URL:
        logger.warning("REDIS_URL not configured, caching disabled")
        return None
    if _redis is None:
        try:
            _redis = redis_async.from_url(REDIS_URL, decode_responses=False)
            await _redis.ping()
            logger.info(f"Connected to Redis successfully: {REDIS_URL}")
        except Exception as e:
            logger.error(f"Failed to connect to Redis: {e}")
            _redis = None
    return _redis

async def cache_get(k: str) -> Optional[Any]:
    """Get value from Redis cache with fallback to in-memory"""
    r = await get_redis()
    if not r:
        # Fallback to in-memory cache if Redis unavailable
        return _memory_cache_get(k)
    try:
        data = await r.get(k)
        if data:
            return json.loads(data)
    except Exception as e:
        logger.error(f"Redis get error for key {k}: {e}")
        return _memory_cache_get(k)
    return None

async def cache_set(k: str, v: Any, ttl: int = CACHE_TTL_SEC) -> None:
    """Set value in Redis cache with fallback to in-memory"""
    r = await get_redis()
    if not r:
        # Fallback to in-memory cache if Redis unavailable
        _memory_cache_set(k, v)
        return
    try:
        await r.setex(k, ttl, json.dumps(v))
    except Exception as e:
        logger.error(f"Redis set error for key {k}: {e}")
        _memory_cache_set(k, v)

# -------- Fallback in-memory cache (for when Redis is unavailable)
_memory_cache: Dict[str, Dict[str, Any]] = {}

def _memory_cache_get(k: str) -> Optional[Any]:
    """In-memory cache fallback"""
    ent = _memory_cache.get(k)
    if not ent:
        return None
    if time.time() - ent["ts"] > CACHE_TTL_SEC:
        _memory_cache.pop(k, None)
        return None
    return ent["data"]

def _memory_cache_set(k: str, v: Any) -> None:
    """In-memory cache fallback"""
    _memory_cache[k] = {"ts": time.time(), "data": v}

@app.on_event("shutdown")
async def shutdown():
    """Cleanup Redis connection on shutdown"""
    global _redis
    if _redis:
        try:
            await _redis.close()
            logger.info("Redis connection closed")
        except Exception as e:
            logger.error(f"Error closing Redis connection: {e}")
        finally:
            _redis = None

# -------- Schemas for endpoints
class SuggestExperienceRequest(BaseModel):
    user_id: str
    queries: List[str]

class SuggestExperienceResponse(BaseModel):
    user_id: str
    results: Dict[str, Any]

class DetailedExperiencesRequest(BaseModel):
    user_id: str
    current_experience_data: Optional[List[Dict[str, Any]]] = Field(
        default=None,
        description="Current experience data state. If None, will generate new plan. Pass existing state for updates."
    )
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
    limit: int = Field(default=20, ge=1, le=30, description="Maximum number of attractions to return (default: 20 for multiple options)")
    in_date: Optional[date] = Field(default=None, description="Check-in date for duration calculation")
    out_date: Optional[date] = Field(default=None, description="Check-out date for duration calculation")

class SearchResponse(BaseModel):
    items: List[Item] = Field(default_factory=list)
    
class BulkSearchRequest(BaseModel):
    """Request model for searching multiple cities in parallel with duration-based optimization"""
    cities: List[str] = Field(..., description="List of cities to search")
    prefs: Dict[str, Any] = Field(default_factory=dict, description="User preferences for attractions")
    locations: Optional[List[Dict[str, Any]]] = Field(
        default=None,
        description="Detailed location info with in_date/out_date for each city"
    )

class CitySearchResult(BaseModel):
    """Result for a single city search"""
    city: str
    items: List[Item] = Field(default_factory=list)
    duration_days: Optional[int] = None
    recommended_count: Optional[int] = None

class BulkSearchResponse(BaseModel):
    """Response model for bulk city searches"""
    results: List[CitySearchResult] = Field(default_factory=list)

@app.get("/health")
async def health():
    return {"status": "ok"}

@app.get("/photos/{photo_name:path}")
async def photo(photo_name: str):
    """Redirect to a Google Places photo without exposing the API key."""
    if not PHOTO_NAME_RE.fullmatch(photo_name):
        raise HTTPException(404, "photo_not_found")
    if not GOOGLE_MAPS_API_KEY:
        raise HTTPException(503, "photos_not_configured")
    try:
        uri = await resolve_photo_uri(photo_name, GOOGLE_MAPS_API_KEY, REQUEST_TIMEOUT)
    except httpx.HTTPStatusError as e:
        logger.warning("Photo lookup failed with status %s", e.response.status_code)
        # Google answers 400 or 404 for names that are wrong or have expired
        if e.response.status_code in (400, 404):
            raise HTTPException(404, "photo_not_found")
        raise HTTPException(502, "photo_unavailable")
    except (httpx.HTTPError, KeyError, ValueError) as e:
        logger.warning("Photo lookup failed: %s", type(e).__name__)
        raise HTTPException(502, "photo_unavailable")
    return RedirectResponse(uri, status_code=302, headers={"Cache-Control": "private, max-age=600"})

def _calculate_attraction_limit(in_date: Optional[date], out_date: Optional[date], default_limit: int = 20) -> int:
    """
    Calculate the appropriate number of attractions based on stay duration.
    
    ✅ PHASE 2 UPDATE: Increased limits to provide multiple options per time slot
    
    Logic (Updated for Multiple Options):
    - Day trip (1 day): 8 attractions (2-3 options per time slot)
    - Short stay (2-3 days): 12-15 attractions (multiple choices for each activity)
    - Medium stay (4-7 days): 18-25 attractions (primary + alternatives)
    - Long stay (8+ days): 25-30 attractions (comprehensive options with alternatives)
    
    Rationale:
    - Provides 2-3 options per time slot instead of 1
    - Allows transport service to select primary + alternatives
    - Users get choices without overwhelming them (system filters to best options)
    - Planning service can optimize based on route, time, preferences
    """
    if not in_date or not out_date:
        logger.info(f"No dates provided, using default limit: {default_limit}")
        return default_limit
    
    try:
        duration_days = (out_date - in_date).days
    except Exception as e:
        logger.warning(f"Could not calculate duration: {e}, using default limit")
        return default_limit
    
    # Ensure minimum 1 day
    duration_days = max(1, duration_days)
    
    # Calculate based on duration (INCREASED for multiple options)
    if duration_days == 1:
        # Day trip: 8 attractions (was 5)
        limit = 8
    elif duration_days == 2:
        # Weekend: 12 attractions (was 8)
        limit = 12
    elif duration_days == 3:
        # Long weekend: 15 attractions (was 10)
        limit = 15
    elif duration_days <= 5:
        # Work week: 18-22 attractions (was 12-15)
        limit = min(22, 15 + (duration_days - 3) * 3)
    elif duration_days <= 7:
        # Full week: 22-25 attractions (was 15-18)
        limit = min(25, 22 + (duration_days - 5))
    else:
        # Extended stay: 25-30 attractions (was 18-25)
        limit = min(30, 25 + (duration_days - 7) // 2)
    
    logger.info(f"📊 Duration: {duration_days} days → Recommending {limit} attractions (multiple options enabled)")
    return limit

# -------- Prompt loader (defensive)
def load_prompt(name: str) -> str:
    base = Path(__file__).parent / "prompts"
    path = base / f"{name}.txt"
    if not path.exists():
        raise HTTPException(
            status_code=500,
            detail={"error": "prompt_missing", "file": str(path)}
        )
    try:
        return path.read_text(encoding="utf-8")
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail={"error": "prompt_read_error", "file": str(path), "message": str(e)}
        )

# Initialize prompts once (fail-fast if missing)
SYSTEM_PROMPT = load_prompt("structured_gen")
SUGGEST_PROMPT = load_prompt("suggest")

# -------- Gemini clients (lazy, with errors mapped)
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

# -------- LLM calls (with structured failures)
async def _gemini_generate_dataset(payload: Dict[str, Any]) -> List[Dict[str, Any]]:
    client = _get_gemini_generate()
    try:
        from google.genai import types
        inputs = [{"role": "user", "parts": [{"text": json.dumps(payload, ensure_ascii=False)}]}]
        resp = await client.aio.models.generate_content(
            model=SIGHTSEEING_MODEL,
            contents=inputs,
            config=types.GenerateContentConfig(
                system_instruction=SYSTEM_PROMPT,
                response_mime_type="application/json",
            ),
        )
        raw = resp.candidates[0].content.parts[0].text
        return json.loads(raw)
    except Exception as e:
        raise HTTPException(
            status_code=502,
            detail={"error": "gemini_generate_failed", "message": str(e)}
        )

async def _gemini_suggest(queries: List[str]) -> Dict[str, str]:
    client = _get_gemini_suggest()
    try:
        from google.genai import types
        inputs = [{"role": "user", "parts": [{"text": str(queries)}]}]
        resp = await client.aio.models.generate_content(
            model=SIGHTSEEING_MODEL,
            contents=inputs,
            config=types.GenerateContentConfig(
                system_instruction=SUGGEST_PROMPT,
                response_mime_type="application/json",
            ),
        )
        raw = resp.candidates[0].content.parts[0].text
        return json.loads(raw)
    except Exception as e:
        raise HTTPException(
            status_code=502,
            detail={"error": "gemini_suggest_failed", "message": str(e)}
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
    logger.info(f"Suggest experiences request for user_id={req.user_id}, queries={len(req.queries)}")
    try:
        data = await _gemini_suggest(req.queries)
        logger.info(f"Successfully generated {len(data)} experience suggestions for user_id={req.user_id}")
        return SuggestExperienceResponse(user_id=req.user_id, results=data)
    except Exception as e:
        logger.error(f"Failed to suggest experiences for user_id={req.user_id}: {e}")
        raise

@app.post("/plan_experiences", response_model=DetailedExperiencesAgentResponse)
async def plan_experiences(request: DetailedExperiencesRequest) -> DetailedExperiencesAgentResponse:
    uid = request.user_id
    logger.info(f"Plan experiences request for user_id={uid}")
    logger.debug(f"Request details - preferences: {len(request.user_preferences)}, "
                 f"add_countries: {request.add_countries}, remove_countries: {request.remove_countries_ids}, "
                 f"add_cities: {request.add_cities}, remove_cities: {request.remove_cities_ids}")
    
    # STATELESS: Accept state from request instead of loading from memory
    # Maintain backward compatibility: check in-memory state if not provided
    if request.current_experience_data is not None:
        # Stateless mode: use provided state
        sample = request.current_experience_data
        logger.info(f"Using provided experience data (stateless mode) for user_id={uid}")
    else:
        # Backward compatibility: use in-memory state
        logger.warning(f"No current_experience_data provided, falling back to in-memory state for user_id={uid}")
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

    logger.info(f"Calling Gemini LLM for experience generation, user_id={uid}")
    updated = await _gemini_generate_dataset(payload)
    logger.info(f"LLM generated {len(updated or [])} countries for user_id={uid}")

    # Enrich verified fixed-location experiences with real coords via Places
    logger.info(f"Starting coordinate enrichment for user_id={uid}")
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
        except PlacesAPIError:
            return None
        except Exception:
            return None

    coords: List[Optional[Tuple[float, float]]] = []
    if q_texts:
        logger.info(f"Enriching {len(q_texts)} fixed-location experiences with coordinates, user_id={uid}")
        coords = await asyncio.gather(*[_fetch(q) for q in q_texts])
        successful_coords = sum(1 for c in coords if c is not None)
        logger.info(f"Successfully resolved {successful_coords}/{len(q_texts)} coordinates, user_id={uid}")
    else:
        logger.info(f"No fixed-location experiences to enrich, user_id={uid}")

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

    logger.info(f"Computed diffs for user_id={uid}: "
               f"added_countries={len(updates.get('new_countries_add', {}))}, "
               f"removed_countries={len(updates.get('countries_remove', {}))}")

    # STATELESS: Update in-memory state only for backward compatibility
    # Travel Planner should manage state, not this service
    if request.current_experience_data is None:
        # Only update in-memory state if using legacy mode
        async with _lock(uid):
            state = _user_state.get(uid) or {}
            state["sample_experience_data"] = updated
            _user_state[uid] = state
            logger.debug(f"Updated in-memory state (legacy mode) for user_id={uid}")

    logger.info(f"Successfully completed plan_experiences for user_id={uid}")

    return DetailedExperiencesAgentResponse(
            user_id=uid,
            raw_response=updated,
            summarized_response=summarized,
            updates=updates,
        )

# -------- New /search (real Places) with clean error mapping
@app.post("/search", response_model=SearchResponse)
async def search(req: SearchRequest) -> SearchResponse:
    city = (req.city or "").strip()
    
    # Calculate duration-based limit if dates provided
    effective_limit = req.limit
    if req.in_date and req.out_date:
        calculated_limit = _calculate_attraction_limit(req.in_date, req.out_date, req.limit)
        effective_limit = min(calculated_limit, req.limit) if req.limit else calculated_limit
        logger.info(f"Duration-based limit calculated: {calculated_limit}, effective: {effective_limit}")
    
    logger.info(f"Search request for city={city}, limit={effective_limit}, prefs={list(req.prefs.keys())}")
    
    if not city:
        logger.warning("Search request missing city parameter")
        raise HTTPException(400, {"error": "missing_city"})
    if not GOOGLE_MAPS_API_KEY:
        logger.error("GOOGLE_MAPS_API_KEY not configured")
        raise HTTPException(500, {"error": "missing_google_maps_api_key"})

    ck = f"sights:{city}:{effective_limit}:{stable_json(req.prefs)}"
    if req.in_date and req.out_date:
        ck += f":{req.in_date}:{req.out_date}"
    
    cached = await cache_get(ck)
    if cached:
        logger.info(f"Cache HIT for city={city}, returning {len(cached)} items from cache")
        return SearchResponse(items=[Item(**x) for x in cached])

    logger.info(f"Cache MISS for city={city}, calling Google Places API")
    try:
        raw = await google_search(
            city=city,
            limit=effective_limit,
            prefs=req.prefs,
            api_key=GOOGLE_MAPS_API_KEY,
            timeout_secs=REQUEST_TIMEOUT,
            pagination_delay_s=PAGINATION_DELAY_S,
        )
        logger.info(f"Google Places API returned {len(raw or [])} raw results for city={city}")
        
        # ✅ NEW: Validate and filter results for accuracy
        if raw:
            # Get city coordinates for proximity validation
            city_coords = await resolve_text_to_coords(city, GOOGLE_MAPS_API_KEY, REQUEST_TIMEOUT)
            expected_coords = None
            if city_coords:
                expected_coords = {"lat": city_coords[0], "lng": city_coords[1]}
            
            # Add confidence scores to each place
            validated_raw = []
            for place in raw:
                confidence = validate_place_accuracy(
                    query=city,  # Using city as baseline query
                    place_result=place,
                    expected_coords=expected_coords,
                    city_name=city
                )
                place["_confidence"] = confidence
                
                # Only keep places with confidence >= 0.5 (50%)
                if confidence >= 0.5:
                    validated_raw.append(place)
                else:
                    display_name = place.get("displayName", {})
                    name = display_name.get("text", "Unknown") if isinstance(display_name, dict) else str(display_name)
                    logger.warning(f"Filtered out low-confidence result: '{name}' (confidence: {confidence:.2f})")
            
            # Sort by confidence * rating for best results first
            validated_raw.sort(
                key=lambda p: p.get("_confidence", 0) * (p.get("rating", 0) or 0),
                reverse=True
            )
            
            logger.info(f"Validated {len(validated_raw)}/{len(raw)} results passed confidence threshold")
            raw = validated_raw
        
    except PlacesAPIError as e:
        logger.error(f"Google Places API error for city={city}: status={e.status_code}, detail={e.detail}")
        raise HTTPException(
            status_code=502,
            detail={
                "error": "places_upstream_failed",
                "upstream_status": e.status_code,
                "detail": e.detail,
            },
        )
    except Exception as e:
        logger.error(f"Unexpected error during Google Places search for city={city}: {e}")
        raise HTTPException(500, {"error": "search_unexpected_failure", "message": str(e)})

    items = normalize_items(raw or [])
    await cache_set(ck, [x.model_dump() for x in items])
    
    logger.info(f"Returning {len(items)} sightseeing items for city={city}, effective_limit={effective_limit}")
    
    return SearchResponse(items=items)

async def _search_single_city(
    city: str,
    prefs: Dict[str, Any],
    in_date: Optional[date],
    out_date: Optional[date],
    default_limit: int = 12
) -> CitySearchResult:
    """
    Search for attractions in a single city with duration-based optimization.
    Designed to be called in parallel for multiple cities.
    """
    city = city.strip()
    
    # Calculate duration-based limit
    limit = _calculate_attraction_limit(in_date, out_date, default_limit)
    duration_days = (out_date - in_date).days if (in_date and out_date) else None
    
    logger.info(f"Searching {city}: duration={duration_days} days, limit={limit}")
    
    if not GOOGLE_MAPS_API_KEY:
        logger.error(f"GOOGLE_MAPS_API_KEY not configured for city={city}")
        raise HTTPException(500, {"error": "missing_google_maps_api_key"})

    # Check cache
    ck = f"sights:{city}:{limit}:{stable_json(prefs)}"
    if in_date and out_date:
        ck += f":{in_date}:{out_date}"
    
    cached = await cache_get(ck)
    if cached:
        logger.info(f"Cache HIT for city={city}")
        return CitySearchResult(
            city=city,
            items=[Item(**x) for x in cached],
            duration_days=duration_days,
            recommended_count=limit
        )

    # Fetch from Google Places API
    logger.info(f"Cache MISS for city={city}, calling Google Places API")
    try:
        raw = await google_search(
            city=city,
            limit=limit,
            prefs=prefs,
            api_key=GOOGLE_MAPS_API_KEY,
            timeout_secs=REQUEST_TIMEOUT,
            pagination_delay_s=PAGINATION_DELAY_S,
        )
        logger.info(f"Google Places API returned {len(raw or [])} results for city={city}")
        
        # ✅ NEW: Validate and filter results for accuracy
        if raw:
            # Get city coordinates for proximity validation
            city_coords = await resolve_text_to_coords(city, GOOGLE_MAPS_API_KEY, REQUEST_TIMEOUT)
            expected_coords = None
            if city_coords:
                expected_coords = {"lat": city_coords[0], "lng": city_coords[1]}
            
            # Add confidence scores to each place
            validated_raw = []
            for place in raw:
                confidence = validate_place_accuracy(
                    query=city,
                    place_result=place,
                    expected_coords=expected_coords,
                    city_name=city
                )
                place["_confidence"] = confidence
                
                # Only keep places with confidence >= 0.5 (50%)
                if confidence >= 0.5:
                    validated_raw.append(place)
                else:
                    display_name = place.get("displayName", {})
                    name = display_name.get("text", "Unknown") if isinstance(display_name, dict) else str(display_name)
                    logger.warning(f"Filtered out low-confidence result: '{name}' (confidence: {confidence:.2f})")
            
            # Sort by confidence * rating for best results first
            validated_raw.sort(
                key=lambda p: p.get("_confidence", 0) * (p.get("rating", 0) or 0),
                reverse=True
            )
            
            logger.info(f"Validated {len(validated_raw)}/{len(raw)} results passed confidence threshold")
            raw = validated_raw
        
    except PlacesAPIError as e:
        logger.error(f"Google Places API error for city={city}: {e.detail}")
        raise
    except Exception as e:
        logger.error(f"Unexpected error for city={city}: {e}")
        raise

    items = normalize_items(raw or [])
    await cache_set(ck, [x.model_dump() for x in items])
    
    logger.info(f"Returning {len(items)} attractions for {city} (duration: {duration_days} days)")
    
    return CitySearchResult(
        city=city,
        items=items,
        duration_days=duration_days,
        recommended_count=limit
    )

@app.post("/search_bulk", response_model=BulkSearchResponse)
async def search_bulk(req: BulkSearchRequest) -> BulkSearchResponse:
    """
    Search for attractions in multiple cities in parallel with duration-based optimization.
    
    This endpoint processes multiple cities concurrently, significantly faster than
    calling /search multiple times. It also intelligently adjusts the number of
    attractions based on the duration of stay in each city.
    """
    if not req.cities:
        raise HTTPException(400, {"error": "missing_cities"})
    
    logger.info(f"Bulk search request for {len(req.cities)} cities in PARALLEL")
    
    # Prepare city search tasks
    tasks = []
    for i, city in enumerate(req.cities):
        in_date = None
        out_date = None
        
        # Extract dates from locations if provided
        if req.locations and i < len(req.locations):
            loc = req.locations[i]
            in_date = loc.get("in_date")
            out_date = loc.get("out_date")
            
            # Convert string dates to date objects if needed
            if isinstance(in_date, str):
                from datetime import datetime
                in_date = datetime.strptime(in_date, "%Y-%m-%d").date()
            if isinstance(out_date, str):
                from datetime import datetime
                out_date = datetime.strptime(out_date, "%Y-%m-%d").date()
        
        tasks.append(_search_single_city(city, req.prefs, in_date, out_date))
    
    # Execute all searches in parallel
    results = await asyncio.gather(*tasks, return_exceptions=True)
    
    # Process results and handle exceptions
    city_results = []
    for i, result in enumerate(results):
        if isinstance(result, Exception):
            city_name = req.cities[i]
            logger.error(f"Error searching {city_name}: {result}")
            # Add empty result for failed city
            city_results.append(CitySearchResult(
                city=city_name,
                items=[],
                duration_days=None,
                recommended_count=0
            ))
        else:
            city_results.append(result)
    
    # Log summary
    total_attractions = sum(len(r.items) for r in city_results)
    logger.info(f"Bulk search complete: {len(city_results)} cities, {total_attractions} total attractions")
    
    return BulkSearchResponse(results=city_results)

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8007)
