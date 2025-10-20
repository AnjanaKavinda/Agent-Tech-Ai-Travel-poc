# dining-service/main.py
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Any, Tuple
from datetime import date
import os, math, json, logging, asyncio
import httpx
from redis import asyncio as redis_async  # ✅ Python 3.11 safe

try:
    from shared.utils.logging import setup_logging
    setup_logging()
except Exception:
    logging.basicConfig(level=logging.INFO)

logger = logging.getLogger("dining-service")

# IMPORTANT: if you access through /dining/* via nginx, root_path is required for Swagger to work behind the subpath
app = FastAPI(title="dining-service", version="1.0.0", root_path=os.getenv("ROOT_PATH", "/dining"))

GOOGLE_PLACES_API_KEY = os.getenv("GOOGLE_PLACES_API_KEY", "")
PLACES_LANGUAGE = os.getenv("PLACES_LANGUAGE", "en")
PLACES_REGION = os.getenv("PLACES_REGION", "US")
PLACES_FETCH_DETAILS = os.getenv("PLACES_FETCH_DETAILS", "true").lower() == "true"

REDIS_URL = os.getenv("REDIS_URL", "redis://redis:6379/4")
DINING_LIMIT = int(os.getenv("DINING_LIMIT", "12"))
HTTP_TIMEOUT = float(os.getenv("HTTP_TIMEOUT", "12"))
RETRY_ATTEMPTS = int(os.getenv("RETRY_ATTEMPTS", "3"))
RETRY_BACKOFF_SEC = float(os.getenv("RETRY_BACKOFF_SEC", "0.6"))
CACHE_TTL_SEC = int(os.getenv("CACHE_TTL_SEC", "1800"))

if not GOOGLE_PLACES_API_KEY:
    logger.warning("GOOGLE_PLACES_API_KEY not set — /suggest will error until provided")

# ===== Models =====
class ProximityDetail(BaseModel):
    latitude: float
    longitude: float
    location_name: Optional[str] = None

class LocationSegmentRestaurant(BaseModel):
    city: str
    in_date: date
    out_date: date
    proximity: Optional[List[ProximityDetail]] = None

class UserPreferencesRestaurant(BaseModel):
    diet: Optional[List[str]] = None
    cuisine: Optional[List[str]] = None
    extra_preferences: Optional[Dict[str, Any]] = None

class OpenHours(BaseModel):
    Monday: Optional[str] = None
    Tuesday: Optional[str] = None
    Wednesday: Optional[str] = None
    Thursday: Optional[str] = None
    Friday: Optional[str] = None
    Saturday: Optional[str] = None
    Sunday: Optional[str] = None

class RestaurantDetailsExtra(BaseModel):
    amenities: Optional[List[str]] = None
    promotions: Optional[List[str]] = None
    reservations_recommended: Optional[bool] = None
    dress_code: Optional[str] = None
    takeaway_available: Optional[bool] = None
    delivery_available: Optional[bool] = None
    wheelchair_accessible: Optional[bool] = None
    bar_on_site: Optional[bool] = None
    other_details: Optional[Dict[str, Any]] = None

class RestaurantDetails(BaseModel):
    name: str
    type: str
    rating: float
    price: str
    address: str
    location_latitude: float
    location_longitude: float
    phone_number: Optional[str] = None
    business_url: Optional[str] = None
    Maps_url: str
    open_hours: Optional[OpenHours] = None
    description: Optional[str] = None
    details: Optional[RestaurantDetailsExtra] = None

class MealRecommendations(BaseModel):
    breakfast: List[RestaurantDetails] = Field(default_factory=list)
    lunch: List[RestaurantDetails] = Field(default_factory=list)
    dinner: List[RestaurantDetails] = Field(default_factory=list)

class CityRestaurantResult(BaseModel):
    city: str
    recommendations: MealRecommendations

class RestaurantSearchRequest(BaseModel):
    locations: List[LocationSegmentRestaurant]
    user_preferences: Optional[UserPreferencesRestaurant] = None

class RestaurantSearchResponse(BaseModel):
    restaurants: List[CityRestaurantResult]

# ===== Helpers =====
def _haversine_m(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    R = 6371000.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dphi = p2 - p1
    dl = math.radians(lon2 - lon1)
    a = math.sin(dphi/2)**2 + math.cos(p1)*math.cos(p2)*math.sin(dl/2)**2
    return 2 * R * math.asin(math.sqrt(a))

def _maps_url(place_id: str) -> str:
    return f"https://www.google.com/maps/place/?q=place_id:{place_id}"

def _weekday_text_to_openhours(weekday_text: List[str]) -> OpenHours:
    mapping = {"monday":"Monday","tuesday":"Tuesday","wednesday":"Wednesday","thursday":"Thursday",
               "friday":"Friday","saturday":"Saturday","sunday":"Sunday"}
    out: Dict[str, str] = {}
    for line in weekday_text:
        if ":" in line:
            day, hours = line.split(":", 1)
            out[day.strip()] = hours.strip()
    return OpenHours(**{mapping[k.lower()]: v for k, v in out.items() if k.lower() in mapping})

def _meal_buckets(open_hours: Optional[OpenHours]) -> Tuple[bool, bool, bool]:
    if not open_hours:
        return True, True, True
    def has_any_window(text: Optional[str], _a: int, _b: int) -> bool:
        if not text: return False
        if text.lower() == "24 hours": return True
        if text.lower() == "closed": return False
        h = text.replace("–", "-").replace("—", "-")
        for token in h.split():
            if token.endswith("am") or token.endswith("pm") or ":" in token:
                return True
        return False
    mon = open_hours.Monday
    b = has_any_window(mon, 6, 11)
    l = has_any_window(mon, 11, 15)
    d = has_any_window(mon, 17, 23)
    if not (b or l or d):
        return True, True, True
    return b, l, d

def _build_keyword(prefs: Optional[UserPreferencesRestaurant]) -> Optional[str]:
    if not prefs: return None
    bits: List[str] = []
    if prefs.diet:    bits.extend(prefs.diet)
    if prefs.cuisine: bits.extend(prefs.cuisine)
    if prefs.extra_preferences:
        for v in prefs.extra_preferences.values():
            if isinstance(v, str): bits.append(v)
            elif isinstance(v, list): bits.extend([str(x) for x in v])
    return (" ".join(bits)).strip() or None

# ===== Google Places =====
TEXT_SEARCH_URL = "https://maps.googleapis.com/maps/api/place/textsearch/json"
DETAILS_URL     = "https://maps.googleapis.com/maps/api/place/details/json"

async def _http_get_json(client: httpx.AsyncClient, url: str, params: Dict[str, Any]) -> Dict[str, Any]:
    last_exc = None
    for i in range(1, RETRY_ATTEMPTS+1):
        try:
            r = await client.get(url, params=params, timeout=HTTP_TIMEOUT)
            r.raise_for_status()
            data = r.json()
            st = data.get("status")
            if st in ("OK", "ZERO_RESULTS"):
                return data
            if st in ("OVER_QUERY_LIMIT", "RESOURCE_EXHAUSTED"):
                await asyncio.sleep(RETRY_BACKOFF_SEC * i)
                continue
            if st in ("INVALID_REQUEST", "REQUEST_DENIED"):
                raise HTTPException(500, f"Google Places error: {st} - {data.get('error_message')}")
            return data
        except Exception as e:
            last_exc = e
            await asyncio.sleep(RETRY_BACKOFF_SEC * i)
    raise HTTPException(502, f"Upstream error: {last_exc}")

async def _text_search_city(client: httpx.AsyncClient, city: str, keyword: Optional[str], limit: int) -> List[Dict[str, Any]]:
    query = f"restaurant in {city}"
    if keyword: query = f"{query} {keyword}"
    params = {"query": query, "key": GOOGLE_PLACES_API_KEY, "language": PLACES_LANGUAGE, "region": PLACES_REGION}
    acc: List[Dict[str, Any]] = []
    pagetoken = None
    while len(acc) < limit:
        if pagetoken:
            params["pagetoken"] = pagetoken
            await asyncio.sleep(1.2)
        data = await _http_get_json(client, TEXT_SEARCH_URL, params)
        res = data.get("results", [])
        acc.extend(res)
        pagetoken = data.get("next_page_token")
        if not pagetoken or not res:
            break
    return acc[:limit]

async def _place_details(client: httpx.AsyncClient, place_id: str) -> Dict[str, Any]:
    params = {
        "place_id": place_id, "key": GOOGLE_PLACES_API_KEY, "language": PLACES_LANGUAGE,
        "fields": "formatted_address,international_phone_number,website,opening_hours,editorial_summary"
    }
    data = await _http_get_json(client, DETAILS_URL, params)
    return data.get("result") or {}

# ===== Redis (lazy) =====
_redis: Optional[redis_async.Redis] = None
async def _get_redis() -> Optional[redis_async.Redis]:
    global _redis
    if not REDIS_URL: return None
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

# ===== health =====
@app.get("/health")
async def health(): return {"status": "ok"}

# ===== suggest =====
@app.post("/suggest", response_model=RestaurantSearchResponse)
async def suggest(req: RestaurantSearchRequest):
    if not GOOGLE_PLACES_API_KEY:
        raise HTTPException(500, "GOOGLE_PLACES_API_KEY not configured")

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

            raw = await _text_search_city(client, seg.city, keyword, DINING_LIMIT * 2)
            details_map: Dict[str, Dict[str, Any]] = {}
            if PLACES_FETCH_DETAILS:
                batch: List[str] = []
                for i, r in enumerate(raw):
                    pid = r.get("place_id")
                    if not pid: continue
                    batch.append(pid)
                    if len(batch) == 8 or i == len(raw) - 1:
                        tasks = [_place_details(client, b) for b in batch]
                        results = await asyncio.gather(*tasks, return_exceptions=True)
                        for pid_, det in zip(batch, results):
                            if not isinstance(det, Exception):
                                details_map[pid_] = det
                        batch = []

            items: List[Tuple[Dict[str, Any], float]] = []
            for r in raw:
                loc = (r.get("geometry") or {}).get("location") or {}
                lat, lng = loc.get("lat"), loc.get("lng")
                if lat is None or lng is None: continue
                det = details_map.get(r.get("place_id"), {}) if PLACES_FETCH_DETAILS else {}
                addr = det.get("formatted_address") or r.get("formatted_address") or r.get("vicinity") or ""
                phone = det.get("international_phone_number")
                website = det.get("website")
                weekday_text = (det.get("opening_hours") or {}).get("weekday_text") or []
                open_hours = _weekday_text_to_openhours(weekday_text) if weekday_text else None
                rating = float(r.get("rating") or 0.0)
                price_level = r.get("price_level")
                price = "$" * int(price_level) if isinstance(price_level, int) and price_level > 0 else "$$"
                types = r.get("types") or []
                norm = {
                    "name": r.get("name",""),
                    "type": " ".join(types[:2]) if types else "restaurant",
                    "rating": rating,
                    "price": price,
                    "address": addr,
                    "location_latitude": lat,
                    "location_longitude": lng,
                    "phone_number": phone,
                    "business_url": website,
                    "Maps_url": _maps_url(r.get("place_id","")),
                    "open_hours": open_hours.model_dump() if open_hours else None,
                    "description": (det.get("editorial_summary") or {}).get("overview"),
                    "details": None,
                }
                min_d = 0.0
                if seg.proximity:
                    ds = [_haversine_m(lat, lng, p.latitude, p.longitude) for p in seg.proximity]
                    if ds: min_d = min(ds)
                items.append((norm, min_d))

            # rank
            if seg.proximity:
                items.sort(key=lambda x: (x[1], -x[0]["rating"]))
            else:
                items.sort(key=lambda x: -x[0]["rating"])

            b_list: List[RestaurantDetails] = []
            l_list: List[RestaurantDetails] = []
            d_list: List[RestaurantDetails] = []

            for norm, _d in items:
                oh = OpenHours(**norm["open_hours"]) if norm.get("open_hours") else None
                b_ok, l_ok, d_ok = _meal_buckets(oh)
                rd = RestaurantDetails(**norm)
                if b_ok and len(b_list) < DINING_LIMIT: b_list.append(rd)
                if l_ok and len(l_list) < DINING_LIMIT: l_list.append(rd)
                if d_ok and len(d_list) < DINING_LIMIT: d_list.append(rd)
                if len(b_list) >= DINING_LIMIT and len(l_list) >= DINING_LIMIT and len(d_list) >= DINING_LIMIT:
                    break

            city_result = CityRestaurantResult(
                city=seg.city,
                recommendations=MealRecommendations(
                    breakfast=b_list, lunch=l_list, dinner=d_list
                )
            )

            if rc and cache_key:
                try:
                    await rc.set(cache_key, json.dumps(city_result.model_dump()), ex=CACHE_TTL_SEC)
                except Exception:
                    pass

            out.append(city_result)

    return RestaurantSearchResponse(restaurants=out)

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=int(os.getenv("PORT", "8000")), reload=False)
