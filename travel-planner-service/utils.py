# utils.py - Travel Planner Service Utilities
"""
Utility functions for the travel-planner-service.

This module provides:
1. In-memory state management (for legacy endpoints)
2. HTTP helpers for calling microservices
3. Diff merging logic (for legacy state reconciliation)
4. Data processing helpers (URL parsing, deduplication, etc.)
"""

import aiohttp
import asyncio
import logging
from typing import Dict, Any, List, Optional, Iterable

# Setup logging
logger = logging.getLogger("travel-planner.utils")

# ==============================================================================
# In-memory user state (for legacy endpoint only)
# NOTE: This will be removed when /manage_day_wise_itinerary is fully deprecated
# ==============================================================================
user_states: Dict[str, Dict[str, Any]] = {}
user_locks: Dict[str, asyncio.Lock] = {}


def get_user_lock(user_id: str) -> asyncio.Lock:
    """
    Get or create a lock for user state synchronization.
    
    Args:
        user_id: Unique identifier for the user
        
    Returns:
        asyncio.Lock instance for the user
    """
    if user_id not in user_locks:
        user_locks[user_id] = asyncio.Lock()
        logger.debug(f"Created new lock for user_id: {user_id}")
    return user_locks[user_id]


async def save_user_state(user_id: str, key: str, value: Any):
    """
    Save user state safely with locking to prevent race conditions.
    
    Args:
        user_id: Unique identifier for the user
        key: State key to save
        value: State value to save
    """
    lock = get_user_lock(user_id)
    async with lock:
        if user_id not in user_states:
            user_states[user_id] = {}
        user_states[user_id][key] = value
        logger.debug(f"Saved state for user_id: {user_id}, key: {key}")


def get_user_state(user_id: str) -> Dict[str, Any]:
    """
    Retrieve user state.
    
    Args:
        user_id: Unique identifier for the user
        
    Returns:
        Dictionary containing user state, or empty dict if not found
    """
    return user_states.get(user_id, {})


async def create_fresh_state(user_id: str) -> Dict[str, Any]:
    """
    Create a new fresh state for the given user.
    
    Args:
        user_id: Unique identifier for the user
        
    Returns:
        Fresh state dictionary with default structure
    """
    lock = get_user_lock(user_id)
    async with lock:
        fresh_state = {
            "raw_experience_response": {},
            "raw_itinerary_response": {},
            "consolidated_updates_list": [],
            "ideal_route_object": {}
        }
        user_states[user_id] = fresh_state
        logger.info(f"Created fresh state for user_id: {user_id}")
        return fresh_state


# ==============================================================================
# HTTP Helper
# ==============================================================================
async def call_microservice(url: str, payload: dict) -> dict:
    """
    Call external microservice asynchronously.
    
    Args:
        url: Full URL of the microservice endpoint
        payload: JSON payload to send
        
    Returns:
        Response JSON as dictionary
        
    Raises:
        aiohttp.ClientError: If the request fails
    """
    async with aiohttp.ClientSession() as session:
        try:
            async with session.post(url, json=payload) as resp:
                logger.debug(f"Microservice response: {url} - Status: {resp.status}")
                resp.raise_for_status()
                return await resp.json()
        except aiohttp.ClientError as e:
            logger.error(f"Failed to call microservice at {url}: {e}")
            raise


# ==============================================================================
# Diff merging (for legacy endpoint)
# ==============================================================================
def merge_diff_results(results_list: List[Dict[str, Any]]) -> Dict[str, Any]:
    """
    Merge multiple diff_experiences_data outputs into a single combined result.
    
    Deduplicates entries so the same ID is not repeated across runs.
    
    Args:
        results_list: List of diff results to merge
        
    Returns:
        Merged diff result with deduplicated entries
    """
    merged = {
        "new_countries_add": {},
        "countries_remove": {},
        "new_regions_add_by_country": {},
        "regions_remove_by_country": {},
        "new_cities_add_by_region": {},
        "cities_remove_by_region": {},
        "new_experiences_by_city": {},
        "remove_experiences_by_city": {}
    }

    for result in results_list:
        for key, value in result.items():
            if key in ("new_countries_add", "countries_remove"):
                # Direct country-level changes
                for cid, cname in value.items():
                    merged[key][cid] = cname  # Overwrite if duplicate
            else:
                # Nested changes (regions, cities, experiences)
                for parent_id, subdict in value.items():
                    if parent_id not in merged[key]:
                        merged[key][parent_id] = {}
                    for child_id, child_name in subdict.items():
                        merged[key][parent_id][child_id] = child_name  # Overwrite if duplicate
    
    return merged


def build_truth_sets(data: List[Dict[str, Any]]) -> Dict[str, set]:
    """
    Build sets of IDs for quick lookup (truth source validation).
    
    Args:
        data: Hierarchical experience data (countries → regions → cities → experiences)
        
    Returns:
        Dictionary with sets of IDs for each level
    """
    truth_sets = {
        "countries": set(),
        "regions": set(),
        "cities": set(),
        "experiences": set()
    }

    for country in data:
        truth_sets["countries"].add(country["id"])
        for region in country.get("regions", []):
            truth_sets["regions"].add(region["id"])
            for city in region.get("cities", []):
                truth_sets["cities"].add(city["id"])
                for experience in city.get("experiences", []):
                    truth_sets["experiences"].add(experience["id"])
    
    return truth_sets


def clean_conflicts_with_truth(
    merged_diffs: Dict[str, Any], 
    updated_experiences_data: List[Dict[str, Any]]
) -> Dict[str, Any]:
    """
    Remove conflicting entries from merged diffs based on absolute truth data.
    
    Ensures that:
    - "add" operations only include items that exist in truth
    - "remove" operations only include items that don't exist in truth
    
    Args:
        merged_diffs: Merged diff results from merge_diff_results()
        updated_experiences_data: Current truth data (hierarchical experiences)
        
    Returns:
        Cleaned diff with conflicts resolved
    """
    truth_sets = build_truth_sets(updated_experiences_data)

    def filter_nested_add(nested_dict, valid_set):
        """Keep only items that exist in truth (for add operations)."""
        cleaned = {}
        for parent_id, children in nested_dict.items():
            valid_children = {cid: cname for cid, cname in children.items() if cid in valid_set}
            if valid_children:
                cleaned[parent_id] = valid_children
        return cleaned

    def filter_nested_remove(nested_dict, valid_set):
        """Keep only items that don't exist in truth (for remove operations)."""
        cleaned = {}
        for parent_id, children in nested_dict.items():
            invalid_children = {cid: cname for cid, cname in children.items() if cid not in valid_set}
            if invalid_children:
                cleaned[parent_id] = invalid_children
        return cleaned

    # Clean country-level operations
    merged_diffs["new_countries_add"] = {
        cid: cname for cid, cname in merged_diffs.get("new_countries_add", {}).items()
        if cid in truth_sets["countries"]
    }
    merged_diffs["countries_remove"] = {
        cid: cname for cid, cname in merged_diffs.get("countries_remove", {}).items()
        if cid not in truth_sets["countries"]
    }

    # Clean region-level operations
    merged_diffs["new_regions_add_by_country"] = filter_nested_add(
        merged_diffs.get("new_regions_add_by_country", {}), truth_sets["regions"]
    )
    merged_diffs["regions_remove_by_country"] = filter_nested_remove(
        merged_diffs.get("regions_remove_by_country", {}), truth_sets["regions"]
    )

    # Clean city-level operations
    merged_diffs["new_cities_add_by_region"] = filter_nested_add(
        merged_diffs.get("new_cities_add_by_region", {}), truth_sets["cities"]
    )
    merged_diffs["cities_remove_by_region"] = filter_nested_remove(
        merged_diffs.get("cities_remove_by_region", {}), truth_sets["cities"]
    )

    # Clean experience-level operations
    merged_diffs["new_experiences_by_city"] = filter_nested_add(
        merged_diffs.get("new_experiences_by_city", {}), truth_sets["experiences"]
    )
    merged_diffs["remove_experiences_by_city"] = filter_nested_remove(
        merged_diffs.get("remove_experiences_by_city", {}), truth_sets["experiences"]
    )

    return merged_diffs


# ==============================================================================
# Data processing helpers (used by main.py)
# ==============================================================================
def extract_place_id_from_maps_url(url: Optional[str]) -> Optional[str]:
    """
    Extract place_id from a Google Maps URL.
    
    Handles URLs like:
    - https://www.google.com/maps/place/?q=place_id:ChIJxxxxxxxxx
    - https://maps.google.com/?q=place_id:ChIJxxxxxxxxx&...
    
    Args:
        url: Google Maps URL string
        
    Returns:
        Extracted place_id or None if not found
    """
    if not url or "place_id:" not in url:
        return None
    try:
        return url.split("place_id:")[1].split("&")[0]
    except Exception:
        return None


def compact_dict(d: Dict[str, Any], drop_keys: Optional[Iterable[str]] = None) -> Dict[str, Any]:
    """
    Remove keys with None values and any keys listed in drop_keys.
    
    Used to ensure meta doesn't repeat top-level fields.
    
    Args:
        d: Dictionary to compact
        drop_keys: Optional set of keys to drop
        
    Returns:
        Compacted dictionary
    """
    drops = set(drop_keys or [])
    return {k: v for k, v in d.items() if v is not None and k not in drops}


def coords_of(src: Dict[str, Any]) -> Optional[tuple[float, float]]:
    """
    Extract lat/lng coordinates from a POI dictionary.
    
    Checks both top-level and meta.lat/meta.lng fields.
    
    Args:
        src: POI dictionary
        
    Returns:
        Tuple of (lat, lng) or None if not found
    """
    lat = src.get("lat")
    lng = src.get("lng")
    if isinstance(lat, (int, float)) and isinstance(lng, (int, float)):
        return float(lat), float(lng)
    
    # Fallback: check meta field
    m = src.get("meta") or {}
    lat = m.get("lat")
    lng = m.get("lng")
    if isinstance(lat, (int, float)) and isinstance(lng, (int, float)):
        return float(lat), float(lng)
    
    return None


def _has_coords(it: Dict[str, Any]) -> bool:
    """
    Check if item has valid coordinates.
    
    Args:
        it: POI dictionary
        
    Returns:
        True if item has both lat and lng as numbers
    """
    return isinstance(it.get("lat"), (int, float)) and isinstance(it.get("lng"), (int, float))


def better_item(a: Dict[str, Any], b: Dict[str, Any]) -> bool:
    """
    Return True if item 'a' is preferable to item 'b'.
    
    Preference order:
    1. Higher rating/score
    2. Has coordinates (vs doesn't have)
    3. Richer metadata
    
    Args:
        a: First POI dictionary
        b: Second POI dictionary
        
    Returns:
        True if 'a' is better than 'b'
    """
    # Compare ratings/scores
    ar = a.get("rating") or a.get("score") or 0.0
    br = b.get("rating") or b.get("score") or 0.0
    if ar != br:
        return ar > br
    
    # Compare coordinate presence
    ac = _has_coords(a)
    bc = _has_coords(b)
    if ac != bc:
        return ac and not bc
    
    # Fallback: prefer one with richer meta
    return len((a.get("meta") or {})) > len((b.get("meta") or {}))


def dedupe_and_sort_by_rating(items: Iterable[Dict[str, Any]]) -> list[Dict[str, Any]]:
    """
    Deduplicate items by ID/title and sort by rating descending.
    
    When duplicates are found (same ID), keeps the better item based on:
    1. Higher rating
    2. Has coordinates
    3. Richer metadata
    
    Args:
        items: Iterable of POI dictionaries
        
    Returns:
        Deduplicated list sorted by rating (highest first)
    """
    seen: Dict[str, Dict[str, Any]] = {}
    
    for it in items:
        # Use ID if available, fallback to normalized title
        key = (it.get("id") or it.get("title", "").strip().lower()) or ""
        if not key:
            continue
        
        prev = seen.get(key)
        if prev is None or better_item(it, prev):
            seen[key] = it
    
    # Sort by rating/score descending
    out = list(seen.values())
    out.sort(key=lambda x: (x.get("rating") or x.get("score") or 0.0), reverse=True)
    return out


# ==============================================================================
# Route Optimization Utilities
# ==============================================================================
from math import radians, cos, sin, asin, sqrt


def haversine_distance(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """
    Calculate great-circle distance between two points on Earth using Haversine formula.
    
    Args:
        lat1: Latitude of first point in decimal degrees
        lon1: Longitude of first point in decimal degrees
        lat2: Latitude of second point in decimal degrees
        lon2: Longitude of second point in decimal degrees
        
    Returns:
        Distance in kilometers
    """
    R = 6371  # Earth radius in kilometers
    
    # Convert to radians
    lat1, lon1, lat2, lon2 = map(radians, [lat1, lon1, lat2, lon2])
    
    # Haversine formula
    dlat = lat2 - lat1
    dlon = lon2 - lon1
    a = sin(dlat/2)**2 + cos(lat1) * cos(lat2) * sin(dlon/2)**2
    c = 2 * asin(sqrt(a))
    
    return R * c


def optimize_city_sequence(
    cities: List[Dict[str, Any]],
    start_city: Optional[str] = None
) -> List[Dict[str, Any]]:
    """
    Optimize the sequence of cities to minimize total travel distance.
    Uses nearest-neighbor algorithm for route optimization.
    
    Args:
        cities: List of city dictionaries, each with:
            - name: City name
            - latitude: Latitude coordinate
            - longitude: Longitude coordinate
        start_city: Optional fixed starting city name
        
    Returns:
        List of cities in optimized order to minimize backtracking
        
    Example:
        >>> cities = [
        ...     {"name": "Paris", "latitude": 48.8566, "longitude": 2.3522},
        ...     {"name": "Rome", "latitude": 41.9028, "longitude": 12.4964},
        ...     {"name": "London", "latitude": 51.5074, "longitude": -0.1278}
        ... ]
        >>> optimized = optimize_city_sequence(cities, start_city="Paris")
        >>> [c["name"] for c in optimized]
        ['Paris', 'London', 'Rome']  # Logical geographic order
    """
    if len(cities) <= 2:
        logger.debug(f"No optimization needed for {len(cities)} cities")
        return cities
    
    remaining = cities.copy()
    route = []
    
    # Start with specified city or first city
    if start_city:
        current = next((c for c in remaining if c.get('name') == start_city), None)
        if not current:
            logger.warning(f"Start city '{start_city}' not found, using first city")
            current = remaining[0]
    else:
        current = remaining[0]
    
    route.append(current)
    remaining.remove(current)
    
    # Nearest-neighbor algorithm
    while remaining:
        # Find nearest city to current location
        nearest = None
        min_distance = float('inf')
        
        for city in remaining:
            distance = haversine_distance(
                current.get('latitude', 0), current.get('longitude', 0),
                city.get('latitude', 0), city.get('longitude', 0)
            )
            if distance < min_distance:
                min_distance = distance
                nearest = city
        
        if nearest:
            route.append(nearest)
            remaining.remove(nearest)
            current = nearest
            logger.debug(f"Next city: {current.get('name')}, distance: {min_distance:.1f} km")
    
    # Log optimization results
    original_distance = calculate_total_route_distance(cities)
    optimized_distance = calculate_total_route_distance(route)
    savings = ((original_distance - optimized_distance) / original_distance * 100) if original_distance > 0 else 0
    
    logger.info(
        f"Route optimized: {len(cities)} cities, "
        f"original: {original_distance:.1f} km, "
        f"optimized: {optimized_distance:.1f} km, "
        f"saved: {savings:.1f}%"
    )
    
    return route


def calculate_total_route_distance(cities: List[Dict[str, Any]]) -> float:
    """
    Calculate total distance of a route through multiple cities.
    
    Args:
        cities: Ordered list of cities with latitude/longitude
        
    Returns:
        Total distance in kilometers
    """
    if len(cities) < 2:
        return 0.0
    
    total = 0.0
    for i in range(len(cities) - 1):
        city1 = cities[i]
        city2 = cities[i + 1]
        distance = haversine_distance(
            city1.get('latitude', 0), city1.get('longitude', 0),
            city2.get('latitude', 0), city2.get('longitude', 0)
        )
        total += distance
    
    return total


def optimize_attractions_by_quality_and_time(
    attractions: List[Dict[str, Any]],
    duration_days: int,
    user_preferences: Optional[Dict[str, Any]] = None
) -> List[Dict[str, Any]]:
    """
    Optimize attraction selection based on quality (rating) and available time.
    
    Strategy:
    - Short trips (1-2 days): Only must-see, highest-rated attractions (4.5+)
    - Medium trips (3-5 days): High quality with some variety (4.2+)
    - Long trips (6+ days): Include more options for exploration (4.0+)
    
    Args:
        attractions: List of attraction dictionaries with rating field
        duration_days: Number of days staying in the city
        user_preferences: Optional user interests/preferences
        
    Returns:
        Filtered and sorted list optimized for the trip duration
    """
    # Determine quality threshold and max count based on duration
    if duration_days <= 2:
        min_rating = 4.5  # Only the best for short trips
        max_count = 5
        logger.debug(f"Short trip ({duration_days}d): selecting top {max_count} attractions rated {min_rating}+")
    elif duration_days <= 5:
        min_rating = 4.2  # High quality with some variety
        max_count = 12
        logger.debug(f"Medium trip ({duration_days}d): selecting {max_count} attractions rated {min_rating}+")
    else:
        min_rating = 4.0  # Include more options for long stays
        max_count = 20
        logger.debug(f"Long trip ({duration_days}d): selecting {max_count} attractions rated {min_rating}+")
    
    # Filter by minimum rating
    filtered = [a for a in attractions if (a.get('rating') or 0) >= min_rating]
    
    # Apply user preferences boost if provided
    if user_preferences and user_preferences.get('interests'):
        interests = set(user_preferences.get('interests', []))
        logger.debug(f"Applying preference boost for interests: {interests}")
        
        for attraction in filtered:
            types = set(attraction.get('types', []))
            base_rating = attraction.get('rating', 0)
            
            # Boost score for matching preferences
            if interests & types:
                attraction['_boosted_score'] = base_rating * 1.25
                logger.debug(f"Boosted '{attraction.get('name')}': {base_rating} → {attraction['_boosted_score']:.2f}")
            else:
                attraction['_boosted_score'] = base_rating
    else:
        # No preferences, use regular rating
        for attraction in filtered:
            attraction['_boosted_score'] = attraction.get('rating', 0)
    
    # Sort by boosted score descending
    filtered.sort(key=lambda x: x.get('_boosted_score', 0), reverse=True)
    
    # Return top N attractions
    result = filtered[:max_count]
    logger.info(
        f"Optimized {len(attractions)} attractions → {len(result)} "
        f"(duration: {duration_days}d, min_rating: {min_rating})"
    )
    
    return result


def find_nearest_poi(
    location: Dict[str, Any],
    pois: List[Dict[str, Any]],
    max_distance_km: float = 2.0,
    min_rating: float = 4.0
) -> Optional[Dict[str, Any]]:
    """
    Find nearest highly-rated point of interest within walking distance.
    
    Useful for finding restaurants near attractions, hotels near activities, etc.
    
    Args:
        location: Location dict with latitude/longitude keys
        pois: List of POI dicts with location_latitude/location_longitude
        max_distance_km: Maximum walking distance in kilometers (default 2km)
        min_rating: Minimum rating threshold (default 4.0)
        
    Returns:
        Best nearby POI or None if none found within range
    """
    loc_lat = location.get('latitude')
    loc_lon = location.get('longitude')
    
    if not loc_lat or not loc_lon:
        logger.warning("Location missing coordinates, returning first POI")
        return pois[0] if pois else None
    
    # Calculate distances and filter by max distance
    nearby = []
    for poi in pois:
        # Try different key formats
        poi_lat = poi.get('location_latitude') or poi.get('latitude')
        poi_lon = poi.get('location_longitude') or poi.get('longitude')
        
        if not poi_lat or not poi_lon:
            continue
        
        distance = haversine_distance(loc_lat, loc_lon, poi_lat, poi_lon)
        rating = poi.get('rating', 0)
        
        if distance <= max_distance_km and rating >= min_rating:
            poi_copy = poi.copy()
            poi_copy['_distance_km'] = distance
            nearby.append(poi_copy)
    
    if not nearby:
        logger.debug(f"No POIs found within {max_distance_km}km, returning best-rated")
        # Fallback to highest-rated regardless of distance
        sorted_pois = sorted(pois, key=lambda x: x.get('rating', 0), reverse=True)
        return sorted_pois[0] if sorted_pois else None
    
    # Sort by rating (descending) then distance (ascending)
    nearby.sort(key=lambda x: (-x.get('rating', 0), x.get('_distance_km', 999)))
    
    best = nearby[0]
    logger.debug(
        f"Found nearby POI: {best.get('name')} "
        f"({best.get('_distance_km'):.2f}km away, rating: {best.get('rating')})"
    )
    
    return best
