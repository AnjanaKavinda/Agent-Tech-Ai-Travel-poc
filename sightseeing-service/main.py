from fastapi import FastAPI, HTTPException, status
from pydantic import BaseModel
from typing import Optional, List, Dict, Union, Any
from test_funsc import *
import time
import json

# --- FastAPI Application Instance ---
app = FastAPI(
    title="Sightseeing Agent API (Powered by Gemini)",
    description="API for a sightseeing agent to find attractions and provide structured responses",
    version="1.0.0"
)



class SuggestExperienceRequest(BaseModel):
    user_id: str
    queries: List[str]

class SuggestExperienceResponse(BaseModel):
    user_id: str
    results: Dict[str, Any]



class DetailedExperiencesAgentResponse(BaseModel):

    user_id: str
    raw_response: Any
    summarized_response: Any
    updates: Any


class DetailedExperiencesRequest(BaseModel):
    user_id: str
    user_preferences: List[str]
    considerations: Optional[List[str]]
    add_experiences: Optional[List[str]]
    remove_experiences_ids: Optional[List[str]]
    add_countries: Optional[List[str]]
    remove_countries_ids: Optional[List[str]]
    add_regions: Optional[List[str]]
    remove_regions_ids: Optional[List[str]]
    add_cities: Optional[List[str]]
    remove_cities_ids: Optional[List[str]]

global_user_states = {}




@app.post("/suggest_experiences", response_model=SuggestExperienceResponse)
async def suggest_experiences(request: SuggestExperienceRequest) -> SuggestExperienceResponse:
    """
    THIS IS A BASIC PLACEHOLDER ENDPOINT FOR TESTING
    """
    print(" suggest_experiences call ")
    user_id = request.user_id
    queries = request.queries
    try:
        resposne = sugget_llm_test(queries)
        #print(resposne)
        print(" suggest_experiences end ")
        response = SuggestExperienceResponse(
            user_id=user_id,
            results=resposne)
        return response


    except Exception as e:
        print(f"An unexpected error occurred during Gemini API call or processing: {e}")
        raise HTTPException(status_code=500, detail=f"Internal server error: {str(e)}")
    
@app.post("/plan_experiences", response_model=DetailedExperiencesAgentResponse)
async def plan_experiences(request: DetailedExperiencesRequest) -> DetailedExperiencesAgentResponse:
    """
    THIS IS A BASIC PLACEHOLDER ENDPOINT FOR TESTING
    """
    print(f"Received request from user: {request}")
    user_id = request.user_id
    user_preferences = request.user_preferences
    considerations = request.considerations
    add_experiences = request.add_experiences
    remove_experiences_ids = request.remove_experiences_ids
    add_countries = request.add_countries
    remove_countries_ids = request.remove_countries_ids
    add_regions = request.add_regions
    remove_regions_ids = request.remove_regions_ids
    add_cities = request.add_cities
    remove_cities_ids = request.remove_cities_ids

    # --- User State Management ---
    if user_id not in global_user_states:
        print("new user")
        global_user_states[user_id] = {
            "sample_experience_data": [] }
    else:
        print("old user")
    user_state = global_user_states[user_id]
    sample_experience_data = user_state["sample_experience_data"]



    try:
        print("plan_experiences  call  1 ")
        updated_sample_experience_data = run_llm_test(sample_experience_data, user_preferences, considerations,
                 add_experiences, remove_experiences_ids,
                 add_countries, remove_countries_ids,
                 add_regions, remove_regions_ids,
                 add_cities, remove_cities_ids)
        
        fixed_location_experiences, experience_ids = find_fixed_location_experiences(updated_sample_experience_data)

        id_to_coords = get_id_to_coords(experience_ids, fixed_location_experiences)

        # Call the function to update the data
        updated_sample_experience_data = update_experience_coordinates(updated_sample_experience_data, id_to_coords)


        # Call the function to add random images fields
        updated_sample_experience_data = add_random_experience_data(updated_sample_experience_data)


        #print(updated_sample_experience_data)
        # parse the response and consturct the  summarized_response
        summarized_response = strip_ids_and_coordinates(updated_sample_experience_data)
        print("plan_experiences  call  2 ")

        # find out the updates. which are used by itinerary microservice
        updates =  diff_experiences_data(sample_experience_data, updated_sample_experience_data)

        # save back
        user_state["sample_experience_data"] = updated_sample_experience_data
        global_user_states[user_id] = user_state
        print("plan_experiences  call  3 ")
        
        print(json.dumps(updated_sample_experience_data, indent=4))
        response = DetailedExperiencesAgentResponse(
            user_id=user_id,
            raw_response=updated_sample_experience_data,
            summarized_response=summarized_response,
            updates = updates
        )
        #print(response)
        return response


    except Exception as e:
        print(f"An unexpected error occurred during Gemini API call or processing: {e}")
        raise HTTPException(status_code=500, detail=f"Internal server error: {str(e)}")

# --- Uvicorn Server Runner ---
if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8006)
