from pydantic import BaseModel
from typing import List, Optional, Any, Dict

# ---------------------------
# 1. Suggest Experience
# ---------------------------
class SuggestExperienceRequest(BaseModel):
    user_id: str
    queries: List[str]

class SuggestExperienceResponse(BaseModel):
    user_id: str
    results: Dict[str, Any]

# ---------------------------
# 2. Plan Experience
# ---------------------------
class PlanExperienceRequest(BaseModel):
    user_id: str
    user_preferences: Optional[List[str]]
    considerations: Optional[List[str]]
    add_experiences: Optional[List[str]]
    remove_experiences_ids: Optional[List[str]]
    add_countries: Optional[List[str]]
    remove_countries_ids: Optional[List[str]]
    add_regions: Optional[List[str]]
    remove_regions_ids: Optional[List[str]]
    add_cities: Optional[List[str]]
    remove_cities_ids: Optional[List[str]]


class PlanExperienceResponse(BaseModel):
    user_id: str
    summarized_experience_response: Any

class PlanExperienceMicroserviceResponse(BaseModel):
    user_id: str
    raw_experience_response: Any
    summarized_experience_response: Any

# ---------------------------
# 3. Manage Day-Wise Itinerary
# ---------------------------
class ManageDayWiseItineraryRequest(BaseModel):
    user_id: str
    user_starting_location: Optional[List[str]]
    considerations: Optional[List[str]]
    itinerary_country_updates: Optional[List[str]]
    itinerary_region_updates: Optional[List[str]]
    itinerary_city_updates: Optional[List[str]]
    itinerary_experience_updates: Optional[List[str]]




class ManageDayWiseItineraryResponse(BaseModel):
    user_id: str
    summarized_day_wise: Any

class ManageDayWiseItineraryMicroserviceResponse(BaseModel):
    user_id: str
    raw_itinerary_response: Any
    summarized_day_wise: Any

# ---------------------------
# 4. Get Updated State
# ---------------------------
class GetUpdatedStateResponse(BaseModel):
    user_id: str
    raw_experience_response: Optional[Any]
    raw_itinerary_response: Optional[Any]
    ideal_route_object: Optional[Any]


class GetUpdatedStateRequest(BaseModel):
    user_id: str