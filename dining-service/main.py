from __future__ import annotations
import os, json, asyncio, logging
from typing import List, Optional, Dict, Any, Tuple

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
app = FastAPI(title="dining-service", version="1.0.2", root_path=ROOT_PATH)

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
        "X-Goog-FieldMask": "places.id,places.displayName,places.location,places.rating,places.types,nextPageToken",
    }

    out_places: List[Dict[str, Any]] = []
    next_token: Optional[str] = None

    while len(out_places) < limit:
        body = {"textQuery": query, "languageCode": PLACES_LANGUAGE}
        if next_token:
            body["pageToken"] = next_token

        r = await client.post(GOOGLE_PLACES_SEARCH_URL, headers=headers, json=body, timeout=HTTP_TIMEOUT)
        r.raise_for_status()
        data = r.json() or {}

        results = data.get("places", []) or []
        out_places.extend(results)
        next_token = data.get("nextPageToken")

        if not next_token or not results:
            break

        await asyncio.sleep(1.2)

    adapted = []
    for p in out_places[: max(limit, 25)]:  # fetch a little extra before ranking/dedupe
        disp = p.get("displayName") or {}
        loc = p.get("location") or {}
        adapted.append({
            "place_id": p.get("id"),
            "name": disp.get("text"),
            "geometry": {"location": {"lat": loc.get("latitude"), "lng": loc.get("longitude")}},
            "rating": p.get("rating"),
            "types": p.get("types") or [],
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
# Redis
# ----------------------------
_redis: Optional[redis_async.Redis] = None

async def _get_redis() -> Optional[redis_async.Redis]:
    global _redis
    if not REDIS_URL:
        return None
    if _redis is None:
        _redis = redis_async.from_url(REDIS_URL, decode_responses=True)
        logger.info(f"Redis client ready: {REDIS_URL}")
    return _redis

@app.on_event("shutdown")
async def _shutdown():
    global _redis
    if _redis:
        try:
            _redis.close()
        finally:
            _redis = None

# ----------------------------
# Endpoints
# ----------------------------
@app.get("/health")
async def health():
    return {"status": "ok"}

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
    out: List[CityRestaurantResult] = []

    async with httpx.AsyncClient() as client:
        for seg in req.locations:
            cache_key = None
            rc = await _get_redis()
            if rc:
                try:
                    cache_key = "dining:" + seg.city.lower() + ":" + json.dumps(
                        (req.user_preferences.model_dump() if req.user_preferences else {}),
                        sort_keys=True
                    )
                    cached = await rc.get(cache_key)
                    if cached:
                        out.append(CityRestaurantResult(**json.loads(cached)))
                        continue
                except Exception:
                    pass

            # Fetch raw candidates
            raw = await _text_search_city(client, seg.city, keyword, DINING_LIMIT * 3)

            # Optional details (address, phone, hours, etc.)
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

            # Normalize + score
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
                price = "$$"  # Places v1 textSearch doesn’t provide price_level; default mid-range
                pid = r.get("place_id") or ""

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
                    "directions_url": _directions_url(pid, lat, lng),   # <-- NEW
                    "open_hours": open_hours.model_dump() if open_hours else None,
                    "description": (det.get("editorial_summary") or {}).get("overview"),
                    "details": None,
                }
                items.append((norm, rating))

            # ---- Rank (by rating desc, name tiebreaker), dedupe, TOP-N hard clamp ----
            items.sort(key=lambda x: (-x[0]["rating"], x[0]["name"] or ""))

            seen = set()
            top_norm: List[Dict[str, Any]] = []
            for norm, _ in items:
                # dedupe by Maps_url; fall back to name+coords
                key = norm.get("Maps_url") or (norm.get("name"), norm.get("location_latitude"),
                                               norm.get("location_longitude"))
                if key in seen:
                    continue
                seen.add(key)
                top_norm.append(norm)
                if len(top_norm) == DINING_LIMIT:  # ← ensures ONLY 15 are kept
                    break

            # final guard (not strictly necessary since we break at 15)
            top_norm = top_norm[:DINING_LIMIT]

            # Use the same top 15 for breakfast/lunch/dinner buckets
            b_list = [RestaurantDetails(**n) for n in top_norm]
            l_list = [RestaurantDetails(**n) for n in top_norm]
            d_list = [RestaurantDetails(**n) for n in top_norm]

            city_result = CityRestaurantResult(
                city=seg.city,
                recommendations=MealRecommendations(
                    breakfast=b_list, lunch=l_list, dinner=d_list
                )
            )

            if rc and cache_key:
                try:
                    await rc.set(cache_key, json.dumps(city_result.model_dump()), ex=1800)
                except Exception:
                    pass

            out.append(city_result)

    return RestaurantSearchResponse(restaurants=out)

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8003)
