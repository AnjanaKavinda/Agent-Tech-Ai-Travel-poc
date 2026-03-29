from __future__ import annotations
import os, json, asyncio, logging
from contextlib import asynccontextmanager
from typing import List, Optional, Dict, Any, Tuple
from datetime import timedelta

from fastapi import FastAPI, HTTPException
from redis import asyncio as redis_async
import httpx
from dotenv import load_dotenv

from models import (
    ProximityDetail, LocationSegmentRestaurant, UserPreferencesRestaurant,
    OpenHours, RestaurantDetailsExtra, RestaurantDetails, MealRecommendations,
    CityRestaurantResult, RestaurantSearchRequest, RestaurantSearchResponse
)

# ----------------------------
# Load environment variables
# ----------------------------
load_dotenv()

ROOT_PATH = os.getenv("ROOT_PATH", "/dining")
APP_PORT = int(os.getenv("APP_PORT", "8003"))

GOOGLE_PLACES_API_KEY = os.getenv("GOOGLE_PLACES_API_KEY", "")
GOOGLE_PLACES_SEARCH_URL = os.getenv("GOOGLE_PLACES_SEARCH_URL", "https://places.googleapis.com/v1/places:searchText")
GOOGLE_PLACES_DETAILS_URL = os.getenv("GOOGLE_PLACES_DETAILS_URL", "https://places.googleapis.com/v1/places")
PLACES_LANGUAGE = os.getenv("PLACES_LANGUAGE", "en")
PLACES_REGION = os.getenv("PLACES_REGION", "US")
PLACES_FETCH_DETAILS = os.getenv("PLACES_FETCH_DETAILS", "true").lower() == "true"

REDIS_URL = os.getenv("REDIS_URL", "redis://redis:6379/4")

# Force top-10/15
DINING_LIMIT = int(os.getenv("DINING_LIMIT", "15"))
HTTP_TIMEOUT = float(os.getenv("HTTP_TIMEOUT", "12"))
RETRY_ATTEMPTS = int(os.getenv("RETRY_ATTEMPTS", "3"))
RETRY_BACKOFF_SEC = float(os.getenv("RETRY_BACKOFF_SEC", "0.6"))

# ----------------------------
# FastAPI + Logging
# ----------------------------
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("dining-service")

# Log configuration on startup
logger.info(f"Configuration loaded - REDIS_URL: {REDIS_URL}")
logger.info(f"Working directory: {os.getcwd()}")
logger.info(f"ROOT_PATH: {ROOT_PATH}, APP_PORT: {APP_PORT}")

# ----------------------------
# Redis
# ----------------------------
_redis: Optional[redis_async.Redis] = None
_redis_connection_attempted: bool = False
_redis_available: bool = False

async def _get_redis() -> Optional[redis_async.Redis]:
    global _redis, _redis_available, _redis_connection_attempted
    
    if not REDIS_URL:
        logger.info("REDIS_URL not configured. Service will run without caching.")
        return None
    
    # If connection already failed, don't retry every time
    if _redis_connection_attempted and not _redis_available:
        return None
    
    if _redis is None and not _redis_connection_attempted:
        _redis_connection_attempted = True
        try:
            logger.info(f"Attempting to connect to Redis at: {REDIS_URL}")
            _redis = redis_async.from_url(REDIS_URL, decode_responses=True)
            # Test the connection
            await _redis.ping()
            _redis_available = True
            logger.info(f"✓ Redis connection successful: {REDIS_URL}")
        except Exception as e:
            logger.warning(f"✗ Redis connection failed: {type(e).__name__}: {e}")
            logger.warning("Service will continue without caching.")
            _redis_available = False
            _redis = None
    
    return _redis

@asynccontextmanager
async def lifespan(app: FastAPI):
    # startup
    logger.info("dining-service startup")
    
    # Try to initialize Redis connection
    global _redis_available
    try:
        await _get_redis()
    except Exception as e:
        logger.warning(f"Redis initialization error: {type(e).__name__}: {e}")
        logger.warning("Service will continue without caching.")
        _redis_available = False
    
    yield
    
    # shutdown
    logger.info("dining-service shutdown")
    global _redis
    if _redis:
        try:
            await _redis.aclose()  # Use aclose() instead of close()
            logger.info("Redis connection closed")
        except Exception as e:
            logger.warning(f"Error closing redis: {e}")
        finally:
            _redis = None
            _redis_available = False

app = FastAPI(title="dining-service", version="1.0.2", root_path=ROOT_PATH, lifespan=lifespan)

# ----------------------------
# Utilities
# ----------------------------
def _maps_url(place_id: str) -> str:
    return f"https://www.google.com/maps/place/?q=place_id:{place_id}"

def _directions_url(place_id: Optional[str], lat: Optional[float], lng: Optional[float]) -> str:
    """
    Prefer destination_place_id to be resilient to address/coord changes.
    Fall back to destination=lat,lng if no place_id is available.
    """
    if place_id:
        return f"https://www.google.com/maps/dir/?api=1&destination_place_id={place_id}"
    if lat is not None and lng is not None:
        return f"https://www.google.com/maps/dir/?api=1&destination={lat},{lng}"
    return ""

def _weekday_text_to_openhours(weekday_text: List[str]) -> OpenHours:
    mapping = {"monday": "Monday", "tuesday": "Tuesday", "wednesday": "Wednesday", "thursday": "Thursday",
               "friday": "Friday", "saturday": "Saturday", "sunday": "Sunday"}
    out: Dict[str, str] = {}
    for line in weekday_text:
        if ":" in line:
            day, hours = line.split(":", 1)
            out[day.strip()] = hours.strip()
    return OpenHours(**{mapping[k.lower()]: v for k, v in out.items() if k.lower() in mapping})

def _calculate_meal_recommendations(in_date, out_date) -> Dict[str, int]:
    """
    Calculate the appropriate number of restaurant recommendations per meal type
    based on the duration of stay.
    
    ✅ PHASE 2 UPDATE: Returns 3x more options to provide multiple choices per meal
    
    Logic (Updated for Multiple Options):
    - Each meal type returns 3 restaurants: 1 primary + 2 alternatives
    - Short stays (1 day): 9 total options (3 per meal × 3 meals)
    - Medium stays (2-3 days): 12-15 options per meal (3-5 days × 3 options)
    - Longer stays (4-7 days): 18-24 options per meal (6-8 days × 3 options)
    - Extended stays (8+ days): 24-30 options per meal (8-10 days × 3 options)
    
    Rationale:
    - Users get primary recommendation + 2 alternatives
    - Accounts for dietary restrictions, preferences, location
    - Transport service can optimize based on route
    - Users aren't overwhelmed (system selects best 3 per meal)
    """
    try:
        duration_days = (out_date - in_date).days
    except Exception:
        # Fallback if dates are invalid
        duration_days = 1
        logger.warning(f"Could not calculate duration between {in_date} and {out_date}, defaulting to 1 day")
    
    # Ensure minimum 1 day
    duration_days = max(1, duration_days)
    
    # Calculate base recommendations (per meal slot, not total options)
    if duration_days == 1:
        # 1 day: 3 options per meal (was 3)
        per_meal_slot = 3
    elif duration_days <= 3:
        # 2-3 days: 5 options per meal slot (was 5)
        per_meal_slot = 5
    elif duration_days <= 7:
        # 4-7 days: 6-8 options per meal slot (was 6-8)
        per_meal_slot = min(8, 4 + duration_days)
    else:
        # 8+ days: 8-10 options per meal slot (was 8-10)
        per_meal_slot = min(10, 8 + (duration_days - 7) // 3)
    
    # ✅ PHASE 2: Multiply by 3 to provide multiple options (primary + 2 alternatives)
    per_meal_with_alternatives = per_meal_slot * 3
    
    logger.info(f"📊 Duration: {duration_days} days → Recommending {per_meal_with_alternatives} restaurants per meal type (3 options × {per_meal_slot} meal slots)")
    
    return {
        "breakfast": per_meal_with_alternatives,
        "lunch": per_meal_with_alternatives,
        "dinner": per_meal_with_alternatives,
        "total": per_meal_with_alternatives * 3  # Total unique restaurants to fetch
    }

# ----------------------------
# Google Places v1 (refactored)
# ----------------------------
async def _text_search_city(client: httpx.AsyncClient, city: str, keyword: Optional[str], limit: int) -> List[Dict[str, Any]]:
    if not GOOGLE_PLACES_API_KEY:
        return []

    query = f"restaurants in {city}"
    if keyword:
        query += f" {keyword}"

    headers = {
        "X-Goog-Api-Key": GOOGLE_PLACES_API_KEY,
        "X-Goog-FieldMask": "places.id,places.displayName,places.location,places.rating,places.userRatingCount,places.types,places.photos,nextPageToken",  # ✅ Added photos + userRatingCount
    }

    out_places: List[Dict[str, Any]] = []
    next_token: Optional[str] = None

    while len(out_places) < limit:
        body = {"textQuery": query, "languageCode": PLACES_LANGUAGE}
        if next_token:
            body["pageToken"] = next_token

        r = await client.post(GOOGLE_PLACES_SEARCH_URL, headers=headers, json=body, timeout=HTTP_TIMEOUT)
        
        if r.status_code != 200:
            error_body = r.text
            logger.error(f"Google Places API error: {r.status_code} - {error_body}")
            if r.status_code == 403:
                logger.error("403 Forbidden: Check if 'Places API (New)' is enabled in Google Cloud Console and billing is set up")
            r.raise_for_status()
        
        data = r.json() or {}

        results = data.get("places", []) or []
        out_places.extend(results)
        next_token = data.get("nextPageToken")

        if not next_token or not results:
            break

        await asyncio.sleep(1.2)

    # ✅ Helper function to build photo URLs
    def build_photo_urls(photos: List[Dict[str, Any]], max_photos: int = 3) -> List[str]:
        """Build photo URLs from Google Places API v1 photo objects."""
        if not photos or not GOOGLE_PLACES_API_KEY:
            return []
        
        urls = []
        for photo in photos[:max_photos]:
            if not isinstance(photo, dict):
                continue
            
            photo_name = photo.get("name")
            if not photo_name:
                continue
            
            # Build media URL with reasonable size constraints
            url = f"https://places.googleapis.com/v1/{photo_name}/media?maxHeightPx=800&maxWidthPx=800&key={GOOGLE_PLACES_API_KEY}"
            urls.append(url)
        
        return urls

    adapted = []
    MIN_REVIEW_COUNT = 10  # ✅ Minimum reviews required
    for p in out_places[: max(limit, 25)]:  # fetch a little extra before ranking/dedupe
        # ✅ FIX: Filter out places with fewer than MIN_REVIEW_COUNT reviews
        user_rating_count = p.get("userRatingCount", 0) or 0
        if user_rating_count < MIN_REVIEW_COUNT:
            disp_skip = p.get("displayName") or {}
            logger.info(f"Filtered out dining '{disp_skip.get('text', 'Unknown')}' - only {user_rating_count} reviews (min: {MIN_REVIEW_COUNT})")
            continue

        disp = p.get("displayName") or {}
        loc = p.get("location") or {}
        photos = p.get("photos") or []
        image_urls = build_photo_urls(photos, max_photos=3)  # ✅ Extract photo URLs
        
        adapted.append({
            "place_id": p.get("id"),
            "name": disp.get("text"),
            "geometry": {"location": {"lat": loc.get("latitude"), "lng": loc.get("longitude")}},
            "rating": p.get("rating"),
            "types": p.get("types") or [],
            "images": image_urls,  # ✅ Add images to result
        })
    return adapted

async def _place_details(client: httpx.AsyncClient, place_id: str) -> Dict[str, Any]:
    if not place_id:
        return {}

    field_mask = (
        "id,formattedAddress,internationalPhoneNumber,websiteUri,"
        "editorialSummary.overview,regularOpeningHours.weekdayDescriptions"
    )

    headers = {
        "X-Goog-Api-Key": GOOGLE_PLACES_API_KEY,
        "X-Goog-FieldMask": field_mask,
    }

    url = f"{GOOGLE_PLACES_DETAILS_URL}/{place_id}"
    r = await client.get(url, headers=headers, timeout=HTTP_TIMEOUT)
    
    if r.status_code != 200:
        error_body = r.text
        logger.error(f"Google Places Details API error: {r.status_code} - {error_body}")
        if r.status_code == 403:
            logger.error("403 Forbidden: Check if 'Places API (New)' is enabled in Google Cloud Console and billing is set up")
        r.raise_for_status()
    
    data = r.json() or {}

    weekday_text = ((data.get("regularOpeningHours") or {}).get("weekdayDescriptions")) or []

    return {
        "formatted_address": data.get("formattedAddress"),
        "international_phone_number": data.get("internationalPhoneNumber"),
        "website": data.get("websiteUri"),
        "opening_hours": {"weekday_text": weekday_text} if weekday_text else None,
        "editorial_summary": {"overview": (data.get("editorialSummary") or {}).get("overview")},
    }

# ----------------------------
# Endpoints
# ----------------------------
@app.get("/health")
async def health():
    return {"status": "ok"}

async def _process_city(
    client: httpx.AsyncClient,
    seg: LocationSegmentRestaurant,
    keyword: Optional[str],
    user_preferences: Optional[UserPreferencesRestaurant]
) -> CityRestaurantResult:
    """
    Process a single city's restaurant recommendations.
    This function is designed to be called in parallel for multiple cities.
    """
    # Calculate meal recommendations based on stay duration
    meal_config = _calculate_meal_recommendations(seg.in_date, seg.out_date)
    total_needed = meal_config["total"]
    
    # Check cache first
    cache_key = None
    rc = await _get_redis()
    if rc:
        try:
            cache_key = "dining:" + seg.city.lower() + ":" + json.dumps(
                (user_preferences.model_dump() if user_preferences else {}),
                sort_keys=True
            ) + f":{seg.in_date}:{seg.out_date}"
            cached = await rc.get(cache_key)
            if cached:
                logger.info(f"Cache hit for {seg.city}")
                return CityRestaurantResult(**json.loads(cached))
        except Exception as e:
            logger.warning(f"Cache read error for {seg.city}: {e}")

    # Fetch more raw results than needed for filtering/ranking
    raw = await _text_search_city(client, seg.city, keyword, total_needed * 2)

    # Fetch details in parallel if enabled
    details_map: Dict[str, Dict[str, Any]] = {}
    if PLACES_FETCH_DETAILS and raw:
        batch: List[str] = []
        for i, r in enumerate(raw):
            pid = r.get("place_id")
            if not pid:
                continue
            batch.append(pid)
            if len(batch) == 8 or i == len(raw) - 1:
                results = await asyncio.gather(*[_place_details(client, b) for b in batch], return_exceptions=True)
                for pid_, det in zip(batch, results):
                    if not isinstance(det, Exception):
                        details_map[pid_] = det
                batch = []

    # Process and normalize results
    items: List[Tuple[Dict[str, Any], float]] = []
    for r in raw:
        loc = (r.get("geometry") or {}).get("location") or {}
        lat, lng = loc.get("lat"), loc.get("lng")
        if lat is None or lng is None:
            continue

        det = details_map.get(r.get("place_id"), {}) if PLACES_FETCH_DETAILS else {}
        addr = det.get("formatted_address") or r.get("formatted_address") or r.get("vicinity") or ""
        phone = det.get("international_phone_number")
        website = det.get("website")
        weekday_text = (det.get("opening_hours") or {}).get("weekday_text") or []
        open_hours = _weekday_text_to_openhours(weekday_text) if weekday_text else None
        rating = float(r.get("rating") or 0.0)
        types = r.get("types") or []
        price = "$$"
        pid = r.get("place_id") or ""
        images = r.get("images") or []  # ✅ Extract images from adapted results

        norm = {
            "name": r.get("name", ""),
            "type": " ".join(types[:2]) if types else "restaurant",
            "rating": rating,
            "price": price,
            "address": addr,
            "location_latitude": lat,
            "location_longitude": lng,
            "phone_number": phone,
            "business_url": website,
            "Maps_url": _maps_url(pid),
            "directions_url": _directions_url(pid, lat, lng),
            "open_hours": open_hours.model_dump() if open_hours else None,
            "description": (det.get("editorial_summary") or {}).get("overview"),
            "details": None,
            "images": images,  # ✅ Add images to normalized result
        }
        items.append((norm, rating))

    # Sort and deduplicate
    items.sort(key=lambda x: (-x[0]["rating"], x[0]["name"] or ""))
    seen = set()
    top_norm: List[Dict[str, Any]] = []
    for norm, _ in items:
        key = norm.get("Maps_url") or (norm.get("name"), norm.get("location_latitude"),
                                       norm.get("location_longitude"))
        if key in seen:
            continue
        seen.add(key)
        top_norm.append(norm)
        if len(top_norm) == total_needed:
            break

    top_norm = top_norm[:total_needed]

    # Split restaurants by meal type based on establishment types
    b_list: List[RestaurantDetails] = []
    l_list: List[RestaurantDetails] = []
    d_list: List[RestaurantDetails] = []

    for norm in top_norm:
        types = norm.get("type", "").lower()
        rest = RestaurantDetails(**norm)
        
        # Breakfast: cafes, bakeries, breakfast spots
        if any(word in types for word in ["cafe", "bakery", "breakfast", "brunch", "coffee"]):
            b_list.append(rest)
        
        # Lunch: all restaurants + casual dining (most versatile meal)
        l_list.append(rest)
        
        # Dinner: restaurants (exclude cafes/fast food for evening dining)
        if not any(word in types for word in ["cafe", "fast_food", "bakery", "coffee"]):
            d_list.append(rest)

    # Ensure minimum results per meal (fallback to all restaurants if insufficient)
    min_per_meal = min(3, meal_config["breakfast"])
    if len(b_list) < min_per_meal:
        b_list = [RestaurantDetails(**n) for n in top_norm[:meal_config["breakfast"]]]
    if len(d_list) < min_per_meal:
        d_list = [RestaurantDetails(**n) for n in top_norm[:meal_config["dinner"]]]

    # Limit to calculated amounts based on stay duration
    b_list = b_list[:meal_config["breakfast"]]
    l_list = l_list[:meal_config["lunch"]]
    d_list = d_list[:meal_config["dinner"]]

    city_result = CityRestaurantResult(
        city=seg.city,
        recommendations=MealRecommendations(
            breakfast=b_list, lunch=l_list, dinner=d_list
        )
    )
    
    logger.info(
        f"City: {seg.city}, Duration: {(seg.out_date - seg.in_date).days} days, "
        f"Restaurants: {len(b_list)} breakfast, {len(l_list)} lunch, {len(d_list)} dinner"
    )

    # Cache the result
    if rc and cache_key:
        try:
            await rc.set(cache_key, json.dumps(city_result.model_dump()), ex=1800)
        except Exception as e:
            logger.warning(f"Cache write error for {seg.city}: {e}")

    return city_result

@app.post("/suggest", response_model=RestaurantSearchResponse)
async def suggest(req: RestaurantSearchRequest):
    if not GOOGLE_PLACES_API_KEY:
        raise HTTPException(500, "GOOGLE_PLACES_API_KEY not configured")

    def _build_keyword(prefs: Optional[UserPreferencesRestaurant]) -> Optional[str]:
        if not prefs:
            return None
        bits: List[str] = []
        if prefs.diet:
            bits.extend(prefs.diet)
        if prefs.cuisine:
            bits.extend(prefs.cuisine)
        if prefs.extra_preferences:
            for v in prefs.extra_preferences.values():
                if isinstance(v, str):
                    bits.append(v)
                elif isinstance(v, list):
                    bits.extend([str(x) for x in v])
        return " ".join(bits).strip() or None

    keyword = _build_keyword(req.user_preferences)
    
    logger.info(f"Processing {len(req.locations)} cities in PARALLEL")
    
    # Process all cities in parallel
    async with httpx.AsyncClient() as client:
        tasks = [
            _process_city(client, seg, keyword, req.user_preferences)
            for seg in req.locations
        ]
        
        # Execute all city processing tasks in parallel
        results = await asyncio.gather(*tasks, return_exceptions=True)
        
        # Handle results and exceptions
        out: List[CityRestaurantResult] = []
        for i, result in enumerate(results):
            if isinstance(result, Exception):
                city_name = req.locations[i].city
                logger.error(f"Error processing {city_name}: {result}")
                # Skip failed cities or return partial results
                continue
            out.append(result)

    # Log response summary
    response = RestaurantSearchResponse(restaurants=out)
    total_restaurants = sum(
        len(city.recommendations.breakfast) + 
        len(city.recommendations.lunch) + 
        len(city.recommendations.dinner) 
        for city in out
    )
    logger.info(f"Returning {len(out)} city results with {total_restaurants} total restaurant recommendations")

    return response

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=APP_PORT)
