from fastapi import FastAPI, HTTPException, status
from utilit_system_instructions_schemas import *

from utilitt_funcs_trnport import *


# Initialize FastAPI app
app = FastAPI()


# Global user state storage
global_user_states = {}


@app.post("/manage_day_wise_itinerary", response_model=TravelPlanResponse, summary="Retrieve Comprehensive Day wise Itinerary Travel Plan")
async def plan_travel(request: TravelPlanRequest):

    print(f"Received request from user: {request}")
    user_id = request.user_id

    user_id = request.user_id
    user_state = global_user_states.get(user_id) or initialize_user_state()
    firsttime = user_state["firsttime"]
    city_level_itinerary = user_state["city_level_itinerary"] # dict where keys are city ids and values are the daywise itinerary for that city
    country_location_ids = user_state["country_location_ids"] # dict where keys are country ids and values are list of location ids for that country
    country_level_itinerary = user_state["country_level_itinerary"] # dict where keys are country ids and values are the daywise itinerary for that country
    high_level_itinerary = user_state["high_level_itinerary"] # core high level overview of the itinerary
    regn_level_itinerary = user_state["regn_level_itinerary"]


    # TODO: Add a processing layer to resolve  vague, fuzzy, ambiguous, unclear, or culturally dependent natural language date expressions 
    # (e.g., "next month's 3rd Sunday") into explicit ISO 8601 format (YYYY-MM-DD) with weekday (e.g., "2026-05-17 Sunday").
    # This will require an additional LLM inference layer integrated with Python's datetime and timezone libraries.
    # Currently, itinerary generation is based on relative Day N references.

    # NOTE: A pre-validation layer is required to ensure user-requested itinerary updates are logically and geographically feasible.
    # Example: Reordering to visit Colombo after Berlin may be invalid if other cities in Sri Lanka or Germany are already sequenced.
    # These types of inputs are likely the result of users testing hypothetical or intentionally unrealistic scenarios.

    # NOTE : optimze the each city level update LLM call mechanism . 
    # TO DO : support same city several times
    # TO DO : update state varibles after updateing timeslots  , day   IDs
    # Keep the current implementation for MVP
    

    # ⚠️ NOTE: This code is synchronous.
    # Each iteration performs multiple external API calls in sequence.
    # Problems:
    #   - Most of the time is spent waiting on network responses (I/O bound).
    #   - Only one iteration runs at a time → overall runtime is much slower than necessary.
    #
    # Improvements needed:
    #   1. Switch to asyncio + aiohttp (or similar async library) so that many API calls
    #      can run concurrently instead of blocking one another.
    #   2. If workload is very large, consider combining asyncio with ThreadPoolExecutor
    #      to run multiple event loops in parallel threads.
    #   3. Any shared/global state must be protected with a Lock to prevent data corruption
    #      when accessed concurrently.
    #
    # Without these optimizations, runtime scales linearly with the number of iterations.
    # With concurrency, API calls can overlap and total runtime can be reduced drastically.


    if firsttime:
        # for each user's firstime calling this , itilize the high level itinerary and treate all segments as new segments


        # Get the raw experiences object which is used for further downstream processings
        experiences = request.experiences

        location_ids_hierarchy = build_location_ids_hierarchy(experiences)

        high_level_itinerary = handle_first_time_call(request, location_ids_hierarchy)

      
        experiences_basics = extract_filtered_experiences(experiences)
        segments = high_level_itinerary["segments"]

        print("1")


        # Group all experience-related updates — additions, reorders, removals, and reschedules — by the relevant city ID
        experiences_updates = filter_experience_updates_by_city(location_ids_hierarchy, request.itinerary_experience_updates, request.new_experiences_by_city, request.remove_experiences_by_city)
        print("2")

        day_number = 1
        departure = "None"

        final_itinerary, city_level_itinerary, country_location_ids, country_level_itinerary = build_full_multicountry_daywise_itinerary(segments, experiences_basics, day_number, departure, city_level_itinerary, country_location_ids, country_level_itinerary, experiences_updates)
        print("end")


    else:
        # calling for update
        general_considerations = request.considerations
        itinerary_country_updates = request.itinerary_country_updates
        new_countries_add = request.new_countries_add
        countries_remove = request.countries_remove
        itinerary_region_updates = request.itinerary_region_updates
        new_regions_add_by_country = request.new_regions_add_by_country
        regions_remove_by_country = request.regions_remove_by_country
        itinerary_city_updates = request.itinerary_city_updates
        new_cities_add_by_region = request.new_cities_add_by_region
        cities_remove_by_region = request.cities_remove_by_region


        # first update the high level overview of the itinerary
        high_level_itinerary = update_high_level_itinerary__via_LLM(high_level_itinerary, itinerary_country_updates , new_countries_add , countries_remove , itinerary_region_updates , new_regions_add_by_country , regions_remove_by_country , itinerary_city_updates , new_cities_add_by_region , cities_remove_by_region, general_considerations)


        raw_experiences_data = request.experiences
        

        location_ids_hierarchy = build_location_ids_hierarchy(raw_experiences_data)

        # Group all experience-related updates — additions, reorders, removals, and reschedules — by the relevant city ID
        experiences_updates = filter_experience_updates_by_city(location_ids_hierarchy, request.itinerary_experience_updates, request.new_experiences_by_city, request.remove_experiences_by_city)

        print('UPDATE : 3')


        experiences_basics = extract_filtered_experiences(raw_experiences_data)
        segments = high_level_itinerary["segments"]
        day_number = 1
        departure = "None"

        # Initialize and populate these while applying updates
        temp_city_level_itinerary = {}
        temp_country_location_ids = {}
        temp_country_level_itinerary = {}


        # Inner logic processes itinerary updates and populates the temporary state variables

        # Each segment usually corresponds to a complete country or a specific part of it.
        # It is possible for the same country to appear multiple times within the itinerary.
        # For instance, a traveler might explore southern and central Italy first,
        # then take a ship to Greece, explore Greece and nearby countries heading north,
        # before re-entering Italy to explore northern regions and finally return to central Italy.



        final_itinerary, temp_country_location_ids, temp_city_level_itinerary, temp_country_level_itinerary = update_itinerary_segments(
            segments, experiences_basics, country_location_ids, high_level_itinerary, city_level_itinerary, experiences_updates, departure, day_number, temp_country_location_ids, temp_city_level_itinerary, temp_country_level_itinerary)
        print('UPDATE : end')

        # Replace the main state with updated temporary state
        country_location_ids = temp_country_location_ids
        city_level_itinerary = temp_city_level_itinerary
        country_level_itinerary = temp_country_level_itinerary


    user_state["high_level_itinerary"] = high_level_itinerary
    user_state["country_location_ids"] = country_location_ids
    user_state["regn_level_itinerary"] = regn_level_itinerary
    user_state["city_level_itinerary"] = city_level_itinerary
    user_state["country_level_itinerary"] = country_level_itinerary
    user_state["firsttime"] = False
    global_user_states[user_id] = user_state


    # Prepare response
    response = TravelPlanResponse(
        user_id=user_id,
        raw_response=final_itinerary,  # low level version
        summarized_response=None  # Add summarization logic if needed. or high lvel version
    )
    return response

# --- Uvicorn Server Runner ---
if __name__ == "__main__":
    import uvicorn
    # To run this file: uvicorn your_module_name:app --reload --port 8007
    # Replace 'your_module_name' with the actual name of this Python file (e.g., main or api)
    uvicorn.run(app, host="0.0.0.0", port=8007)