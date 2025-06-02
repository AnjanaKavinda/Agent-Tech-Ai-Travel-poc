from fastapi import FastAPI, HTTPException, status
from pydantic import BaseModel, ConfigDict
import os
import logging
from typing import List, Optional, Dict, Any
from datetime import time

from shared.utils.logging import setup_logging
# The original PointOfInterest import is commented out as it's replaced by new models
# from shared.schemas.itinerary import PointOfInterest

# Setup logging for the application
setup_logging()
logger = logging.getLogger(__name__)

# Initialize FastAPI app
app = FastAPI()

# Retrieve API keys from environment variables
TRIPADVISOR_API_KEY = os.getenv("TRIPADVISOR_API_KEY")
GOOGLE_PLACES_API_KEY = os.getenv("GOOGLE_PLACES_API_KEY")

# --- Request Models based on PDF  ---
class ProximityLocation(BaseModel):
    """
    Represents a geographical point of interest for activity proximity search.
    """
    latitude: float # The geographical latitude of the point of interest. 
    longitude: float # The geographical longitude of the point of interest. 
    location_name: Optional[str] = None # A descriptive name for the point of interest (e.g., "Eiffel Tower", "City Center").

class Location(BaseModel):
    """
    Represents a single city for which to get sightseeing recommendations.
    """
    city: str # The name of the city or region for which to get sightseeing activities (e.g., "Paris", "Kyoto").
    proximity: Optional[List[ProximityLocation]] = None # A list of geographical points of interest within the city. Activities will be prioritized based on their proximity to these locations.

class UserPreferencesSightseeing(BaseModel):
    """
    A flexible set of user-defined preferences for sightseeing search, interpreted dynamically by an LLM backend.
    """
    model_config = ConfigDict(extra='allow') # Allows arbitrary additional fields as per PDF 

    interests: Optional[List[str]] = None # Specific themes or types of attractions the user is interested in (e.g., "art", "history", "nature", "shopping", "food").
    pace: Optional[str] = None # The desired pace of activities (e.g., "relaxed", "moderate", "fast").
    must_visit: Optional[List[str]] = None # Specific attractions or landmarks that must be included in the recommendations. 
    avoid_crowds: Optional[bool] = None # If true, the API will attempt to suggest popular attractions during less crowded times or offer alternatives. 
    travel_method: Optional[str] = None # Preferred mode of transport between attractions (e.g., "walking", "public transport", "taxi"). 

class SightseeingSuggestRequest(BaseModel):
    """
    The main request body for searching sightseeing recommendations.
    """
    locations: List[Location] # A list of cities for which to get sightseeing recommendations. 
    user_preferences: Optional[UserPreferencesSightseeing] = None # A flexible set of user-defined preferences that guide the recommendation and curation process.

# --- Response Models based on PDF  ---
class OpenHours(BaseModel):
    """
    Object detailing the opening hours for each day of the week
    """
    Monday: Optional[str] = None
    Tuesday: Optional[str] = None
    Wednesday: Optional[str] = None
    Thursday: Optional[str] = None
    Friday: Optional[str] = None
    Saturday: Optional[str] = None
    Sunday: Optional[str] = None

class ActivityDetails(BaseModel):
    """
    Additional unique activity-related information.
    """
    ticket_booking_required: Optional[bool] = None # Indicates if advance ticket booking is mandatory.
    audio_guide_available: Optional[bool] = None # Indicates if audio guide is available.
    cafe_on_site: Optional[bool] = None # Indicates if a cafe is on site.
    average_visit_duration_minutes: Optional[int] = None # Average time visitors spend at the attraction.
    price_range_usd: Optional[str] = None # Price range for admission (e.g., "$$", "$").
    notes: Optional[str] = None # Any additional relevant notes or tips for the activity.
    best_time_to_visit: Optional[str] = None # Suggestions for optimal visiting times to avoid crowds or for best experience.
    mass_times_available: Optional[bool] = None # Specific to religious sites, indicates if mass times are available.
    gift_shop_on_site: Optional[bool] = None # Indicates if a gift shop is on site.
    security_check_time_minutes: Optional[int] = None # Estimated time for security checks.
    historical_context_tours: Optional[bool] = None # Indicates if tours focusing on historical context are available.
    guided_tours_available: Optional[bool] = None # Indicates if guided tours are available.
    underground_access_available: Optional[bool] = None # Specific to sites like the Colosseum, indicates if underground access is an option.
    exhibition_themes: Optional[List[str]] = None # Themes of current exhibitions.

class Activity(BaseModel):
    """
    Detailed information for a single activity recommendation.
    """
    name: str # Activity name (e.g., "Louvre Museum").
    rating: Optional[float] = None # Rating out of 5.
    open_hours: Optional[OpenHours] = None # Object detailing the opening hours for each day of the week.
    description: Optional[str] = None # Additional details about the activity.
    address: Optional[str] = None # The full street address of the activity.
    latitude: Optional[float] = None # Geolocation latitude.
    longitude: Optional[float] = None # Geolocation longitude.
    Maps_url: Optional[str] = None # A URL to the activity's location on Google Maps.
    website_url: Optional[str] = None # URL to the activity's official website or main business page.
    phone_number: Optional[str] = None # The activity's contact phone number in international format.
    details: Optional[ActivityDetails] = None # Additional unique activity-related information.

class RecommendedActivitiesPerLocation(BaseModel):
    """
    Container for activity results for a specific city.
    """
    city: str # The city name.
    activities: List[Activity] # List of recommended activities for the city.

class SightseeingSuggestResponse(BaseModel):
    """
    The main response body for sightseeing recommendations.
    """
    recommended_activities_per_location: List[RecommendedActivitiesPerLocation] # Contains one entry for each input city.

# --- FastAPI Endpoint ---
@app.post("/suggest", response_model=SightseeingSuggestResponse, summary="Retrieve Sightseeing Recommendations")
async def suggest_sightseeing(request: SightseeingSuggestRequest):
    """
    Provides curated recommendations for points of interest and activities within specified locations.
    This API leverages an advanced LLM-powered backend to interpret diverse user preferences and
    integrate with various third-party APIs. The output intelligently groups activities by city to
    facilitate practical exploration and personalized travel planning.
    """
    logger.info(f"Suggesting sightseeing for locations: {[loc.city for loc in request.locations]}")

    # Check for API keys for mock data fallback
    if not TRIPADVISOR_API_KEY and not GOOGLE_PLACES_API_KEY:
        logger.warning("TripAdvisor/Google Places API keys not configured. Returning mock data based on PDF structure.")

        # Construct mock data based on the PDF's example response for Paris
        mock_activities_paris = [
            Activity(
                name="Louvre Museum",
                rating=4.7,
                open_hours=OpenHours(
                    Monday="09:00 - 18:00",
                    Tuesday="Closed",
                    Wednesday="09:00 - 21:45",
                    Thursday="09:00 - 18:00",
                    Friday="09:00 - 21:45",
                    Saturday="09:00 - 18:00",
                    Sunday="09:00 - 18:00"
                ),
                description="World's largest art museum, home to the Mona Lisa.",
                address="Rue de Rivoli, 75001 Paris, France",
                latitude=48.8606,
                longitude=2.3376,
                Maps_url="https://maps.google.com/?q=Louvre+Museum",
                website_url="https://www.louvre.fr/en/",
                phone_number="+33 1 40 20 50 50",
                details=ActivityDetails(
                    ticket_booking_required=True,
                    audio_guide_available=True,
                    cafe_on_site=True,
                    average_visit_duration_minutes=180,
                    price_range_usd="$$",
                    notes="Consider booking tickets online in advance to avoid long queues, especially during peak season."
                )
            ),
            Activity(
                name="Eiffel Tower",
                rating=4.8,
                open_hours=OpenHours(
                    Monday="09:00 - 23:45", Tuesday="09:00 - 23:45", Wednesday="09:00 - 23:45",
                    Thursday="09:00 - 23:45", Friday="09:00 - 23:45", Saturday="09:00 - 23:45",
                    Sunday="09:00 - 23:45"
                ),
                description="Iconic wrought-iron lattice tower on the Champ de Mars in Paris.",
                address="Champ de Mars, 5 Av. Anatole France, 75007 Paris, France",
                latitude=48.8584,
                longitude=2.2945,
                Maps_url="https://maps.google.com/?q=Hotel+Le+Paris1",
                website_url="https://www.toureiffel.paris/en",
                phone_number="+33 892 70 12 39",
                details=ActivityDetails(
                    ticket_booking_required=True,
                    average_visit_duration_minutes=120,
                    price_range_usd="$$$",
                    notes="Book tickets well in advance. Consider visiting early morning or late evening to avoid crowds."
                )
            )
        ]

        mock_activities_rome = [
            Activity(
                name="Colosseum",
                rating=4.7,
                open_hours=OpenHours(
                    Monday="08:30 - 19:00", Tuesday="08:30 - 19:00", Wednesday="08:30 - 19:00",
                    Thursday="08:30 - 19:00", Friday="08:30 - 19:00", Saturday="08:30 - 19:00",
                    Sunday="08:30 - 19:00"
                ),
                description="Ancient Roman amphitheatre, iconic symbol of Rome.",
                address="Piazza del Colosseo, 1, 00184 Roma RM, Italy",
                latitude=41.8902,
                longitude=12.4922,
                Maps_url="https://maps.google.com/?q=Petit+Dejeuner+Paris",
                website_url="https://colosseo.it/en/",
                phone_number="+39 06 39967700",
                details=ActivityDetails(
                    ticket_booking_required=True,
                    audio_guide_available=True,
                    guided_tours_available=True,
                    underground_access_available=True,
                    average_visit_duration_minutes=90,
                    price_range_usd="$$",
                    notes="Tickets often sell out; book online in advance."
                )
            )
        ]

        response_activities: List[RecommendedActivitiesPerLocation] = []
        for location_request in request.locations:
            if location_request.city.lower() == "paris":
                response_activities.append(RecommendedActivitiesPerLocation(city="Paris", activities=mock_activities_paris))
            elif location_request.city.lower() == "rome":
                response_activities.append(RecommendedActivitiesPerLocation(city="Rome", activities=mock_activities_rome))
            else:
                # For any other city, return empty activities list
                response_activities.append(RecommendedActivitiesPerLocation(city=location_request.city, activities=[]))

        return SightseeingSuggestResponse(recommended_activities_per_location=response_activities)

    try:
        # This is where the actual calls to third-party APIs and LLM integration would go.
        # The logic would need to:
        # 1. Iterate through each `Location` in `request.locations`.
        # 2. For each city, use `location.proximity` and `request.user_preferences`
        #    to construct queries for external APIs (e.g., TripAdvisor, Google Places)
        #    and to guide the LLM's interpretation of preferences.
        # 3. Call external APIs to get raw attraction data.
        # 4. Leverage the LLM to interpret complex `user_preferences` and filter/rank results
        # 5. Construct `Activity` objects from the API responses, including `open_hours`
        # 6. Populate the `activities` list within `RecommendedActivitiesPerLocation` for each city.

        pois_found: List[RecommendedActivitiesPerLocation] = [] # Placeholder for actual data

        for loc_request in request.locations:
            logger.info(f"Processing sightseeing for city: {loc_request.city}")
            
            # Placeholder for actual API calls and data processing
            # For demonstration, we'll return an empty list for real API path
            city_activities: List[Activity] = [] 
            pois_found.append(RecommendedActivitiesPerLocation(city=loc_request.city, activities=city_activities))

        logger.info("Successfully fetched sightseeing data (real API integration placeholder).")
        return SightseeingSuggestResponse(recommended_activities_per_location=pois_found)
    except Exception as e:
        logger.error(f"Error suggesting sightseeing: {e}", exc_info=True)
        # 500 Internal Server Error: Backend error or third-party API failure.
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=f"Sightseeing suggestion failed: {e}")

# --- Uvicorn Server Runner ---
if __name__ == "__main__":
    import uvicorn
    # To run this file: uvicorn your_module_name:app --reload --port 8007
    # Replace 'your_module_name' with the actual name of this Python file (e.g., main or api)
    uvicorn.run(app, host="0.0.0.0", port=8007)