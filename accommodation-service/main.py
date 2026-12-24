from __future__ import annotations
import os, time, json, asyncio, logging
from typing import Dict, Any, List, Optional
from datetime import date

import httpx
from fastapi import FastAPI, Header, HTTPException
from pydantic import BaseModel, Field

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("accommodation-service")

app = FastAPI(title="accommodation-service", version="1.0.0", root_path="/accommodation")

# Environment variables
GOOGLE_PLACES_API_KEY = os.getenv("GOOGLE_MAPS_API_KEY", "")
# Public address of the sightseeing-service photo endpoint
PHOTO_BASE_URL = os.getenv("PHOTO_BASE_URL", "http://localhost:8080/sightseeing/photos").rstrip("/")
REQUEST_TIMEOUT = float(os.getenv("REQUEST_TIMEOUT_SECS", "15"))
CACHE_TTL = int(os.getenv("CACHE_TTL_SEC", "300"))

# Google Places API v1 constants
TEXTSEARCH_URL = "https://places.googleapis.com/v1/places:searchText"
FIELD_MASK = (
    "places.id,"
    "places.displayName,"
    "places.formattedAddress,"
    "places.location,"
    "places.rating,"
    "places.userRatingCount,"
    "places.priceLevel,"
    "places.photos,"
    "places.types,"
    "places.nationalPhoneNumber,"
    "places.websiteUri,"
    "nextPageToken"
)

_cache: Dict[str, Dict[str, Any]] = {}

# Pydantic models
class AccommodationQuery(BaseModel):
    city: str = Field(..., description="City name for accommodation search")
    checkin_date: Optional[str] = Field(None, description="Check-in date (YYYY-MM-DD)")
    checkout_date: Optional[str] = Field(None, description="Check-out date (YYYY-MM-DD)")
    guests: int = Field(default=2, ge=1, description="Number of guests")
    price_range: Optional[str] = Field(None, description="Price range: $, $$, $$$, $$$$")
    stars_min: Optional[int] = Field(None, ge=1, le=5, description="Minimum star rating")
    limit: int = Field(default=5, ge=1, le=20, description="Maximum results to return")

class AccommodationOption(BaseModel):
    id: str
    name: str
    images: List[str] = Field(default_factory=list)
    rating: Optional[float] = None
    user_rating_count: Optional[int] = None
    price_level: Optional[str] = None  # "$", "$$", "$$$", "$$$$"
    address: Optional[str] = None
    coordinates: List[float] = Field(default_factory=list)  # [lat, lng]
    place_id: Optional[str] = None
    map_url: Optional[str] = None
    phone: Optional[str] = None
    website: Optional[str] = None
    types: List[str] = Field(default_factory=list)

class AccommodationResponse(BaseModel):
    city: str
    results: List[AccommodationOption]
    total_found: int


# Helper functions
def build_photo_urls(photos: List[Dict[str, Any]], max_photos: int = 3) -> List[str]:
    """Build links to the sightseeing-service photo endpoint, which keeps the API key private"""
    if not photos:
        return []
    
    urls = []
    for photo in photos[:max_photos]:
        photo_name = photo.get("name")
        if not photo_name:
            continue
        urls.append(f"{PHOTO_BASE_URL}/{photo_name}")
    
    return urls


def price_level_to_string(price_level: Optional[str]) -> Optional[str]:
    """Convert Google Places price level to $ symbols"""
    if not price_level:
        return None
    
    price_map = {
        "PRICE_LEVEL_FREE": "$",
        "PRICE_LEVEL_INEXPENSIVE": "$",
        "PRICE_LEVEL_MODERATE": "$$",
        "PRICE_LEVEL_EXPENSIVE": "$$$",
        "PRICE_LEVEL_VERY_EXPENSIVE": "$$$$"
    }
    return price_map.get(price_level, "$$")


async def search_google_places(query: str, api_key: str, limit: int = 10) -> List[Dict[str, Any]]:
    """Search Google Places API v1 for accommodations"""
    if not api_key:
        logger.error("GOOGLE_MAPS_API_KEY not configured")
        raise HTTPException(500, {"error": "missing_google_maps_api_key"})
    
    headers = {
        "Content-Type": "application/json",
        "X-Goog-Api-Key": api_key,
        "X-Goog-FieldMask": FIELD_MASK
    }
    
    payload = {
        "textQuery": query,
        "languageCode": "en",
        "maxResultCount": min(limit, 20)  # API limit is 20 per request
    }
    
    try:
        async with httpx.AsyncClient(timeout=REQUEST_TIMEOUT) as client:
            logger.info(f"Searching Google Places for: {query}")
            resp = await client.post(TEXTSEARCH_URL, json=payload, headers=headers)
            resp.raise_for_status()
            data = resp.json()
            
            places = data.get("places", []) or []
            logger.info(f"Google Places returned {len(places)} results")
            return places
            
    except httpx.HTTPStatusError as e:
        logger.error(f"Google Places API error: {e.response.status_code} - {e.response.text}")
        raise HTTPException(502, {"error": "google_places_api_error", "detail": str(e)})
    except Exception as e:
        logger.error(f"Unexpected error calling Google Places: {e}")
        raise HTTPException(500, {"error": "search_failed", "message": str(e)})


def normalize_accommodation(place: Dict[str, Any], api_key: str) -> AccommodationOption:
    """Normalize Google Places result to AccommodationOption"""
    place_id = place.get("id", "")
    
    # Extract display name
    display_name = place.get("displayName", {})
    name = display_name.get("text", "Unknown Hotel") if isinstance(display_name, dict) else str(display_name)
    
    # Extract location
    location = place.get("location", {})
    lat = location.get("latitude")
    lng = location.get("longitude")
    coordinates = [lat, lng] if (lat and lng) else []
    
    # Extract photos
    photos = place.get("photos", [])
    images = build_photo_urls(photos, max_photos=3)
    
    # Extract rating
    rating = place.get("rating")
    user_rating_count = place.get("userRatingCount")
    
    # Extract price level
    price_level = price_level_to_string(place.get("priceLevel"))
    
    # Extract address
    address = place.get("formattedAddress")
    
    # Build map URL
    map_url = None
    if place_id:
        map_url = f"https://www.google.com/maps/place/?q=place_id:{place_id}"
    
    # Extract contact info
    phone = place.get("nationalPhoneNumber")
    website = place.get("websiteUri")
    
    # Extract types
    types = place.get("types", [])
    
    return AccommodationOption(
        id=place_id,
        name=name,
        images=images,
        rating=rating,
        user_rating_count=user_rating_count,
        price_level=price_level,
        address=address,
        coordinates=coordinates,
        place_id=place_id,
        map_url=map_url,
        phone=phone,
        website=website,
        types=types
    )


# API Endpoints
@app.get("/health")
async def health():
    return {"status": "ok", "service": "accommodation-service", "version": "1.0.0"}


@app.post("/search", response_model=AccommodationResponse)
async def search_accommodations(
    query: AccommodationQuery,
    idempotency_key: Optional[str] = Header(default=None, alias="Idempotency-Key")
):
    """
    Search for accommodations using Google Places API.
    
    Example query:
    {
      "city": "Kandy",
      "checkin_date": "2026-04-15",
      "checkout_date": "2026-04-18",
      "guests": 2,
      "price_range": "$$",
      "limit": 5
    }
    """
    # Build cache key
    cache_key = idempotency_key or f"acc:{query.city}:{query.price_range}:{query.limit}"
    now = time.time()
    
    # Check cache
    if cache_key in _cache and now - _cache[cache_key]["ts"] < CACHE_TTL:
        logger.info(f"Cache HIT for accommodations in {query.city}")
        return AccommodationResponse(**_cache[cache_key]["data"])
    
    logger.info(f"Cache MISS for accommodations in {query.city}, calling Google Places API")
    
    # Build search query
    search_query = f"hotels in {query.city}"
    if query.price_range:
        price_terms = {
            "$": "budget",
            "$$": "mid-range",
            "$$$": "luxury",
            "$$$$": "premium luxury"
        }
        price_term = price_terms.get(query.price_range, "")
        if price_term:
            search_query = f"{price_term} {search_query}"
    
    if query.stars_min and query.stars_min >= 4:
        search_query = f"{query.stars_min}-star {search_query}"
    
    logger.info(f"Search query: {search_query}")
    
    # Search Google Places
    raw_results = await search_google_places(search_query, GOOGLE_PLACES_API_KEY, limit=query.limit * 2)
    
    # Normalize results
    accommodations = []
    for place in raw_results:
        try:
            acc = normalize_accommodation(place, GOOGLE_PLACES_API_KEY)
            
            # Filter by minimum rating if specified
            if query.stars_min and acc.rating:
                if acc.rating < query.stars_min:
                    continue
            
            accommodations.append(acc)
            
            if len(accommodations) >= query.limit:
                break
                
        except Exception as e:
            logger.warning(f"Failed to normalize accommodation: {e}")
            continue
    
    # Sort by rating (highest first)
    accommodations.sort(key=lambda x: (x.rating or 0, x.user_rating_count or 0), reverse=True)
    
    response = AccommodationResponse(
        city=query.city,
        results=accommodations[:query.limit],
        total_found=len(accommodations)
    )
    
    # Cache result
    _cache[cache_key] = {"ts": now, "data": response.model_dump()}
    
    logger.info(f"Returning {len(response.results)} accommodations for {query.city}")
    return response

