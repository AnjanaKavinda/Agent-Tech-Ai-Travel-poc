# main.py
from fastapi import FastAPI
from models import (
    SuggestExperienceRequest, SuggestExperienceResponse,
    PlanExperienceRequest, PlanExperienceResponse,
    ManageDayWiseItineraryRequest, ManageDayWiseItineraryResponse,
    GetUpdatedStateResponse, GetUpdatedStateRequest
)
from utils import call_microservice, save_user_state, get_user_state, create_fresh_state, merge_diff_results, clean_conflicts_with_truth, save_user_state_changes

app = FastAPI(title="Stateful Async API")

# ---------------------------
# 1. Suggest Experience Endpoint
# ---------------------------
@app.post("/suggest_experience", response_model=SuggestExperienceResponse)
async def suggest_experience(req: SuggestExperienceRequest):
    print("DEBUG: /suggest_experience endpoint called.")
    #print(f"DEBUG: Request payload for suggest_experience: {req.model_dump()}")

    microservice_response = await call_microservice(
        "http://0.0.0.0:8006/suggest_experiences",
        payload=req.model_dump()
    )
    print("DEBUG: call to microservice /suggest_experiences completed.")
    return SuggestExperienceResponse(**microservice_response)



# ---------------------------
# 2. Plan Experience Endpoint
# ---------------------------
@app.post("/plan_experiences", response_model=PlanExperienceResponse)
async def plan_experience(req: PlanExperienceRequest):
    print("DEBUG: /plan_experiences endpoint called.")
    #print(f"DEBUG: Request payload for plan_experiences: {req}")

    state = get_user_state(req.user_id)
    if not state:
        print(f"INFO: No state found for user_id: {req.user_id}. Creating a fresh state.")
        state = await create_fresh_state(req.user_id)

    print(f"DEBUG: Calling microservice to plan experiences for user_id: {req.user_id}")
    microservice_response = await call_microservice(
        "http://0.0.0.0:8006/plan_experiences",
        payload=req.model_dump()
    )
    print("DEBUG: Microservice response received.")
    #print(f"DEBUG: Microservice response content: {microservice_response}")

    # Correctly save the raw experience response using the key 'raw_response'
    raw_response_data = microservice_response.get('raw_response')
    await save_user_state(req.user_id, 'raw_experience_response', raw_response_data)
    print(f"INFO: Saved 'raw_experience_response' to state for user_id: {req.user_id}")
    
    # Correctly save the consolidated updates list
    updates_list = microservice_response.get('updates')
    if updates_list is not None:
        await save_user_state_changes(req.user_id, 'consolidated_updates_list', updates_list)
        print(f"INFO: Appended updates to 'consolidated_updates_list' for user_id: {req.user_id}")
    
    # Get the updated state to confirm the save was successful
    updated_state = get_user_state(req.user_id)
    #print(f"DEBUG: Current state after saving: {updated_state}")
    
    # Correctly extract the summarized response for the API response
    summarized_response = microservice_response.get('summarized_response')
    print(f"DEBUG: Returning PlanExperienceResponse for user_id: {req.user_id}")
    return PlanExperienceResponse(
        user_id=req.user_id,
        summarized_experience_response=summarized_response
    )



# ---------------------------
# 3. Manage Day-Wise Itinerary Endpoint
# ---------------------------
@app.post("/manage_day_wise_itinerary", response_model=ManageDayWiseItineraryResponse)
async def manage_day_wise_itinerary(req: ManageDayWiseItineraryRequest):
    print("DEBUG: /manage_day_wise_itinerary endpoint called.")

    state = get_user_state(req.user_id)

    updated_experiences_data = state.get('raw_experience_response')
    consolidated_updates_list = state.get('consolidated_updates_list')
    # TO DO clear the consolidated_updates_list after its retrieved

    # merge all the consolidated updates
    consolidated_updates_with_conflicts =  merge_diff_results(consolidated_updates_list)

    # Run the function to clean the conflicts
    final_consolidated_updates = clean_conflicts_with_truth(consolidated_updates_with_conflicts, updated_experiences_data)


    payload = {
        "user_id" : req.user_id,
        "starting_location": req.user_starting_location,
        "considerations": req.considerations,
        "experiences": updated_experiences_data,
        "accomodations": [],
        "dinning": [],
        "flightis": [],
        "itinerary_country_updates": req.itinerary_country_updates,
        "new_countries_add": final_consolidated_updates["new_countries_add"],
        "countries_remove": final_consolidated_updates["countries_remove"],
        "itinerary_region_updates": req.itinerary_region_updates,
        "new_regions_add_by_country": final_consolidated_updates["new_regions_add_by_country"],
        "regions_remove_by_country": final_consolidated_updates["regions_remove_by_country"],
        "itinerary_city_updates": req.itinerary_city_updates,
        "new_cities_add_by_region": final_consolidated_updates["new_cities_add_by_region"],
        "cities_remove_by_region": final_consolidated_updates["cities_remove_by_region"],
        "itinerary_experience_updates": req.itinerary_experience_updates,
        "new_experiences_by_city": final_consolidated_updates["new_experiences_by_city"],
        "remove_experiences_by_city": final_consolidated_updates["remove_experiences_by_city"],
    }
    #print(f"DEBUG: Payload for manage_day_wise_itinerary: {payload}")
    microservice_response = await call_microservice(
        "http://0.0.0.0:8007/manage_day_wise_itinerary",
        payload=payload
    )
    #print(microservice_response)
    await save_user_state(req.user_id, 'raw_itinerary_response', microservice_response.get('raw_day_wise'))
    await save_user_state(req.user_id, 'ideal_route_object', microservice_response.get('ideal_route_object'))
    return ManageDayWiseItineraryResponse(
        user_id=req.user_id,
        summarized_day_wise=microservice_response.get('summarized_day_wise')
    )


# ---------------------------
# 4. Get Updated State Endpoint
# ---------------------------
@app.post("/get_updated_state", response_model=GetUpdatedStateResponse)
async def get_updated_state(req: GetUpdatedStateRequest):
    print("DEBUG: /get_updated_state endpoint called.")
    state = get_user_state(req.user_id)
    if not state:
        print(f"INFO: No state found for user_id: {req.user_id}. Creating a fresh state.")
        state = await create_fresh_state(req.user_id)
    print(f"DEBUG: Returning current state for user_id {req.user_id}")
    #print(state.get('ideal_route_object'))
    return GetUpdatedStateResponse(
        user_id=req.user_id,
        raw_experience_response=state.get('raw_experience_response'),
        raw_itinerary_response=state.get('raw_itinerary_response'),
        ideal_route_object = state.get('ideal_route_object')
    )


# --- Uvicorn Server Runner ---
if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8005)