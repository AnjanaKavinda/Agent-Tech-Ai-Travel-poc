from __future__ import annotations

import asyncio
import json
import math
from typing import Any, Dict, List, Optional, Tuple
from difflib import SequenceMatcher

import httpx
from pydantic import BaseModel, Field

# -----------------------------------------------------------------------------
# Google Places (v1) constants
# -----------------------------------------------------------------------------
TEXTSEARCH_URL = "https://places.googleapis.com/v1/places:searchText"

# Minimal, safe FieldMask for Text Search v1.
# NOTE:
# - Place fields are prefixed with "places."
# - Wrapper fields such as nextPageToken are not.
# ✅ ENHANCED: Added photos for image fetching
FIELD_MASK = (
    "places.id,"
    "places.displayName,"
    "places.location,"
    "places.rating,"
    "places.userRatingCount,"
    "places.types,"
    "places.photos,"
    "nextPageToken"
)

# Minimum number of user reviews required to include a place
MIN_USER_RATING_COUNT = 10

RESULTS_PER_PAGE = 20  # Google returns up to ~20 per page typically

# Transient statuses to retry (rate limits / server errors)
TRANSIENT_STATUS = {408, 429, 500, 502, 503, 504}


# -----------------------------------------------------------------------------
# Public models used by /search
# -----------------------------------------------------------------------------
class Item(BaseModel):
    id: Optional[str] = None
    title: str
    place_id: Optional[str] = None
    lat: Optional[float] = None
    lng: Optional[float] = None
    map_url: Optional[str] = None           # ✅ added
    directions_url: Optional[str] = None    # ✅ added
    images: List[str] = Field(default_factory=list)  # ✅ NEW: Photo URLs
    day: int = 1
    dwell_min: Optional[int] = None
    tags: List[str] = Field(default_factory=list)


# -----------------------------------------------------------------------------
# Errors
# -----------------------------------------------------------------------------
class PlacesAPIError(RuntimeError):
    """Raised when Google Places API returns an error (after retries)."""

    def __init__(self, status_code: int, detail: Any, *, message: str | None = None):
        msg = message or f"Google Places API error {status_code}"
        super().__init__(msg)
        self.status_code = status_code
        self.detail = detail


# -----------------------------------------------------------------------------
# JSON util
# -----------------------------------------------------------------------------
def stable_json(d: Dict[str, Any]) -> str:
    """JSON dumps with deterministic key ordering; falls back to str on failure."""
    try:
        return json.dumps(d, sort_keys=True, ensure_ascii=False)
    except Exception:
        return str(d)


# -----------------------------------------------------------------------------
# Low-level Text Search call with retries/backoff + required FieldMask
# -----------------------------------------------------------------------------
async def places_text_search(
    api_key: str,
    text_query: str,
    timeout_secs: float,
    *,
    page_token: str | None = None,
    field_mask: str = FIELD_MASK,
    max_retries: int = 3,
    base_backoff: float = 0.5,
) -> Dict[str, Any]:
    """
    Call Places Text Search v1 with proper headers and FieldMask.
    Retries on transient errors (429/5xx).

    Raises:
        PlacesAPIError on non-success after retries, with .status_code and .detail
    """
    if not api_key:
        raise PlacesAPIError(401, {"error": "missing_api_key"}, message="GOOGLE_MAPS_API_KEY is empty")

    headers = {
        "Content-Type": "application/json",
        "X-Goog-Api-Key": api_key,
        "X-Goog-FieldMask": field_mask,
    }
    body: Dict[str, Any] = {"textQuery": text_query}
    if page_token:
        body["pageToken"] = page_token

    attempt = 0
    last_exc: Optional[Exception] = None

    while attempt <= max_retries:
        try:
            async with httpx.AsyncClient(timeout=timeout_secs) as cli:
                resp = await cli.post(TEXTSEARCH_URL, headers=headers, json=body)

            # Success
            if 200 <= resp.status_code < 300:
                return resp.json() if resp.content else {}

            # Error path
            # Try to parse Google's error payload for clarity
            try:
                detail = resp.json()
            except Exception:
                detail = {"text": resp.text}

            # Retry on transient errors
            if resp.status_code in TRANSIENT_STATUS and attempt < max_retries:
                sleep_for = base_backoff * (2 ** attempt)  # exponential backoff
                await asyncio.sleep(sleep_for)
                attempt += 1
                continue

            # Non-retryable (or retries exhausted)
            raise PlacesAPIError(resp.status_code, detail)

        except (httpx.ReadTimeout, httpx.ConnectTimeout, httpx.RemoteProtocolError) as e:
            last_exc = e
            if attempt < max_retries:
                sleep_for = base_backoff * (2 ** attempt)
                await asyncio.sleep(sleep_for)
                attempt += 1
                continue
            raise PlacesAPIError(504, {"error": str(e)}, message="Places request timed out") from e

        except httpx.HTTPError as e:
            # Other HTTP client errors (DNS, TLS, etc.)
            last_exc = e
            raise PlacesAPIError(502, {"error": str(e)}, message="Places HTTP client error") from e

    # Should not reach here; safety net
    raise PlacesAPIError(500, {"error": str(last_exc) if last_exc else "unknown"})


# -----------------------------------------------------------------------------
# “Fanout” Google search with pagination
# -----------------------------------------------------------------------------
async def google_search(
    city: str,
    limit: int,
    prefs: Dict[str, Any],
    api_key: str,
    timeout_secs: float,
    pagination_delay_s: float,
) -> List[Dict[str, Any]]:
    """
    Perform a multi-page Places Text Search to collect up to `limit` results.

    Query pattern: "tourist attractions in <city> [prefs]"
    """
    # Build human-friendly query
    kw: List[str] = []
    diet = prefs.get("diet")
    cuisine = prefs.get("cuisine")
    if isinstance(diet, list):
        kw += [str(x) for x in diet]
    if isinstance(cuisine, list):
        kw += [str(x) for x in cuisine]
    
    # ✅ FIX: Include user interests & considerations in the search query
    # This ensures the user's actual objectives (e.g. "festivals", "Esala Perahera") 
    # are reflected in the sightseeing search, not just diet/cuisine preferences.
    interests = prefs.get("interests")
    if isinstance(interests, list):
        kw += [str(x) for x in interests if x not in ("food", "dining")]
    user_preferences = prefs.get("user_preferences")
    if isinstance(user_preferences, list):
        kw += [str(x) for x in user_preferences]
    considerations = prefs.get("considerations")
    if isinstance(considerations, list):
        kw += [str(x) for x in considerations]

    query = ("tourist attractions in " + city + (" " + " ".join(kw) if kw else "")).strip()

    out: List[Dict[str, Any]] = []
    next_token: Optional[str] = None

    # Estimate how many pages we might need (guard against crazy limits)
    pages_needed = max(1, math.ceil(limit / RESULTS_PER_PAGE))
    pages_fetched = 0

    while len(out) < limit and pages_fetched < pages_needed:
        data = await places_text_search(
            api_key=api_key,
            text_query=query,
            timeout_secs=timeout_secs,
            page_token=next_token,
            field_mask=FIELD_MASK,  # keep payload lean; change to "*" for manual debugging only
        )

        places = data.get("places", []) or []
        out.extend(places)
        pages_fetched += 1

        next_token = data.get("nextPageToken")
        if not next_token or not places:
            break

        # Respect server pacing between paginated calls
        await asyncio.sleep(pagination_delay_s)

    return out[:limit]


# -----------------------------------------------------------------------------
# Photo URL builder
# -----------------------------------------------------------------------------
def build_photo_urls(photos: List[Dict[str, Any]], api_key: str, max_photos: int = 3) -> List[str]:
    """
    Build photo URLs from Google Places API v1 photo objects.
    
    Photos format from API:
    {
      "name": "places/ChIJ.../photos/xyz",
      "widthPx": 4032,
      "heightPx": 3024,
      "authorAttributions": [...]
    }
    
    We build URLs like:
    https://places.googleapis.com/v1/{photo.name}/media?maxHeightPx=400&maxWidthPx=400&key={api_key}
    """
    import logging
    logger = logging.getLogger("sightseeing-service")
    
    if not photos:
        logger.debug("No photos provided to build_photo_urls")
        return []
    if not api_key:
        logger.warning("No API key provided to build_photo_urls")
        return []
    
    logger.info(f"📸 Building photo URLs from {len(photos)} photos")
    
    urls = []
    for photo in photos[:max_photos]:
        if not isinstance(photo, dict):
            continue
        
        photo_name = photo.get("name")
        if not photo_name:
            logger.debug(f"Photo missing 'name' field: {photo.keys()}")
            continue
        
        # Build media URL with reasonable size constraints
        # maxHeightPx and maxWidthPx control the returned image size
        url = f"https://places.googleapis.com/v1/{photo_name}/media?maxHeightPx=800&maxWidthPx=800&key={api_key}"
        urls.append(url)
        logger.debug(f"Built photo URL: {url[:80]}...")
    
    logger.info(f"✅ Built {len(urls)} photo URLs")
    return urls


# -----------------------------------------------------------------------------
# Place Validation & Accuracy Scoring
# -----------------------------------------------------------------------------
def calculate_string_similarity(str1: str, str2: str) -> float:
    """
    Calculate similarity between two strings using SequenceMatcher.
    Returns value between 0 (no match) and 1 (perfect match).
    """
    if not str1 or not str2:
        return 0.0
    
    # Normalize: lowercase and strip
    s1 = str1.lower().strip()
    s2 = str2.lower().strip()
    
    return SequenceMatcher(None, s1, s2).ratio()


def calculate_distance_km(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    """
    Calculate distance between two lat/lng points using Haversine formula.
    Returns distance in kilometers.
    """
    # Earth radius in km
    R = 6371.0
    
    # Convert to radians
    lat1_rad = math.radians(lat1)
    lat2_rad = math.radians(lat2)
    dlat = math.radians(lat2 - lat1)
    dlng = math.radians(lng2 - lng1)
    
    # Haversine formula
    a = math.sin(dlat / 2)**2 + math.cos(lat1_rad) * math.cos(lat2_rad) * math.sin(dlng / 2)**2
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
    
    return R * c


def validate_place_accuracy(
    query: str,
    place_result: Dict[str, Any],
    expected_coords: Optional[Dict[str, float]] = None,  # {"lat": X, "lng": Y}
    city_name: Optional[str] = None
) -> float:
    """
    Validate if returned place matches the query intent.
    Returns confidence score 0.0-1.0
    
    Scoring:
    - Name similarity: 40%
    - Location proximity: 40% (if expected_coords provided)
    - Has photos: 10%
    - Has rating: 10%
    """
    import logging
    logger = logging.getLogger("sightseeing-service")
    
    confidence = 0.0
    
    # Extract place name
    display_name = place_result.get("displayName", {})
    if isinstance(display_name, dict):
        place_name = display_name.get("text", "")
    else:
        place_name = str(display_name)
    
    # Check 1: Name similarity (40%)
    name_similarity = calculate_string_similarity(query, place_name)
    confidence += name_similarity * 0.4
    logger.debug(f"Name similarity for '{query}' vs '{place_name}': {name_similarity:.2f}")
    
    # Check 2: Location proximity (40%)
    if expected_coords:
        location = place_result.get("location", {})
        place_lat = location.get("latitude")
        place_lng = location.get("longitude")
        
        if place_lat and place_lng:
            distance_km = calculate_distance_km(
                expected_coords["lat"], expected_coords["lng"],
                place_lat, place_lng
            )
            # Within 10km = high confidence, beyond 50km = low confidence
            proximity_score = max(0, 1 - (distance_km / 50.0))
            confidence += proximity_score * 0.4
            logger.debug(f"Location proximity: {distance_km:.1f}km away, score: {proximity_score:.2f}")
    
    # Check 3: Has photos (10%)
    has_photos = len(place_result.get("photos", [])) > 0
    if has_photos:
        confidence += 0.1
        logger.debug("Has photos: +0.1")
    
    # Check 4: Has rating (10%)
    has_rating = place_result.get("rating") is not None
    if has_rating:
        confidence += 0.1
        logger.debug(f"Has rating: {place_result.get('rating')}, +0.1")
    
    logger.info(f"✅ Validation confidence for '{place_name}': {confidence:.2f}")
    return confidence


def enhance_query_specificity(query: str, city: Optional[str] = None) -> str:
    """
    Enhance generic queries to be more specific for better Google Places results.
    
    Examples:
    - "Kandy Viewpoint" → "Kandy Viewpoint scenic overlook landmark"
    - "Temple" → "Temple religious site"
    """
    query_lower = query.lower()
    enhanced = query
    
    # Add specificity for viewpoints
    if "viewpoint" in query_lower and not any(x in query_lower for x in ["scenic", "overlook", "panoramic"]):
        enhanced = f"{query} scenic overlook landmark"
    
    # Add specificity for temples
    elif "temple" in query_lower and not any(x in query_lower for x in ["religious", "buddhist", "hindu"]):
        enhanced = f"{query} religious site"
    
    # Add specificity for gardens
    elif "garden" in query_lower and "botanic" not in query_lower:
        enhanced = f"{query} botanical park"
    
    # Add specificity for markets
    elif "market" in query_lower and not any(x in query_lower for x in ["local", "street", "traditional"]):
        enhanced = f"{query} local traditional market"
    
    # Add city context if not already present
    if city and city.lower() not in enhanced.lower():
        enhanced = f"{enhanced} in {city}"
    
    return enhanced


# -----------------------------------------------------------------------------
# Helpers for best place or coords resolution
# -----------------------------------------------------------------------------
def pick_best_place(places: List[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    """
    Choose the single 'best' place:
    1) highest userRatingCount
    2) if tie, highest rating
    """
    if not places:
        return None
    return sorted(
        places,
        key=lambda p: (p.get("userRatingCount", 0), p.get("rating", 0)),
        reverse=True,
    )[0]


async def resolve_text_to_coords(
    query: str,
    api_key: str,
    timeout_secs: float,
) -> Optional[Tuple[float, float]]:  # (lat, lng)
    """
    Resolve a free-text query ("Colosseum, Rome, Italy") to (lat, lng) via Places v1.
    Returns None if nothing suitable found or if coords missing.
    """
    data = await places_text_search(api_key, query, timeout_secs, field_mask=FIELD_MASK)
    best = pick_best_place(data.get("places", []) or [])
    if not best:
        return None
    loc = best.get("location") or {}
    lat = loc.get("latitude")
    lng = loc.get("longitude")
    if lat is None or lng is None:
        return None
    return float(lat), float(lng)


# -----------------------------------------------------------------------------
# Normalizer for /search items
# -----------------------------------------------------------------------------
def normalize_items(results: List[Dict[str, Any]], default_tag: str = "sightseeing", api_key: str = "") -> List[Item]:
    """
    Convert raw Places results to Item models used by /search.
    Includes map_url, directions_url, and photo URLs (if we have photos).
    """
    items: List[Item] = []
    for i, p in enumerate(results):
        # ✅ FIX: Filter out places with fewer than MIN_USER_RATING_COUNT reviews
        user_rating_count = p.get("userRatingCount", 0) or 0
        if user_rating_count < MIN_USER_RATING_COUNT:
            import logging
            _logger = logging.getLogger("sightseeing-service")
            disp_check = p.get("displayName") or {}
            _logger.info(
                f"Filtered out '{disp_check.get('text', 'Unknown')}' - only {user_rating_count} reviews (min: {MIN_USER_RATING_COUNT})"
            )
            continue

        pid = p.get("id")
        disp = p.get("displayName") or {}
        title = (disp.get("text") or "Sight").strip()

        loc = p.get("location") or {}
        lat = loc.get("latitude")
        lng = loc.get("longitude")

        rating = p.get("rating")
        types = p.get("types") or []
        tags = [default_tag] + (types[:3] if isinstance(types, list) else [])
        if isinstance(rating, (int, float)):
            tags.append(f"rating:{rating}")

        # Build URLs
        map_url = f"https://www.google.com/maps/place/?q=place_id:{pid}" if pid else None
        directions_url = None
        if lat is not None and lng is not None:
            try:
                # Keep as floats to avoid scientific notation weirdness
                directions_url = f"https://www.google.com/maps/dir/?api=1&destination={float(lat)},{float(lng)}"
            except Exception:
                directions_url = None

        # ✅ Extract photo URLs
        photos = p.get("photos") or []
        image_urls = build_photo_urls(photos, api_key, max_photos=3)

        items.append(
            Item(
                id=pid or f"sight-{i}",
                title=title,
                place_id=pid,
                lat=float(lat) if lat is not None else None,
                lng=float(lng) if lng is not None else None,
                map_url=map_url,                     # ✅ include map_url
                directions_url=directions_url,       # ✅ include directions_url
                images=image_urls,                   # ✅ NEW: include photo URLs
                day=1,
                dwell_min=90,
                tags=tags,
            )
        )
    return items


# -----------------------------------------------------------------------------
# Summarizer (unchanged behavior – strips IDs/coords for UI)
# -----------------------------------------------------------------------------
def strip_ids_and_coordinates(data: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """
    Remove IDs and coordinates while preserving the hierarchy for lightweight UI displays.
    """
    cleaned: List[Dict[str, Any]] = []
    for country in data:
        c = {"name": country.get("name"), "regions": []}
        for region in country.get("regions", []):
            r = {"name": region.get("name"), "cities": []}
            for city in region.get("cities", []):
                ct = {"name": city.get("name"), "experiences": []}
                for exp in city.get("experiences", []):
                    ct["experiences"].append({"name": exp.get("name")})
                r["cities"].append(ct)
            c["regions"].append(r)
        cleaned.append(c)
    return cleaned


# -----------------------------------------------------------------------------
# Diff (unchanged behavior)
# -----------------------------------------------------------------------------
def diff_experiences_data(original: List[Dict[str, Any]], updated: List[Dict[str, Any]]) -> Dict[str, Any]:
    """
    Compare two hierarchical travel datasets and return structured differences.
    Detects additions/removals cascaded across country/region/city/experience levels.
    """
    def list_to_dict(lst):
        return {item["id"]: item["name"] for item in lst}

    results = {
        "new_countries_add": {},
        "countries_remove": {},
        "new_regions_add_by_country": {},
        "regions_remove_by_country": {},
        "new_cities_add_by_region": {},
        "cities_remove_by_region": {},
        "new_experiences_by_city": {},
        "remove_experiences_by_city": {},
    }

    orig_countries = {c["id"]: c for c in original}
    upd_countries = {c["id"]: c for c in updated}

    results["new_countries_add"] = list_to_dict([upd_countries[cid] for cid in upd_countries if cid not in orig_countries])
    results["countries_remove"] = list_to_dict([orig_countries[cid] for cid in orig_countries if cid not in upd_countries])

    for cid, upd_country in upd_countries.items():
        upd_regions = {r["id"]: r for r in upd_country.get("regions", [])}
        orig_regions = {r["id"]: r for r in orig_countries.get(cid, {}).get("regions", [])}

        added_regions = {rid: upd_regions[rid]["name"] for rid in upd_regions if rid not in orig_regions}
        removed_regions = {rid: orig_regions[rid]["name"] for rid in orig_regions if rid not in upd_regions}

        if added_regions:
            results["new_regions_add_by_country"][cid] = added_regions
        if removed_regions:
            results["regions_remove_by_country"][cid] = removed_regions

            # Cascade city/experience removals under removed regions
            for rid in removed_regions:
                orig_cities = {c["id"]: c for c in orig_regions[rid].get("cities", [])}
                if orig_cities:
                    results["cities_remove_by_region"][rid] = {city_id: c["name"] for city_id, c in orig_cities.items()}
                for city_id, city in orig_cities.items():
                    orig_exps = {e["id"]: e["name"] for e in city.get("experiences", [])}
                    if orig_exps:
                        results["remove_experiences_by_city"][city_id] = orig_exps

    # Surviving regions: compare cities and experiences
    for rid, upd_region in upd_regions.items():
        upd_cities = {c["id"]: c for c in upd_region.get("cities", [])}
        orig_cities = {c["id"]: c for c in orig_regions.get(rid, {}).get("cities", [])}

        added_cities = {cid2: upd_cities[cid2]["name"] for cid2 in upd_cities if cid2 not in orig_cities}
        removed_cities = {cid2: orig_cities[cid2]["name"] for cid2 in orig_cities if cid2 not in upd_cities}

        if added_cities:
            results["new_cities_add_by_region"][rid] = added_cities
        if removed_cities:
            results["cities_remove_by_region"][rid] = removed_cities
            for city_id in removed_cities:
                orig_exps = {e["id"]: e["name"] for e in orig_cities[city_id].get("experiences", [])}
                if orig_exps:
                    results["remove_experiences_by_city"][city_id] = orig_exps

    for city_id, upd_city in upd_cities.items():
        upd_exps = {e["id"]: e["name"] for e in upd_city.get("experiences", [])}
        orig_exps = {e["id"]: e["name"] for e in orig_cities.get(city_id, {}).get("experiences", [])}
        added_exps = {eid: upd_exps[eid] for eid in upd_exps if eid not in orig_exps}
        removed_exps = {eid: orig_exps[eid] for eid in orig_exps if eid not in upd_exps}

        if added_exps:
            results["new_experiences_by_city"][city_id] = added_exps
        if removed_exps:
            results["remove_experiences_by_city"][city_id] = removed_exps

    # Cascade when an entire country disappears
    for cid, orig_country in orig_countries.items():
        if cid not in upd_countries:
            orig_regions = {r["id"]: r for r in orig_country.get("regions", [])}
            if orig_regions:
                results["regions_remove_by_country"][cid] = {rid: r["name"] for rid, r in orig_regions.items()}

            for rid, region in orig_regions.items():
                orig_cities = {c["id"]: c for c in region.get("cities", [])}
                if orig_cities:
                    results["cities_remove_by_region"][rid] = {city_id: c["name"] for city_id, c in orig_cities.items()}
                for city_id, city in orig_cities.items():
                    orig_exps = {e["id"]: e["name"] for e in city.get("experiences", [])}
                    if orig_exps:
                        results["remove_experiences_by_city"][city_id] = orig_exps

    return results
