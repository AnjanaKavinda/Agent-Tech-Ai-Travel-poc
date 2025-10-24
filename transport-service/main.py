from __future__ import annotations
import os
import asyncio
from typing import Dict, Any

from fastapi import FastAPI

# ✅ Keep your existing schemas and utilities exactly as-is.
# These MUST exist in your codebase and provide the models & functions you already implemented.
from utilit_system_instructions_schemas import TravelPlanRequest, TravelPlanResponse  # noqa: F401
from utilities import (  # noqa: F401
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
)

# ---------------------------------------------------------------------------------
# FastAPI app
# ---------------------------------------------------------------------------------
app = FastAPI(title="transport-service", version="v1-beta")

# ---------------------------------------------------------------------------------
# Global user state — now guarded by per-user locks to avoid race conditions.
# ---------------------------------------------------------------------------------
# In-memory state; for production you can later back this with Redis (optional).
# We keep it here to preserve your old behavior exactly.
_global_user_states: Dict[str, Dict[str, Any]] = {}
_user_locks: Dict[str, asyncio.Lock] = {}


def _get_user_lock(user_id: str) -> asyncio.Lock:
    # Create one lock per user to serialize access to that user’s state
    lock = _user_locks.get(user_id)
    if lock is None:
        lock = asyncio.Lock()
        _user_locks[user_id] = lock
    return lock


# ---------------------------------------------------------------------------------
# Health / readiness (safe for k8s / gateway checks)
# ---------------------------------------------------------------------------------
@app.get("/healthz")
async def healthz() -> Dict[str, str]:
    return {"status": "ok"}


@app.get("/readyz")
async def readyz() -> Dict[str, str]:
    # Add DB/Redis checks here later if needed; keeping simple to mirror current service
    return {"status": "ready"}


# ---------------------------------------------------------------------------------
# MAIN ENDPOINT — preserved EXACT path and models from your old service
# ---------------------------------------------------------------------------------
@app.post(
    "/manage_day_wise_itinerary",
    response_model=TravelPlanResponse,
    summary="Retrieve Comprehensive Day wise Itinerary Travel Plan",
)
async def plan_travel(request: TravelPlanRequest) -> TravelPlanResponse:
    """
    Upgraded version of your original endpoint that:
      • Preserves your full business logic and utilities
      • Adds concurrency safety with a per-user asyncio.Lock
      • Keeps state semantics identical (first-time vs update paths)
      • Avoids any mock data — all outputs come from your real utility pipeline
    """

    user_id = request.user_id
    print(f"Received request from user: {user_id}")

    # Per-user lock to avoid races on the shared global state
    lock = _get_user_lock(user_id)
    async with lock:
        user_state = _global_user_states.get(user_id) or initialize_user_state()
        firsttime: bool = bool(user_state.get("firsttime", True))

        if firsttime:
            # ---------------------------------------------------------------------------------
            # FIRST-TIME FLOW — identical logic, organized & guarded
            # ---------------------------------------------------------------------------------
            experiences_data = request.experiences
            itinerary_country_updates = request.itinerary_country_updates
            itinerary_region_updates = request.itinerary_region_updates
            itinerary_city_updates = request.itinerary_city_updates
            itinerary_experience_updates = request.itinerary_experience_updates
            new_experiences_by_city = request.new_experiences_by_city
            remove_experiences_by_city = request.remove_experiences_by_city
            considerations = request.considerations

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

            route_optz_reslt = sanitize_route_data(route_optz_reslt)

            city_order = merge_city_ids(high_level_itinerary.get("segments"))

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

            # persist back to shared state (within the lock)
            user_state["high_level_itinerary"] = high_level_itinerary
            user_state["city_order"] = city_order
            user_state["route_optz"] = route_optz_reslt
            user_state["city_level_itinerary"] = city_level_itinerary
            user_state["city_days"] = city_days
            user_state["exp_object"] = experiences_data

        else:
            # ---------------------------------------------------------------------------------
            # UPDATE FLOW — same logic as your old code
            # ---------------------------------------------------------------------------------
            last_high_level_itinerary = user_state["high_level_itinerary"]
            last_city_order = user_state["city_order"]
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

            new_cities_order = merge_city_ids(new_high_level_itinerary.get("segments"))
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

            # persist back to shared state (within the lock)
            user_state["high_level_itinerary"] = new_high_level_itinerary
            user_state["city_order"] = new_cities_order
            user_state["route_optz"] = route_optz_reslt
            user_state["city_level_itinerary"] = new_city_level_itinerary
            user_state["city_days"] = new_city_days
            user_state["exp_object"] = new_experiences_data

        # mark first-time as completed
        user_state["firsttime"] = False
        _global_user_states[user_id] = user_state

        # Build response
        response = TravelPlanResponse(
            user_id=user_id,
            raw_day_wise=final_itinerary,
            summarized_day_wise="tool reports that all succeeded",  # keep your note
            raw_high_level=None,
            summarized_high_level=None,
            ideal_route_object=user_state["route_optz"],
        )
        return response


# ---------------------------------------------------------------------------------
# Uvicorn entrypoint (local/dev)
# ---------------------------------------------------------------------------------
if __name__ == "__main__":
    import uvicorn
    port = int(os.getenv("PORT", "8007"))
    uvicorn.run(app, host="0.0.0.0", port=port)
