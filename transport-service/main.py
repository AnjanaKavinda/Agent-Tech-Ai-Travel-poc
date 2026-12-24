from __future__ import annotations
import os
import uuid
import asyncio
import json
import logging
import uvicorn
from typing import Dict, Any, List, DefaultDict, Tuple
from collections import defaultdict
from datetime import datetime, date

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse

# Schemas
from utilit_system_instructions_schemas import (
    TravelPlanRequest,
    TravelPlanResponse,
    CandidatePlanRequest,
    CandidatePlanResponse,
)

# Utilities (reuse your existing helpers)
from utilities import (
    initialize_user_state,
    extract_hierarchy,
    build_location_ids_hierarchy,
    build_route_optz_data,
    run_all_initial_funcs,
    sanitize_route_data,
    merge_city_ids,
    get_ideal_num_of_days,
    get_cities_data,
    batch_process,
    restructure_itinerary_by_day,
    remove_id_keys,
    get_cities_data_for_updates,
    run_all_update_funcs,
    update_ideal_num_of_days,
    generate_single_city_itinerary_via_llm,
    enrich_itinerary_with_closest_restaurants,
    _normalize_images,
)
from dotenv import load_dotenv

load_dotenv()

# ------------------------------------------------------------------------------
# Logging
# ------------------------------------------------------------------------------
LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO").upper()
logging.basicConfig(
    level=LOG_LEVEL,
    format="%(asctime)s %(levelname)s transport %(message)s"
)
logger = logging.getLogger("transport-service")

# ------------------------------------------------------------------------------
# FastAPI app
# ------------------------------------------------------------------------------
app = FastAPI(title="transport-service", version="v2-candidates-comprehensive")

# ------------------------------------------------------------------------------
# Error handlers
# ------------------------------------------------------------------------------
@app.exception_handler(HTTPException)
async def http_exc_handler(_: Request, exc: HTTPException):
    logger.warning("HTTPException %s: %s", exc.status_code, exc.detail)
    return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail})

@app.exception_handler(Exception)
async def unhandled_exc_handler(_: Request, exc: Exception):
    logger.exception("Unhandled error: %s", exc)
    return JSONResponse(status_code=500, content={"detail": "internal_error"})

# ------------------------------------------------------------------------------
# Global user state — guarded by per-session locks
# KEY CHANGE: Use (user_id, thread_id) composite key for thread isolation
# ------------------------------------------------------------------------------
_global_user_states: Dict[Tuple[str, str], Dict[str, Any]] = {}
_user_locks: Dict[Tuple[str, str], asyncio.Lock] = {}

def _get_user_lock(session_key: Tuple[str, str]) -> asyncio.Lock:
    """Get or create lock for a specific session (user_id, thread_id pair)"""
    lock = _user_locks.get(session_key)
    if lock is None:
        lock = asyncio.Lock()
        _user_locks[session_key] = lock
    return lock

# ------------------------------------------------------------------------------
# Health / readiness
# ------------------------------------------------------------------------------
@app.get("/health")
async def health() -> Dict[str, str]:
    return {"status": "ok"}

@app.get("/readyz")
async def readyz() -> Dict[str, str]:
    return {"status": "ready"}

# ------------------------------------------------------------------------------
# Helpers
# ------------------------------------------------------------------------------

def _avg_coord(pairs: List[List[float]]) -> List[float]:
    pts = [
        p for p in pairs
        if isinstance(p, (list, tuple)) and len(p) == 2
        and isinstance(p[0], (int, float)) and isinstance(p[1], (int, float))
    ]
    if not pts:
        return [0.0, 0.0]
    lat = sum(p[0] for p in pts) / len(pts)
    lng = sum(p[1] for p in pts) / len(pts)
    return [lat, lng]

def _norm_coords(val: Any) -> List[float]:
    if not val:
        return []
    if isinstance(val, dict) and "latitude" in val and "longitude" in val:
        try:
            return [float(val["latitude"]), float(val["longitude"])]
        except Exception:
            return []
    if isinstance(val, (list, tuple)) and len(val) == 2:
        try:
            return [float(val[0]), float(val[1])]
        except Exception:
            return []
    return []

def _ensure_str(v: Any, fallback: str) -> str:
    return v.strip() if isinstance(v, str) and v.strip() else fallback

def _ensure_ops_str(v: Any) -> str:
    if v is None:
        return "N/A"
    if isinstance(v, str):
        return v if v.strip() else "N/A"
    # e.g. opening_hours is a dict in your payload
    try:
        return json.dumps(v, ensure_ascii=False)
    except Exception:
        return "N/A"

def _build_experience_detail_index(experiences_data: List[Dict[str, Any]]) -> Dict[str, Dict[str, Any]]:
    """
    Build index of experience details, with BOTH id-based and name-based lookups.
    This handles cases where LLM uses names instead of IDs in experiences_time_allocation.
    """
    idx: Dict[str, Dict[str, Any]] = {}
    try:
        for country in experiences_data or []:
            for region in (country.get("regions") or []):
                for city in (region.get("cities") or []):
                    for exp in (city.get("experiences") or []):
                        exp_id = exp.get("id") or exp.get("experience_id")
                        if not isinstance(exp_id, str) or not exp_id.strip():
                            continue
                        raw_imgs = exp.get("images") or exp.get("image_urls") or (exp.get("meta") or {}).get("images")
                        imgs = _normalize_images(raw_imgs, desired=3)
                        coords = _norm_coords(exp.get("coordinates")) or _norm_coords(exp.get("location"))
                        if not coords:
                            # also accept your fields if present
                            lat = exp.get("location_latitude") or exp.get("lat") or exp.get("latitude")
                            lng = exp.get("location_longitude") or exp.get("lng") or exp.get("lon") or exp.get("longitude")
                            if lat is not None and lng is not None:
                                coords = _norm_coords([lat, lng])

                        exp_details = {
                            "experience_id": exp_id,
                            "name": exp.get("name") or exp.get("title") or "Experience",
                            "images": imgs,
                            "coordinates": coords,
                            "rating": exp.get("rating"),  # ✅ ADD rating
                            "place_id": exp.get("place_id"),  # ✅ ADD place_id
                            "map_url": exp.get("map_url"),  # ✅ ADD map_url
                            "directions_url": exp.get("directions_url"),  # ✅ ADD directions
                            "operation_hours": exp.get("operation_hours"),  # ✅ ADD hours
                            "description": exp.get("description"),  # ✅ ADD description
                            "price": exp.get("price"),  # ✅ ADD price
                            "address": exp.get("address"),  # ✅ ADD address
                            "phone": exp.get("phone"),  # ✅ ADD phone
                            "city_id": city.get("id"),
                            "region_id": region.get("id"),
                            "country_id": country.get("id"),
                        }
                        
                        # Index by ID
                        idx[exp_id] = exp_details
                        
                        # ✅ Also index by normalized name for LLM-generated references
                        exp_name = exp_details["name"]
                        if exp_name and exp_name != "Experience":
                            normalized_name = exp_name.strip().lower()
                            # Store under normalized name
                            idx[normalized_name] = exp_details
                            # Also store under exact name
                            idx[exp_name] = exp_details
                            
    except Exception:
        pass
    return idx
    return idx


def _hydrate_itinerary_experience_objects(
    day_wise: Dict[str, Any],
    exp_idx: Dict[str, Dict[str, Any]],
) -> Dict[str, Any]:
    if not day_wise or not exp_idx:
        return day_wise

    for _, day in (day_wise or {}).items():
        for blk in (day.get("blocks") or []):
            # If blocks already contain experiences list, just normalize images if any
            if isinstance(blk.get("experiences"), list) and blk["experiences"]:
                for exp in blk["experiences"]:
                    if exp.get("images"):
                        exp["images"] = _normalize_images(exp.get("images"), desired=3)
                    else:
                        eid = exp.get("experience_id") or exp.get("id")
                        if isinstance(eid, str) and eid in exp_idx:
                            exp["images"] = exp_idx[eid].get("images") or []
                continue

            # Otherwise, build from experiences_time_allocation keys
            alloc = blk.get("experiences_time_allocation") or {}
            if not isinstance(alloc, dict) or not alloc:
                blk["experiences"] = []
                continue

            built: List[Dict[str, Any]] = []
            for eid in alloc.keys():
                if not isinstance(eid, str):
                    continue
                info = exp_idx.get(eid)
                if not info:
                    built.append({"experience_id": eid, "name": "Experience", "images": []})
                    continue
                # ✅ Build complete experience object with all enriched data
                exp_obj = {
                    "experience_id": eid,
                    "name": info.get("name") or "Experience",
                    "images": info.get("images") or [],
                    "coordinates": info.get("coordinates") or [],
                }
                # ✅ Add all enriched fields if available
                if info.get("rating"):
                    exp_obj["rating"] = info["rating"]
                if info.get("place_id"):
                    exp_obj["place_id"] = info["place_id"]
                if info.get("map_url"):
                    exp_obj["map_url"] = info["map_url"]
                if info.get("directions_url"):
                    exp_obj["directions_url"] = info["directions_url"]
                if info.get("operation_hours"):
                    exp_obj["operation_hours"] = info["operation_hours"]
                if info.get("description"):
                    exp_obj["description"] = info["description"]
                if info.get("price"):
                    exp_obj["price"] = info["price"]
                if info.get("address"):
                    exp_obj["address"] = info["address"]
                if info.get("phone"):
                    exp_obj["phone"] = info["phone"]
                
                built.append(exp_obj)

            blk["experiences"] = built

    return day_wise

# ------------------------------------------------------------------------------
# Existing image index helpers (kept) + slightly safer on id key
# ------------------------------------------------------------------------------
def _build_experience_images_index(experiences_data: List[Dict[str, Any]]) -> Dict[str, List[str]]:
    idx: Dict[str, List[str]] = {}
    try:
        for country in experiences_data or []:
            for region in (country.get("regions") or []):
                for city in (region.get("cities") or []):
                    for exp in (city.get("experiences") or []):
                        exp_id = exp.get("id") or exp.get("experience_id")
                        if not isinstance(exp_id, str) or not exp_id.strip():
                            continue
                        raw_imgs = exp.get("images") or exp.get("image_urls") or (exp.get("meta") or {}).get("images")
                        imgs = _normalize_images(raw_imgs, desired=3)
                        if imgs:
                            idx[exp_id] = imgs
    except Exception:
        pass
    return idx

def _hydrate_itinerary_images(day_wise: Dict[str, Any], exp_img_idx: Dict[str, List[str]]) -> Dict[str, Any]:
    if not day_wise or not exp_img_idx:
        return day_wise

    for _, day in (day_wise or {}).items():
        for blk in (day.get("blocks") or []):
            for exp in (blk.get("experiences") or []):
                exp_id = exp.get("experience_id") or exp.get("id")
                if not isinstance(exp_id, str) or not exp_id.strip():
                    continue

                if exp.get("images"):
                    exp["images"] = _normalize_images(exp.get("images"), desired=3)
                    continue

                imgs = exp_img_idx.get(exp_id)
                if imgs:
                    exp["images"] = imgs

    return day_wise


def _experiences_from_candidates(
    city: str,
    candidates: Dict[str, Any],
) -> List[Dict[str, Any]]:
    items: List[Dict[str, Any]] = []

    if isinstance(candidates, dict):

        for key in (
            "experiences",
            "items", "sights", "sightseeing", "dining", "poi",
            "by_day", "grouped", "results"
        ):
            if key not in candidates:
                continue
            val = candidates[key]

            if key == "grouped" and isinstance(val, dict):
                for sub in ("experiences", "sights", "sightseeing", "dining"):
                    if sub in val and isinstance(val[sub], list):
                        items.extend(val[sub])

            elif key == "by_day" and isinstance(val, list):
                for day in val:
                    if isinstance(day, list):
                        items.extend(day)

            elif isinstance(val, list):
                items.extend(val)

    if not items and isinstance(candidates, list):
        items = candidates

    if not items:
        raise HTTPException(status_code=400, detail="No candidate items found to build experiences.")

    country_id = "country_01"
    region_id = "region_01"

    city_buckets: DefaultDict[str, Dict[str, Any]] = defaultdict(
        lambda: {"id": None, "name": None, "coordinates": [], "experiences": [], "_pts": []}
    )

    def _push(it: Dict[str, Any]):
        c_id = (
            it.get("city_id") or it.get("cityId") or it.get("city_code")
            or it.get("cityCode") or "city_01"
        )
        c_name = it.get("city_name") or it.get("cityName") or it.get("city") or city or "Trip City"

        coords = _norm_coords(it.get("coordinates") or it.get("location"))
        if not coords:
            lat = it.get("location_latitude") or it.get("lat") or it.get("latitude")
            lng = it.get("location_longitude") or it.get("lng") or it.get("lon") or it.get("longitude")
            if lat is not None and lng is not None:
                coords = _norm_coords([lat, lng])

        city_entry = city_buckets[c_id]
        if city_entry["id"] is None:
            city_entry["id"] = _ensure_str(c_id, "city_01")
        if city_entry["name"] is None:
            city_entry["name"] = _ensure_str(c_name, "Trip City")
        if coords:
            city_entry["_pts"].append(coords)

        exp_id = (
            it.get("experience_id")
            or it.get("id")
            or it.get("code")
            or f"exp_{len(city_entry['experiences'])+1}"
        )
        exp_name = it.get("name") or it.get("title") or "Experience"

        desc = (
            it.get("description")
            or it.get("summary")
            or ""
        )

        ops = _ensure_ops_str(
            it.get("operation_hours")
            or it.get("opening_hours")
            or it.get("hours")
        )

        time_bound = bool(it.get("time_bound", False))
        fixed_location = bool(it.get("fixed_location", True))

        raw_imgs = it.get("images") or it.get("image_urls")
        images: List[str] = _normalize_images(raw_imgs, desired=3)
        
        # ✅ Extract rating
        rating = None
        if it.get("rating") is not None:
            try:
                rating = float(it["rating"])
            except (ValueError, TypeError):
                rating = None
        
        # ✅ Extract place_id and build proper map URL
        place_id = it.get("place_id")
        map_url = it.get("map_url")
        if place_id and not map_url:
            map_url = f"https://www.google.com/maps/place/?q=place_id:{place_id}"
        elif not map_url and coords:
            map_url = f"https://www.google.com/maps/search/?api=1&query={coords[0]},{coords[1]}"

        city_entry["experiences"].append({
            "id": exp_id,
            "name": exp_name,
            "description": desc,
            "operation_hours": ops,
            "rating": rating,  # ✅ ADD rating
            "place_id": place_id,  # ✅ ADD place_id
            "map_url": map_url,  # ✅ ADD enhanced map_url
            "directions_url": it.get("directions_url"),  # ✅ ADD directions
            "price": it.get("price"),  # ✅ ADD price (for dining)
            "address": it.get("address"),  # ✅ ADD address
            "phone": it.get("phone"),  # ✅ ADD phone
            "time_bound": time_bound,
            "fixed_location": fixed_location,
            "coordinates": coords,
            "images": images,
        })

    for it in items:
        if isinstance(it, dict):
            _push(it)

    # city centroid + backfill exp coords
    for c in city_buckets.values():
        c["coordinates"] = _avg_coord(c["_pts"])
        centroid = c["coordinates"] if c["coordinates"] else [0.0, 0.0]
        for exp in c["experiences"]:
            ecoords = exp.get("coordinates")
            if not (isinstance(ecoords, (list, tuple)) and len(ecoords) == 2):
                exp["coordinates"] = centroid
        c.pop("_pts", None)

    return [{
        "id": country_id,
        "name": "Trip Country",
        "regions": [{
            "id": region_id,
            "name": "Trip Region",
            "cities": list(city_buckets.values())
        }]
    }]

def _fallback_city_order(experiences_data: List[Dict[str, Any]]) -> List[str]:
    order: List[str] = []
    try:
        for country in experiences_data:
            for region in country.get("regions", []):
                for city in region.get("cities", []):
                    cid = city.get("id")
                    if isinstance(cid, str):
                        order.append(cid)
    except Exception:
        pass
    return order

def _pad_to_total_days(day_wise: Dict[str, Any], total_days: int, city_label: str = "City") -> Dict[str, Any]:
    """
    Enhanced padding logic: Creates meaningful buffer days instead of generic placeholders.
    """
    try:
        current = len(day_wise or {})
        if total_days and current < total_days:
            logger.info("padding itinerary days: current=%s, requested=%s", current, total_days)
            for d in range(current + 1, total_days + 1):
                key = f"Day {d}"
                day_id = f"day_{d}"
                
                # ✅ ENHANCED: Create proper buffer day with context
                day_wise[key] = {
                    "day_id": day_id,
                    "title": f"Flexible Day in {city_label}",
                    "description": f"A buffer day to relax, revisit favorite spots, or explore {city_label} at your own pace. Perfect for shopping, spa visits, or catching up on rest after busy sightseeing days.",
                    "blocks": [{
                        "block_id": f"{day_id}_block_1",
                        "block_name": "morning",
                        "title": "Leisurely Morning & Late Breakfast",
                        "description": f"Sleep in and enjoy a relaxed morning at your accommodation. Take your time with breakfast, perhaps trying a local café you noticed earlier. Consider a morning walk through {city_label}'s neighborhoods or parks.",
                        "experiences_time_allocation": {},
                        "experiences": [],
                        "reason": "Rest and flexibility after active days",
                        "country_id": "country_01",
                        "region_id": "region_01",
                        "city_id": "city_01",
                    }, {
                        "block_id": f"{day_id}_block_2",
                        "block_name": "afternoon",
                        "title": "Personal Time & Shopping",
                        "description": f"Use this afternoon for personal preferences: shop for souvenirs at local markets, revisit a favorite attraction, get a massage or spa treatment, or simply relax. Lunch at a restaurant you've been wanting to try in {city_label}.",
                        "experiences_time_allocation": {},
                        "experiences": [],
                        "reason": "Personal exploration and shopping opportunity",
                        "country_id": "country_01",
                        "region_id": "region_01",
                        "city_id": "city_01",
                    }, {
                        "block_id": f"{day_id}_block_3",
                        "block_name": "evening",
                        "title": f"Farewell Evening in {city_label}",
                        "description": f"Enjoy a special dinner at one of {city_label}'s top-rated restaurants. Take a final evening stroll through your favorite area to soak in the atmosphere and capture last photos. Perhaps visit an evening market or enjoy local nightlife.",
                        "experiences_time_allocation": {},
                        "experiences": [],
                        "reason": "Memorable conclusion with flexibility",
                        "country_id": "country_01",
                        "region_id": "region_01",
                        "city_id": "city_01",
                    }, {
                        "block_id": f"{day_id}_block_4",
                        "block_name": "night",
                        "title": "Rest & Preparation",
                        "description": "Return to your accommodation for a restful night. If departing soon, organize belongings and prepare for upcoming travel. Ensure adequate rest for next day's activities or departure.",
                        "experiences_time_allocation": {},
                        "experiences": [],
                        "reason": "Rest and practical preparation",
                        "country_id": "country_01",
                        "region_id": "region_01",
                        "city_id": "city_01",
                    }]
                }
                logger.info(f"✅ Created enhanced buffer day: {key}")
                
    except Exception as e:
        logger.exception("failed to pad itinerary days: %s", e)
    return day_wise

# ------------------------------------------------------------------------------
# Day-count helpers
# ------------------------------------------------------------------------------
def _to_date(x) -> date | None:
    if isinstance(x, date):
        return x
    if isinstance(x, str) and x.strip():
        try:
            return datetime.fromisoformat(x.strip()).date()
        except Exception:
            try:
                return datetime.strptime(x.strip(), "%Y-%m-%d").date()
            except Exception:
                return None
    return None

def _compute_requested_total_days(req) -> int | None:
    dr = getattr(req, "date_range", None)
    sd = ed = None

    if dr:
        if isinstance(dr, dict):
            sd = _to_date(dr.get("start_date"))
            ed = _to_date(dr.get("end_date"))
        else:
            try:
                sd = _to_date(getattr(dr, "start_date", None))
                ed = _to_date(getattr(dr, "end_date", None))
            except Exception:
                sd = ed = None

    if sd and ed and ed >= sd:
        days = (ed - sd).days + 1
        if days > 0:
            logger.info("computed requested_total_days from date_range: %s (start=%s end=%s)", days, sd, ed)
            return days

    if isinstance(req.prefs, dict):
        for k in ("trip_days", "total_days", "days"):
            v = req.prefs.get(k)
            try:
                v_int = int(v)
                if v_int > 0:
                    logger.info("computed requested_total_days from prefs.%s: %s", k, v_int)
                    return v_int
            except Exception:
                pass

    logger.info("requested_total_days not provided; no padding will be applied")
    return None

# ------------------------------------------------------------------------------
# Core — factored to call from endpoints
# ------------------------------------------------------------------------------
async def _manage_day_wise_itinerary_core(request: TravelPlanRequest) -> TravelPlanResponse:
    user_id = request.user_id
    thread_id = request.thread_id or "default"  # Default thread if not provided
    session_key = (user_id, thread_id)  # Composite key for thread isolation
    
    lock = _get_user_lock(session_key)
    async with lock:
        user_state = _global_user_states.get(session_key) or initialize_user_state()
        firsttime: bool = bool(user_state.get("firsttime", True))

        if firsttime:
            experiences_data = request.experiences
            itinerary_country_updates = request.itinerary_country_updates
            itinerary_region_updates = request.itinerary_region_updates
            itinerary_city_updates = request.itinerary_city_updates
            itinerary_experience_updates = request.itinerary_experience_updates
            new_experiences_by_city = request.new_experiences_by_city
            remove_experiences_by_city = request.remove_experiences_by_city
            considerations = request.considerations

            logger.info("initial run: user=%s, thread=%s, experiences_countries=%s",
                        user_id, thread_id, len(experiences_data or []))

            location_hierarchy = extract_hierarchy(experiences_data)
            id_map = build_location_ids_hierarchy(experiences_data)
            cities_data = build_route_optz_data(experiences_data)

            (
                high_level_itinerary,
                route_optz_reslt,
                city_days_updates,
                city_experience_updates,
            ) = await run_all_initial_funcs(
                request,
                location_hierarchy,
                cities_data,
                itinerary_country_updates,
                itinerary_region_updates,
                itinerary_city_updates,
                id_map,
                itinerary_experience_updates,
                new_experiences_by_city,
                remove_experiences_by_city,
                considerations,
            )

            if not high_level_itinerary:
                logger.error("LLM failed to produce high-level itinerary (user=%s)", user_id)
                raise HTTPException(
                    status_code=502,
                    detail="downstream_error: could not generate high-level itinerary"
                )

            route_optz_reslt = sanitize_route_data(route_optz_reslt)

            city_order = merge_city_ids(high_level_itinerary.get("segments"))
            if not city_order:
                city_order = _fallback_city_order(experiences_data)

            city_days = await get_ideal_num_of_days(
                route_optz_reslt,
                experiences_data,
                high_level_itinerary,
                city_days_updates,
                location_hierarchy,
            )

            cities_data_list = get_cities_data(
                route_optz_reslt, experiences_data, city_experience_updates, city_days
            )

            batch_result = await batch_process(
                data_list=cities_data_list,
                update_data_list=None,
                location_hierarchy=location_hierarchy,
            )

            city_level_itinerary = {key: batch_result.get(key) for key in city_order}
            itinerary_by_city_data = city_level_itinerary.copy()
            final_itinerary = restructure_itinerary_by_day(itinerary_by_city_data)

            user_state["high_level_itinerary"] = high_level_itinerary
            user_state["city_order"] = city_order
            user_state["route_optz"] = route_optz_reslt
            user_state["city_level_itinerary"] = city_level_itinerary
            user_state["city_days"] = city_days
            user_state["exp_object"] = experiences_data

        else:
            last_high_level_itinerary = user_state["high_level_itinerary"]
            last_route_optz = user_state["route_optz"]
            last_city_level_itinerary = user_state["city_level_itinerary"]
            last_city_days = user_state["city_days"]
            last_experiences_data = user_state["exp_object"]

            new_experiences_data = request.experiences
            considerations = request.considerations

            itinerary_country_updates = request.itinerary_country_updates
            new_countries_add = request.new_countries_add
            countries_remove = request.countries_remove

            itinerary_region_updates = request.itinerary_region_updates
            new_regions_add_by_country = request.new_regions_add_by_country
            regions_remove_by_country = request.regions_remove_by_country

            itinerary_city_updates = request.itinerary_city_updates
            new_cities_add_by_region = request.new_cities_add_by_region
            cities_remove_by_region = request.cities_remove_by_region

            itinerary_experience_updates = request.itinerary_experience_updates
            new_experiences_by_city = request.new_experiences_by_city
            remove_experiences_by_city = request.remove_experiences_by_city

            logger.info("update run: user=%s", user_id)

            new_id_map = build_location_ids_hierarchy(new_experiences_data)
            new_location_hierarchy = extract_hierarchy(new_experiences_data)

            (
                new_high_level_itinerary,
                route_optz_reslt,
                city_days_updates,
                city_experience_updates,
            ) = await run_all_update_funcs(
                last_high_level_itinerary,
                last_route_optz,
                itinerary_country_updates,
                new_countries_add,
                countries_remove,
                itinerary_region_updates,
                new_regions_add_by_country,
                regions_remove_by_country,
                itinerary_city_updates,
                new_cities_add_by_region,
                cities_remove_by_region,
                last_experiences_data,
                new_experiences_data,
                new_id_map,
                itinerary_experience_updates,
                new_experiences_by_city,
                remove_experiences_by_city,
                considerations,
            )

            if not new_high_level_itinerary:
                logger.error("LLM failed to update high-level itinerary (user=%s)", user_id)
                raise HTTPException(
                    status_code=502,
                    detail="downstream_error: could not update high-level itinerary"
                )

            new_cities_order = merge_city_ids(new_high_level_itinerary.get("segments"))
            if not new_cities_order:
                new_cities_order = _fallback_city_order(new_experiences_data)

            route_optz_reslt = sanitize_route_data(route_optz_reslt)
            if route_optz_reslt:
                route_optz_reslt = {k: v for k, v in route_optz_reslt.items() if k in new_cities_order}

            new_city_days, update_needs_cities = await update_ideal_num_of_days(
                last_city_days,
                route_optz_reslt,
                new_experiences_data,
                new_high_level_itinerary,
                city_days_updates,
                new_location_hierarchy,
            )

            if city_experience_updates:
                filtered_keys_list = [k for k, v in city_experience_updates.items() if v]
                update_needs_cities = list(set(filtered_keys_list) | set(update_needs_cities))

            last_city_level_itinerary = remove_id_keys(last_city_level_itinerary)

            update_cities_list, new_cities_list = get_cities_data_for_updates(
                last_city_level_itinerary,
                update_needs_cities,
                route_optz_reslt,
                new_experiences_data,
                city_experience_updates,
                new_city_days,
            )

            batch_result = await batch_process(
                new_cities_list,
                update_cities_list,
                new_location_hierarchy,
            )

            itinerary = last_city_level_itinerary | batch_result
            new_city_level_itinerary = {key: itinerary.get(key) for key in new_cities_order}

            itinerary_by_city_data = new_city_level_itinerary.copy()
            final_itinerary = restructure_itinerary_by_day(itinerary_by_city_data)

            user_state["high_level_itinerary"] = new_high_level_itinerary
            user_state["city_order"] = new_cities_order
            user_state["route_optz"] = route_optz_reslt
            user_state["city_level_itinerary"] = new_city_level_itinerary
            user_state["city_days"] = new_city_days
            user_state["exp_object"] = new_experiences_data

        user_state["firsttime"] = False
        _global_user_states[session_key] = user_state  # Save with composite key

        # enrich restaurants
        dining_service_base_url = os.getenv("DINING_SERVICE_URL")
        if dining_service_base_url:
            try:
                final_itinerary = await enrich_itinerary_with_closest_restaurants(
                    final_itinerary,
                    dining_service_base_url,
                )
            except Exception as e:
                logger.exception("failed to enrich itinerary with closest_restaurants: %s", e)


        try:
            exp_object = user_state.get("exp_object") or []
            exp_img_idx = _build_experience_images_index(exp_object)
            exp_detail_idx = _build_experience_detail_index(exp_object)

            # 1) create block.experiences from experiences_time_allocation
            final_itinerary = _hydrate_itinerary_experience_objects(final_itinerary, exp_detail_idx)
            # 2) normalize / fill images
            final_itinerary = _hydrate_itinerary_images(final_itinerary, exp_img_idx)

        except Exception as e:
            logger.exception("failed to hydrate itinerary experience objects/images: %s", e)

        logger.info(
            "itinerary built: user=%s thread=%s days=%s",
            user_id, thread_id, len(final_itinerary or {})
        )

        return TravelPlanResponse(
            user_id=user_id,
            raw_day_wise=final_itinerary,
            summarized_day_wise="tool reports that all succeeded",
            raw_high_level=None,
            summarized_high_level=None,
            ideal_route_object=user_state["route_optz"],
        )

# ------------------------------------------------------------------------------
# NEW: endpoint that accepts the travel-planner payload (candidates)
# ------------------------------------------------------------------------------
@app.post(
    "/plan_from_candidates",
    response_model=TravelPlanResponse,
    summary="Comprehensive plan (route-optimized) from travel-planner candidates payload",
)
async def plan_from_candidates(req: CandidatePlanRequest) -> TravelPlanResponse:
    origin = req.origin or (req.prefs or {}).get("origin") or req.city
    if not origin:
        raise HTTPException(status_code=422, detail="origin (starting_location) is required")
    if not req.user_id:
        raise HTTPException(status_code=422, detail="user_id is required")
    if not req.candidates:
        raise HTTPException(status_code=422, detail="candidates are required")

    requested_total_days = _compute_requested_total_days(req)


    experiences = _experiences_from_candidates(req.city or "Trip City", req.candidates)

    considerations: List[str] = []
    if isinstance(req.prefs, dict):
        for k, v in req.prefs.items():
            considerations.append(f"{k}: {v}")
    if requested_total_days:
        considerations.append(f"requested_total_days: {requested_total_days}")

    # Every call here carries a complete set of candidates, so it is a new plan and never
    # an update. A one-off thread ID stops it from reusing another trip's (or city's) state.
    thread_id = f"plan-{uuid.uuid4()}"
    travel_req = TravelPlanRequest(
        user_id=req.user_id,
        thread_id=thread_id,
        starting_location=[origin],
        considerations=considerations or None,
        experiences=experiences,
        accomodations=None,
        dinning=None,
        flightis=None,
        itinerary_country_updates=None,
        new_countries_add=None,
        countries_remove=None,
        itinerary_region_updates=None,
        new_regions_add_by_country=None,
        regions_remove_by_country=None,
        itinerary_city_updates=None,
        new_cities_add_by_region=None,
        cities_remove_by_region=None,
        itinerary_experience_updates=None,
        new_experiences_by_city=None,
        remove_experiences_by_city=None,
    )

    try:
        resp = await _manage_day_wise_itinerary_core(travel_req)
    finally:
        session_key = (req.user_id, thread_id)
        _global_user_states.pop(session_key, None)
        _user_locks.pop(session_key, None)

    # pad if needed
    if requested_total_days:
        padded = _pad_to_total_days(dict(resp.raw_day_wise or {}), requested_total_days, req.city or "City")
        resp.raw_day_wise = padded


        try:
            exp_img_idx = _build_experience_images_index(experiences or [])
            exp_detail_idx = _build_experience_detail_index(experiences or [])
            resp.raw_day_wise = _hydrate_itinerary_experience_objects(resp.raw_day_wise, exp_detail_idx)
            resp.raw_day_wise = _hydrate_itinerary_images(resp.raw_day_wise, exp_img_idx)
        except Exception as e:
            logger.exception("failed to hydrate after padding: %s", e)

    return resp

# ------------------------------------------------------------------------------
# ORIGINAL endpoint
# ------------------------------------------------------------------------------
@app.post(
    "/manage_day_wise_itinerary",
    response_model=TravelPlanResponse,
    summary="Retrieve Comprehensive Day-wise Itinerary Travel Plan",
)
async def plan_travel(request: TravelPlanRequest) -> TravelPlanResponse:
    logger.info("manage_day_wise_itinerary: user=%s", request.user_id)
    return await _manage_day_wise_itinerary_core(request)

if __name__ == "__main__":
    port = int(os.getenv("PORT", "8010"))  # Correct port for transport-service
    logger.info("starting transport-service on 0.0.0.0:%s", port)
    uvicorn.run(app, host="0.0.0.0", port=port)
