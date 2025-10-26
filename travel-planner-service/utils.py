# utils.py
import aiohttp
import asyncio
from typing import Dict, Any, List, Tuple, Optional, Iterable
import math
from datetime import datetime, timedelta

# In-memory user state (for prototype)
user_states: Dict[str, Dict[str, Any]] = {}
user_locks: Dict[str, asyncio.Lock] = {}


# ---------------------------
# User state locks
# ---------------------------
def get_user_lock(user_id: str) -> asyncio.Lock:
    # A lock is needed to prevent race conditions when multiple
    # coroutines try to access or modify a user's state at the same time.
    if user_id not in user_locks:
        print(f"DEBUG: Creating new lock for user_id: {user_id}")
        user_locks[user_id] = asyncio.Lock()
    print(f"DEBUG: Retrieving lock for user_id: {user_id}")
    return user_locks[user_id]


# ---------------------------
# Save user state safely
# ---------------------------
async def save_user_state(user_id: str, key: str, value: Any):
    print(f"DEBUG: Attempting to save state for user_id: {user_id} with key: {key}")
    lock = get_user_lock(user_id)
    async with lock:
        print(f"DEBUG: Lock acquired for user_id: {user_id}")
        user_states[user_id] = user_states.get(user_id, {})
        user_states[user_id][key] = value
    print(f"DEBUG: Lock released for user_id: {user_id}")


async def save_user_state_changes(user_id: str, key: str, value: Any):
    print(f"DEBUG: Attempting to save changes to list for user_id: {user_id} with key: {key}")
    lock = get_user_lock(user_id)
    async with lock:
        print(f"DEBUG: Lock acquired for user_id: {user_id}")
        user_states[user_id] = user_states.get(user_id, {})

        # Ensure the key exists and is a list before appending
        if key not in user_states[user_id] or not isinstance(user_states[user_id][key], list):
            print(f"WARNING: Key '{key}' not found or is not a list. Initializing with a new list.")
            user_states[user_id][key] = []

        consolidated_updates_list = user_states[user_id][key]
        consolidated_updates_list.append(value)
        user_states[user_id][key] = consolidated_updates_list
    print(f"DEBUG: Lock released for user_id: {user_id}")


# ---------------------------
# Get user state safely
# ---------------------------
def get_user_state(user_id: str) -> Dict[str, Any]:
    print(f"DEBUG: Retrieving state for user_id: {user_id}")
    return user_states.get(user_id, {})


# ---------------------------
# Create a fresh state
# ---------------------------
async def create_fresh_state(user_id: str) -> Dict[str, Any]:
    """Create a new fresh state for the given user."""
    print(f"DEBUG: Creating a fresh state for user_id: {user_id}")
    lock = get_user_lock(user_id)
    async with lock:
        print(f"DEBUG: Lock acquired for user_id: {user_id}")
        # Fresh state template
        fresh_state = {
            "raw_experience_response": {},
            "raw_itinerary_response": {},
            "consolidated_updates_list": [],
            "ideal_route_object": {}
        }
        user_states[user_id] = fresh_state
        print(f"DEBUG: Fresh state created for user_id: {user_id}. State: {fresh_state}")
        return fresh_state


# ---------------------------
# Call microservice async
# ---------------------------
async def call_microservice(url: str, payload: dict) -> dict:
    async with aiohttp.ClientSession() as session:
        try:
            async with session.post(url, json=payload) as resp:
                print(f"DEBUG: Microservice response status code: {resp.status}")
                resp.raise_for_status()  # This will raise an exception for 4xx or 5xx status codes
                result = await resp.json()
                return result
        except aiohttp.ClientError as e:
            print(f"ERROR: Failed to call microservice at {url}. Exception: {e}")
            raise  # Re-raise the exception to be handled by the caller


# merge all the consolidated updates
def merge_diff_results(results_list):
    """Merge multiple diff_experiences_data outputs into a single combined result.

    Deduplicates entries so the same ID is not repeated across runs.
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
                for cid, cname in value.items():
                    merged[key][cid] = cname  # overwrite if duplicate
            else:
                for parent_id, subdict in value.items():
                    if parent_id not in merged[key]:
                        merged[key][parent_id] = {}
                    for child_id, child_name in subdict.items():
                        merged[key][parent_id][child_id] = child_name  # overwrite if duplicate
    return merged


def build_truth_sets(data):
    """
    Helper function to build sets of IDs for quick lookup.
    This is a simplified version for demonstration.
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


def clean_conflicts_with_truth(merged_diffs, updated_experiences_data):
    """Remove conflicting entries from merged diffs based on absolute truth data."""
    truth_sets = build_truth_sets(updated_experiences_data)

    # Countries
    merged_diffs["new_countries_add"] = {
        cid: cname for cid, cname in merged_diffs.get("new_countries_add", {}).items()
        if cid in truth_sets["countries"]
    }
    merged_diffs["countries_remove"] = {
        cid: cname for cid, cname in merged_diffs.get("countries_remove", {}).items()
        if cid not in truth_sets["countries"]
    }

    # Regions
    def filter_nested_add(nested_dict, valid_set):
        cleaned = {}
        for parent_id, children in nested_dict.items():
            valid_children = {cid: cname for cid, cname in children.items() if cid in valid_set}
            if valid_children:
                cleaned[parent_id] = valid_children
        return cleaned

    def filter_nested_remove(nested_dict, valid_set):
        cleaned = {}
        for parent_id, children in nested_dict.items():
            invalid_children = {cid: cname for cid, cname in children.items() if cid not in valid_set}
            if invalid_children:
                cleaned[parent_id] = invalid_children
        return cleaned

    merged_diffs["new_regions_add_by_country"] = filter_nested_add(
        merged_diffs.get("new_regions_add_by_country", {}), truth_sets["regions"]
    )
    merged_diffs["regions_remove_by_country"] = filter_nested_remove(
        merged_diffs.get("regions_remove_by_country", {}), truth_sets["regions"]
    )

    merged_diffs["new_cities_add_by_region"] = filter_nested_add(
        merged_diffs.get("new_cities_add_by_region", {}), truth_sets["cities"]
    )
    merged_diffs["cities_remove_by_region"] = filter_nested_remove(
        merged_diffs.get("cities_remove_by_region", {}), truth_sets["cities"]
    )

    merged_diffs["new_experiences_by_city"] = filter_nested_add(
        merged_diffs.get("new_experiences_by_city", {}), truth_sets["experiences"]
    )
    merged_diffs["remove_experiences_by_city"] = filter_nested_remove(
        merged_diffs.get("remove_experiences_by_city", {}), truth_sets["experiences"]
    )

    return merged_diffs


# =============================================================================
# NEW: Distance, routing, and scheduling helpers (exported for main.py)
# =============================================================================

def haversine_km(a: Tuple[float, float], b: Tuple[float, float]) -> float:
    R = 6371.0
    lat1, lon1 = math.radians(a[0]), math.radians(a[1])
    lat2, lon2 = math.radians(b[0]), math.radians(b[1])
    dlat, dlon = lat2 - lat1, lon2 - lon1
    h = (math.sin(dlat / 2) ** 2
         + math.cos(lat1) * math.cos(lat2) * math.sin(dlon / 2) ** 2)
    return 2 * R * math.asin(math.sqrt(h))


def estimate_travel_minutes_km(distance_km: float) -> int:
    """
    Heuristic travel-time estimate for in-city moves (no external APIs).
    """
    if distance_km < 1:
        return 12
    if distance_km <= 8:
        return max(5, int(8 + 6 * distance_km))
    return max(5, int(5 + 4.5 * distance_km))


def to_hhmm(dt: datetime) -> str:
    return dt.strftime("%H:%M")


def parse_hhmm(hhmm: str) -> Tuple[int, int]:
    h, m = hhmm.split(":")
    return int(h), int(m)


def clamp_day_window(start_hour: int, end_hour: int) -> Tuple[int, int]:
    start_hour = max(5, min(12, start_hour))  # avoid too-early starts
    end_hour = max(start_hour + 6, min(22, end_hour))  # ensure >= 6h day, cap at 22:00
    return start_hour, end_hour


def extract_rating_from_tags(tags: List[str] | None) -> Optional[float]:
    for t in tags or []:
        if isinstance(t, str) and t.startswith("rating:"):
            try:
                return float(t.split(":", 1)[1])
            except Exception:
                return None
    return None


def coords_of(src: Dict[str, Any]) -> Optional[Tuple[float, float]]:
    lat = src.get("lat");
    lng = src.get("lng")
    if isinstance(lat, (int, float)) and isinstance(lng, (int, float)):
        return float(lat), float(lng)
    m = src.get("meta") or {}
    lat = m.get("lat");
    lng = m.get("lng")
    if isinstance(lat, (int, float)) and isinstance(lng, (int, float)):
        return float(lat), float(lng)
    return None


def order_by_nearest(seed: Tuple[float, float], pois: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    remaining = [p for p in pois]
    route: List[Dict[str, Any]] = []
    current = seed
    while remaining:
        best, best_d = None, 10 ** 9
        for c in remaining:
            cc = coords_of(c)
            d = haversine_km(current, cc) if cc else 10 ** 8
            if d < best_d:
                best, best_d = c, d
        route.append(best)
        remaining.remove(best)
        curc = coords_of(best)
        current = curc or current
    return route


def centroid(items: List[Dict[str, Any]]) -> Optional[Tuple[float, float]]:
    pts = [c for c in (coords_of(x) for x in items) if c]
    if not pts:
        return None
    lat = sum(p[0] for p in pts) / len(pts)
    lng = sum(p[1] for p in pts) / len(pts)
    return (lat, lng)


def top_k_per_day(items: List[Dict[str, Any]], days: int, k: int) -> List[List[Dict[str, Any]]]:
    def _score(it: Dict[str, Any]) -> float:
        rt = extract_rating_from_tags(it.get("tags")) or 0.0
        return float(it.get("score") or 0.0) + rt * 0.1

    sorted_items = sorted(items, key=_score, reverse=True)
    buckets = [[] for _ in range(days)]
    for i, it in enumerate(sorted_items):
        buckets[i % days].append(it)
    return [b[:k] for b in buckets]

def _extract_place_id_from_maps_url(url: Optional[str]) -> Optional[str]:
    """
    Extract place_id from a Google Maps URL like:
    https://www.google.com/maps/place/?q=place_id:ChIJxxxxxxxxx
    """
    if not url or "place_id:" not in url:
        return None
    try:
        return url.split("place_id:")[1].split("&")[0]
    except Exception:
        return None

def extract_place_id_from_maps_url(url: Optional[str]) -> Optional[str]:
    """
    Extract place_id from a Google Maps URL like:
    https://www.google.com/maps/place/?q=place_id:ChIJxxxxxxxxx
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
    (Used to ensure meta doesn't repeat top-level fields.)
    """
    drops = set(drop_keys or [])
    return {k: v for k, v in d.items() if v is not None and k not in drops}


def _has_coords(it: Dict[str, Any]) -> bool:
    return isinstance(it.get("lat"), (int, float)) and isinstance(it.get("lng"), (int, float))


def better_item(a: Dict[str, Any], b: Dict[str, Any]) -> bool:
    """
    Return True if a is preferable to b.
    - Prefer higher rating, then presence of coords, then larger meta payload.
    """
    ar = a.get("rating") or a.get("score") or 0.0
    br = b.get("rating") or b.get("score") or 0.0
    if ar != br:
        return ar > br
    ac = _has_coords(a)
    bc = _has_coords(b)
    if ac != bc:
        return ac and not bc
    # Fallback: prefer one with richer meta
    return len((a.get("meta") or {})) > len((b.get("meta") or {}))


def dedupe_and_sort_by_rating(items: Iterable[Dict[str, Any]]) -> list[Dict[str, Any]]:
    """
    Dedupe by 'id' (fallback to normalized title), choose best item by `better_item`,
    then sort descending by rating/score.
    """
    seen: Dict[str, Dict[str, Any]] = {}
    for it in items:
        key = (it.get("id") or it.get("title", "").strip().lower()) or ""
        if not key:
            continue
        prev = seen.get(key)
        if prev is None or better_item(it, prev):
            seen[key] = it
    out = list(seen.values())
    out.sort(key=lambda x: (x.get("rating") or x.get("score") or 0.0), reverse=True)
    return out