import aiohttp
import asyncio
from typing import Dict, Any, List, Tuple, Optional, Iterable
import math
from datetime import datetime, timedelta
import logging

logger = logging.getLogger("travel-planner.utils")

# In-memory user state (for prototype)
user_states: Dict[str, Dict[str, Any]] = {}
user_locks: Dict[str, asyncio.Lock] = {}

# ---------------------------
# User state locks
# ---------------------------
def get_user_lock(user_id: str) -> asyncio.Lock:
    if user_id not in user_locks:
        logger.debug("creating user lock", extra={"user_id": user_id})
        user_locks[user_id] = asyncio.Lock()
    return user_locks[user_id]

# ---------------------------
# Save user state safely
# ---------------------------
async def save_user_state(user_id: str, key: str, value: Any):
    lock = get_user_lock(user_id)
    async with lock:
        user_states[user_id] = user_states.get(user_id, {})
        user_states[user_id][key] = value
    logger.debug("state saved", extra={"user_id": user_id, "key": key})

async def save_user_state_changes(user_id: str, key: str, value: Any):
    lock = get_user_lock(user_id)
    async with lock:
        user_states[user_id] = user_states.get(user_id, {})
        if key not in user_states[user_id] or not isinstance(user_states[user_id][key], list):
            logger.warning("initializing state list key", extra={"user_id": user_id, "key": key})
            user_states[user_id][key] = []
        user_states[user_id][key].append(value)
    logger.debug("state list appended", extra={"user_id": user_id, "key": key})

# ---------------------------
# Get user state safely
# ---------------------------
def get_user_state(user_id: str) -> Dict[str, Any]:
    return user_states.get(user_id, {})

# ---------------------------
# Create a fresh state
# ---------------------------
async def create_fresh_state(user_id: str) -> Dict[str, Any]:
    lock = get_user_lock(user_id)
    async with lock:
        fresh_state = {
            "raw_experience_response": {},
            "raw_itinerary_response": {},
            "consolidated_updates_list": [],
            "ideal_route_object": {}
        }
        user_states[user_id] = fresh_state
        logger.info("fresh state created", extra={"user_id": user_id})
        return fresh_state

# ---------------------------
# Call microservice async
# ---------------------------
async def call_microservice(url: str, payload: dict) -> dict:
    async with aiohttp.ClientSession() as session:
        try:
            async with session.post(url, json=payload) as resp:
                logger.info("microservice call", extra={"url": url, "status": resp.status})
                resp.raise_for_status()
                result = await resp.json()
                return result
        except aiohttp.ClientError as e:
            logger.error("microservice call failed", extra={"url": url, "err": str(e)})
            raise

# ---------------------------
# Diffs (kept)
# ---------------------------
def merge_diff_results(results_list):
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
                    merged[key][cid] = cname
            else:
                for parent_id, subdict in value.items():
                    if parent_id not in merged[key]:
                        merged[key][parent_id] = {}
                    for child_id, child_name in subdict.items():
                        merged[key][parent_id][child_id] = child_name
    return merged

def build_truth_sets(data):
    truth_sets = {"countries": set(), "regions": set(), "cities": set(), "experiences": set()}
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
    truth_sets = build_truth_sets(updated_experiences_data)
    merged_diffs["new_countries_add"] = {cid: cname for cid, cname in merged_diffs.get("new_countries_add", {}).items() if cid in truth_sets["countries"]}
    merged_diffs["countries_remove"] = {cid: cname for cid, cname in merged_diffs.get("countries_remove", {}).items() if cid not in truth_sets["countries"]}

    def filter_nested_add(nested_dict, valid_set):
        cleaned = {}
        for parent_id, children in nested_dict.items():
            valid_children = {cid: cname for cid, cname in children.items() if cid in valid_set}
            if valid_children: cleaned[parent_id] = valid_children
        return cleaned

    def filter_nested_remove(nested_dict, valid_set):
        cleaned = {}
        for parent_id, children in nested_dict.items():
            invalid_children = {cid: cname for cid, cname in children.items() if cid not in valid_set}
            if invalid_children: cleaned[parent_id] = invalid_children
        return cleaned

    merged_diffs["new_regions_add_by_country"] = filter_nested_add(merged_diffs.get("new_regions_add_by_country", {}), truth_sets["regions"])
    merged_diffs["regions_remove_by_country"] = filter_nested_remove(merged_diffs.get("regions_remove_by_country", {}), truth_sets["regions"])

    merged_diffs["new_cities_add_by_region"] = filter_nested_add(merged_diffs.get("new_cities_add_by_region", {}), truth_sets["cities"])
    merged_diffs["cities_remove_by_region"] = filter_nested_remove(merged_diffs.get("cities_remove_by_region", {}), truth_sets["cities"])

    merged_diffs["new_experiences_by_city"] = filter_nested_add(merged_diffs.get("new_experiences_by_city", {}), truth_sets["experiences"])
    merged_diffs["remove_experiences_by_city"] = filter_nested_remove(merged_diffs.get("remove_experiences_by_city", {}), truth_sets["experiences"])
    return merged_diffs

# =============================================================================
# Distance & geo helpers (kept)
# =============================================================================
def haversine_km(a: Tuple[float, float], b: Tuple[float, float]) -> float:
    R = 6371.0
    lat1, lon1 = math.radians(a[0]), math.radians(a[1])
    lat2, lon2 = math.radians(b[0]), math.radians(b[1])
    dlat, dlon = lat2 - lat1, lon2 - lon1
    h = (math.sin(dlat / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlon / 2) ** 2)
    return 2 * R * math.asin(math.sqrt(h))

def estimate_travel_minutes_km(distance_km: float) -> int:
    if distance_km < 1: return 12
    if distance_km <= 8: return max(5, int(8 + 6 * distance_km))
    return max(5, int(5 + 4.5 * distance_km))

def to_hhmm(dt: datetime) -> str: return dt.strftime("%H:%M")

def parse_hhmm(hhmm: str) -> Tuple[int, int]:
    h, m = hhmm.split(":"); return int(h), int(m)

def clamp_day_window(start_hour: int, end_hour: int) -> Tuple[int, int]:
    start_hour = max(5, min(12, start_hour))
    end_hour = max(start_hour + 6, min(22, end_hour))
    return start_hour, end_hour

def extract_rating_from_tags(tags: List[str] | None) -> Optional[float]:
    for t in tags or []:
        if isinstance(t, str) and t.startswith("rating:"):
            try: return float(t.split(":", 1)[1])
            except Exception: return None
    return None

def coords_of(src: Dict[str, Any]) -> Optional[Tuple[float, float]]:
    lat = src.get("lat"); lng = src.get("lng")
    if isinstance(lat, (int, float)) and isinstance(lng, (int, float)): return float(lat), float(lng)
    m = src.get("meta") or {}
    lat = m.get("lat"); lng = m.get("lng")
    if isinstance(lat, (int, float)) and isinstance(lng, (int, float)): return float(lat), float(lng)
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
    if not pts: return None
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

def _extract_place_id_from_maps_url(url: Optional[str]) -> Optional[float]:
    if not url or "place_id:" not in url: return None
    try: return url.split("place_id:")[1].split("&")[0]
    except Exception: return None

def extract_place_id_from_maps_url(url: Optional[str]) -> Optional[str]:
    if not url or "place_id:" not in url: return None
    try: return url.split("place_id:")[1].split("&")[0]
    except Exception: return None

def compact_dict(d: Dict[str, Any], drop_keys: Optional[Iterable[str]] = None) -> Dict[str, Any]:
    drops = set(drop_keys or [])
    return {k: v for k, v in d.items() if v is not None and k not in drops}

def _has_coords(it: Dict[str, Any]) -> bool:
    return isinstance(it.get("lat"), (int, float)) and isinstance(it.get("lng"), (int, float))

def better_item(a: Dict[str, Any], b: Dict[str, Any]) -> bool:
    ar = a.get("rating") or a.get("score") or 0.0
    br = b.get("rating") or b.get("score") or 0.0
    if ar != br: return ar > br
    ac = _has_coords(a); bc = _has_coords(b)
    if ac != bc: return ac and not bc
    return len((a.get("meta") or {})) > len((b.get("meta") or {}))

def dedupe_and_sort_by_rating(items: Iterable[Dict[str, Any]]) -> list[Dict[str, Any]]:
    seen: Dict[str, Dict[str, Any]] = {}
    for it in items:
        key = (it.get("id") or it.get("title", "").strip().lower()) or ""
        if not key: continue
        prev = seen.get(key)
        if prev is None or better_item(it, prev):
            seen[key] = it
    out = list(seen.values())
    out.sort(key=lambda x: (x.get("rating") or x.get("score") or 0.0), reverse=True)
    return out
