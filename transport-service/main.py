from fastapi import FastAPI
from utilit_system_instructions_schemas import *

from utilities import *


# Initialize FastAPI app
app = FastAPI()


# Global user state storage
global_user_states = {}


@app.post("/manage_day_wise_itinerary", response_model=TravelPlanResponse, summary="Retrieve Comprehensive Day wise Itinerary Travel Plan")
async def plan_travel(request: TravelPlanRequest):

    print(f"Received request from user: {request.user_id}")

    user_id = request.user_id
    user_state = global_user_states.get(user_id) or initialize_user_state()
    firsttime = user_state["firsttime"]
    # !!!!! need a thread snyc lock here to acess this sahred global state


    # Each segment usually corresponds to a complete country or a specific part of it.
    # It is possible for the same country to appear multiple times within the itinerary.
    # For instance, a traveler might explore southern and central Italy first,
    # then take a ship to Greece, explore Greece and nearby countries heading north,
    # before re-entering Italy to explore northern regions and finally return to central Italy.



    # TODO: Add a processing layer to resolve  vague, fuzzy, ambiguous, unclear, or culturally dependent natural language date expressions 
    # (e.g., "next month's 3rd Sunday") into explicit ISO 8601 format (YYYY-MM-DD) with weekday (e.g., "2026-05-17 Sunday").
    # This will require an additional LLM inference layer integrated with datetime and timezone libraries.
    # Currently, itinerary generation is based on relative Day N references.

    # TODO: A pre-validation layer is required to ensure user-requested itinerary updates are logically and geographically feasible.
    # Example: Reordering to visit Colombo after Berlin may be invalid if other cities in Sri Lanka or Germany are already sequenced.
    # These types of inputs are likely the result of users testing hypothetical or intentionally unrealistic scenarios.

    # TODO : optimze the each city level update LLM call mechanism . 
    # TO DO : support same city several times
    # Keep the current implementation for MVP

    # TODO:
    # - Implement a robust JSON parsing function to handle LLM responses, 
    #   since the outputs are not always reliable.
    # - Implement a retry loop for each LLM call. If a call fails, 
    #   it should keep retrying until a valid response is returned.

    if firsttime:
        # for each user's firstime calling this , itilize the high level itinerary and treate all segments as new segments
        high_level_itinerary = user_state["high_level_itinerary"] 
        city_order = user_state["city_order"]
        route_optz = user_state["route_optz"]
        city_level_itinerary = user_state["city_level_itinerary"]
        city_days = user_state["city_days"]
        exp_object = user_state["exp_object"]


        
        # Get the objects which are used for further downstream processings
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

        high_level_itinerary, route_optz_reslt, city_days_updates, city_experience_updates = await run_all_initial_funcs(
            request,
            location_hierarchy,
            cities_data,
            itinerary_country_updates,
            itinerary_region_updates,
            itinerary_city_updates,
            id_map, itinerary_experience_updates, new_experiences_by_city, remove_experiences_by_city,
            considerations
        )

        #
        route_optz_reslt = sanitize_route_data(route_optz_reslt)
        #

        city_order = merge_city_ids(high_level_itinerary.get("segments"))


        city_days = await get_ideal_num_of_days(route_optz_reslt, experiences_data, high_level_itinerary, city_days_updates, location_hierarchy)

        #  we have ideal num of days for each city. build the data used by async concurrent process for each city
        cities_data_list = get_cities_data(route_optz_reslt, experiences_data, city_experience_updates, city_days)

        # process each city concurrently and get the each city day wise itinerary
        batch_result = await batch_process(data_list=cities_data_list, update_data_list=None, location_hierarchy=location_hierarchy)


        # Create the city wise itinerary dict with the cities in the order
        city_level_itinerary = {key: batch_result.get(key, None) for key in city_order}

        # create a copy
        itinerary_by_city_data = city_level_itinerary
        final_itinerary = restructure_itinerary_by_day(itinerary_by_city_data)


        user_state["high_level_itinerary"] = high_level_itinerary
        user_state["city_order"] = city_order
        user_state["route_optz"] = route_optz_reslt
        user_state["city_level_itinerary"] = city_level_itinerary
        user_state["city_days"] = city_days
        user_state["exp_object"] = experiences_data


    else:

        last_high_level_itinerary = user_state["high_level_itinerary"] 
        last_city_order = user_state["city_order"]
        last_route_optz = user_state["route_optz"]
        last_city_level_itinerary = user_state["city_level_itinerary"]
        last_city_days = user_state["city_days"]
        last_experiences_data = user_state["exp_object"]


        # calling for update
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


        new_high_level_itinerary, route_optz_reslt, city_days_updates, city_experience_updates = await run_all_update_funcs(
            last_high_level_itinerary,
            last_route_optz,
            itinerary_country_updates, new_countries_add, countries_remove,
            itinerary_region_updates, new_regions_add_by_country, regions_remove_by_country,
            itinerary_city_updates, new_cities_add_by_region, cities_remove_by_region,
            last_experiences_data, new_experiences_data,
            new_id_map, itinerary_experience_updates, new_experiences_by_city, remove_experiences_by_city,
            considerations
        )

        new_cities_order = merge_city_ids(new_high_level_itinerary.get("segments"))

        #
        route_optz_reslt = sanitize_route_data(route_optz_reslt)
        #

        # make sure route_optz_reslt has only the valid cities
        if route_optz_reslt:
            route_optz_reslt = {k: v for k, v in route_optz_reslt.items() if k in new_cities_order}
            # needs this route_optz_reslt  on the finale respose as ideal_route_object



        new_city_days, update_needs_cities  = await update_ideal_num_of_days(last_city_days, route_optz_reslt, new_experiences_data, new_high_level_itinerary, city_days_updates, new_location_hierarchy)

        
        # make sure we dont miss any city level experience updates even if that city dont need any day changes
        if city_experience_updates:
            filtered_keys_list = [key for key, value in city_experience_updates.items() if value]
            update_needs_cities = list(set(filtered_keys_list) | set(update_needs_cities))

        # remove the country id , region id , city id key fields from last_city_level_itinerary . as they only increase the token usage
        last_city_level_itinerary = remove_id_keys(last_city_level_itinerary)
        update_cities_list, new_cities_list = get_cities_data_for_updates(last_city_level_itinerary, update_needs_cities, route_optz_reslt, new_experiences_data, city_experience_updates, new_city_days)


        # process each city concurrently and get the each city day wise itinerary
        batch_result = await batch_process(new_cities_list, update_cities_list , new_location_hierarchy)

        itinerary = last_city_level_itinerary | batch_result

        # Create the city wise itinerary dict with the cities in the order
        new_city_level_itinerary = {key: itinerary.get(key, None) for key in new_cities_order}
        

        # create a copy
        itinerary_by_city_data = new_city_level_itinerary
        final_itinerary = restructure_itinerary_by_day(itinerary_by_city_data)

        user_state["high_level_itinerary"] = new_high_level_itinerary
        user_state["city_order"] = new_cities_order
        user_state["route_optz"] = route_optz_reslt
        user_state["city_level_itinerary"] = new_city_level_itinerary
        user_state["city_days"] = new_city_days
        user_state["exp_object"] = new_experiences_data

    user_state["firsttime"] = False
    global_user_states[user_id] = user_state
    # use a lock here !



    # Prepare response
    response = TravelPlanResponse(
        user_id=user_id,
        raw_day_wise=final_itinerary,
        summarized_day_wise=" tool report that all sucesseed ", # can add the high level version and a summurized versions as well
        raw_high_level=None,
        summarized_high_level=None,
        ideal_route_object=route_optz_reslt,
    )
    return response

# --- Uvicorn Server Runner ---
if __name__ == "__main__":
    import uvicorn
    # To run this file: uvicorn your_module_name:app --reload --port 8007
    # Replace 'your_module_name' with the actual name of this Python file (e.g., main or api)
    uvicorn.run(app, host="0.0.0.0", port=8007)