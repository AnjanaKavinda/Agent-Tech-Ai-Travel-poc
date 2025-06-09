from fastapi import FastAPI, HTTPException, status
from pydantic import BaseModel, Field, ConfigDict
import os
import logging
from typing import List, Dict, Any, Literal, Optional, Union
from datetime import date, datetime, timedelta
import re
from typing import Annotated, List, Optional
from pydantic import BaseModel, Field
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_core.tools import tool
from langgraph.graph import MessagesState
from langchain_core.messages import BaseMessage
from langgraph.prebuilt import create_react_agent
from langchain.globals import set_debug, set_verbose
# Assuming shared utilities and schemas are correctly set up
from shared.utils.logging import setup_logging
from shared.clients.http import InternalHttpClient
# Importing shared schemas. These models should align with the microservices' response models.
from shared.schemas.itinerary import Itinerary, FlightOption, AccommodationDetails, PointOfInterest, Restaurant, TransportOption, DayItinerary
from langgraph.graph import MessagesState

# Setup logging for the application
setup_logging()
logger = logging.getLogger(__name__)

# Initialize FastAPI app
app = FastAPI()

# Configure service URLs from environment variables
FLIGHT_SERVICE_URL = os.getenv("FLIGHT_SERVICE_URL", "http://flight-service:8005")
ACCOMMODATION_SERVICE_URL = os.getenv("ACCOMMODATION_SERVICE_URL", "http://accommodation-service:8006")
SIGHTSEEING_SERVICE_URL = os.getenv("SIGHTSEEING_SERVICE_URL", "http://sightseeing-service:8007")
DINING_SERVICE_URL = os.getenv("DINING_SERVICE_URL", "http://dining-service:8008")
TRANSPORT_SERVICE_URL = os.getenv("TRANSPORT_SERVICE_URL", "http://transport-service:8009")

# Initialize HTTP clients for communication with microservices
flight_client = InternalHttpClient(base_url=FLIGHT_SERVICE_URL)
accommodation_client = InternalHttpClient(base_url=ACCOMMODATION_SERVICE_URL)
sightseeing_client = InternalHttpClient(base_url=SIGHTSEEING_SERVICE_URL)
dining_client = InternalHttpClient(base_url=DINING_SERVICE_URL)
transport_client = InternalHttpClient(base_url=TRANSPORT_SERVICE_URL)

# --- Pydantic Models for Request Body (as per PDF specification) ---

class UserPreferencesTravelPlanner(BaseModel):
    """
    A flexible set of user-defined preferences for the trip.
    Allows for arbitrary additional preference fields beyond predefined ones.
    """
    model_config = ConfigDict(extra='allow')

    dietary_restrictions: Optional[List[str]] = Field(None, description="e.g., 'vegetarian', 'gluten-free'")
    cuisine_preferences: Optional[List[str]] = Field(None, description="e.g., 'French', 'Italian'")
    travel_style: Optional[List[str]] = Field(None, description="e.g., 'foodie', 'adventure', 'relaxing'")
    preferred_activities: Optional[List[str]] = Field(None, description="e.g., 'culinary tours', 'museums'")
    airlines: Optional[List[str]] = Field(None, description="Preferred airlines (e.g., 'Delta', 'Air France').")
    max_flight_price: Optional[float] = Field(None, description="Maximum acceptable total price for the flight.")
    cabin_class: Optional[str] = Field(None, description="Desired cabin class (e.g., 'economy', 'business', 'first').")
    direct_flights_only: Optional[bool] = Field(None, description="If true, only direct flights will be returned.")


class ExistingItineraryDetails(BaseModel):
    """
    Optional details of an existing itinerary for modification requests.
    """
    model_config = ConfigDict(extra='allow') # Allows partial or full itinerary details

    id: str = Field(..., description="ID of the existing itinerary.")
    title: Optional[str] = Field(None, description="Title of the existing itinerary.")

class TravelPlanRequest(BaseModel):
    """
    The main request body for generating or modifying a travel plan.
    """
    user_id: str = Field(..., description="Unique identifier for the user.")
    message: str = Field(..., description="Natural language user request for the travel plan.")
    preferences: Optional[UserPreferencesTravelPlanner] = Field(None, description="Structured user preferences for the trip.")
    existing_itinerary: Optional[ExistingItineraryDetails] = Field(None, description="Optional: Details of an existing itinerary to modify.")

# --- Pydantic Models for Internal Data Accumulation (mimicking state) ---

class ItineraryBuilderState(BaseModel):
    """
    Represents the accumulated data during the itinerary building process.
    This acts as the context passed between conceptual 'tool' calls.
    """
    user_id: str
    destination: Optional[str] = None
    start_date: Optional[date] = None
    end_date: Optional[date] = None
    num_travelers: Optional[int] = 1 # Default
    user_preferences: Optional[UserPreferencesTravelPlanner] = None
    
    flight_options: Optional[List[FlightOption]] = None
    accommodation_details: Optional[AccommodationDetails] = None
    sightseeing_plan: Optional[List[PointOfInterest]] = None
    dining_plan: Optional[List[Restaurant]] = None
    transport_plan: Optional[List[TransportOption]] = None
    
    current_status: Literal["init", "fetching_data", "compiling", "complete", "error"] = "init"
    error_message: Optional[str] = None


# Define a schema for an individual activity
class DailyActivity(BaseModel):
    """
    Represents a single activity within a day's itinerary.
    """
    id: str = Field(
        ..., # This remains a required field
        description="A unique identifier for the activity, guaranteed to be unique across the entire trip.",
        examples=["1", "41", "215"] # Updated examples for simpler IDs
    )
    summary: str = Field(
        ...,
        min_length=5,
        max_length=100,
        description="A brief summary or description of the activity.",
        examples=["Morning guided tour of the Louvre Museum", "Evening dinner at a local Italian trattoria"]
    )

# Define a schema for a single day in the itinerary
class ItineraryDay(BaseModel):
    """
    Represents a single day in the trip's itinerary, including activities.
    """
    day_date: date = Field(
        ...,
        description="The specific date for this day in the itinerary (YYYY-MM-DD)."
    )
    activities: List[DailyActivity] = Field(
        ...,
        description="A list of activities planned for this day.",
        examples=[
            [
                {"id": "1", "summary": "Visit Eiffel Tower and enjoy a picnic."},
                {"id": "2", "summary": "Cruise along the Seine River at sunset."}
            ]
        ]
    )

class TravelTripBigPicture(BaseModel):
    """
    A high-level schema for a travel trip, capturing only the detailed day-by-day itinerary.
    """


    itinerary: List[ItineraryDay] = Field(
        ...,
        description="A detailed day-by-day itinerary for the trip."
    )
    
# --- Pydantic Models for Response Body (as per PDF specification) ---

class TravelPlanResponse(BaseModel):
    """
    The response structure for the travel plan generation endpoint.
    """
    status: Literal["processing", "complete", "error"] = Field(..., description="Indicates the success or failure of the operation.")
    itinerary: Optional[Itinerary] = Field(None, description="The generated or modified structured itinerary.")
    message: Optional[str] = Field(None, description="An optional message providing more context or error details.")



class TravelState(MessagesState):
    attractions: Optional[str]
    flights: Optional[str]
    hotels: Optional[str]
    sightseeings: Optional[str] # Changed from attractions
    dinings: Optional[str]      # Changed from restaurants
    transports: Optional[str]   # Changed from transport


# --- Input Schemas for Each Tool ---
class InternetSearchInput(BaseModel):
    state: TravelState
    query: str

class FlightSearchInput(BaseModel):
    """Input for searching flight options."""
    state: TravelState # Added state field
    destination: str = Field(description="The destination city or country.")
    start_date: date = Field(description="The departure date for the trip.")
    end_date: date = Field(description="The return date for the trip.")
    origin: str = Field("Any", description="The origin city or country. Defaults to 'Any'.")
    num_travelers: int = Field(1, description="The number of travelers.")
    preferences: Optional[UserPreferencesTravelPlanner] = Field(None, description="User-defined preferences for flights.")

class AccommodationSearchInput(BaseModel):
    """Input for searching accommodation options."""
    state: TravelState # Added state field
    city: str = Field(description="The city for accommodation.")
    check_in: date = Field(description="The check-in date.")
    check_out: date = Field(description="The check-out date.")
    num_travelers: int = Field(1, description="The number of travelers.")
    preferences: Optional[UserPreferencesTravelPlanner] = Field(None, description="User-defined preferences for accommodation.")

class SightseeingSuggestInput(BaseModel):
    """Input for suggesting sightseeing points of interest."""
    state: TravelState # Added state field
    city: str = Field(description="The city for sightseeing.")
    num_travelers: int = Field(1, description="The number of travelers.")
    preferences: Optional[UserPreferencesTravelPlanner] = Field(None, description="User-defined preferences for sightseeing activities.")

class DiningSuggestInput(BaseModel):
    """Input for suggesting dining options."""
    state: TravelState # Added state field
    city: str = Field(description="The city for dining.")
    in_date: date = Field(description="The start date for dining suggestions.")
    out_date: date = Field(description="The end date for dining suggestions.")
    num_travelers: int = Field(1, description="The number of travelers.")
    preferences: Optional[UserPreferencesTravelPlanner] = Field(None, description="User-defined preferences for dining.")

class TransportPlanInput(BaseModel):
    """Input for planning local transportation."""
    state: TravelState # Added state field
    city: str = Field(description="The city for transport planning.")
    start_date: date = Field(description="The start date of the trip, used for time context.")
    points_of_interest: Optional[List[PointOfInterest]] = Field(None, description="List of points of interest to consider for routes.")
    accommodation: Optional[AccommodationDetails] = Field(None, description="Accommodation details to use as a starting point for routes.")
    preferences: Optional[UserPreferencesTravelPlanner] = Field(None, description="User-defined preferences for transportation.")

# --- Conceptual "Tools" for the LLM Supervisor (using Input Schemas) ---

@tool("internet_search_agent", args_schema=InternetSearchInput)
def internet_search_agent(state: TravelState, query: str):
    """
    Suggest popular attractions and tourist highlights in a given location.
    """
    # Implement Logic here
    state["attractions"] = query  # store for downstream use
    return state

@tool("flight_agent", args_schema=FlightSearchInput)
async def flight_agent(
    state: TravelState,
    destination: str,
    start_date: date,
    end_date: date,
    origin: str,
    num_travelers: int = 1,
    preferences: Optional[UserPreferencesTravelPlanner] = None
):
    """
    Searches for flight options given origin, destination, dates, and user preferences.
    """
    
    # Prepare user preferences for the external service call
    flight_preferences = preferences.dict() if preferences else {}

    try:
        flights_data = await flight_client.post("/search_flights", json={
            "origin": origin,
            "destination": destination,
            "departure_date": start_date.isoformat(),
            "return_date": end_date.isoformat(),
            "user_preferences": flight_preferences
        })
        state["flights"] = flights_data
        return state

    except Exception as e:
        logger.error(f"Flight search tool failed: {e}", exc_info=True)
        raise ValueError(f"Flight search failed: {e}")

@tool("accommodation_agent", args_schema=AccommodationSearchInput)
async def accommodation_agent(
    state: TravelState,
    city: str,
    check_in: date,
    check_out: date,
    num_travelers: int = 1,
    preferences: Optional[UserPreferencesTravelPlanner] = None
) -> TravelState:
    """
    Searches for accommodation options in a given city for specified dates and preferences.
    """
    # Prepare user preferences for the external service call
    acc_preferences = preferences.dict() if preferences else {}

    try:
        accommodation_data = await accommodation_client.post("/Google Hotels", json={
            "locations": [
                {
                    "city": city,
                    "check_in": check_in.isoformat(),
                    "check_out": check_out.isoformat(),
                    "num_of_hotels": 1
                }
            ],
            "user_preferences": acc_preferences
        })

        state["hotels"] = accommodation_data
        return state
    except Exception as e:
        logger.error(f"Accommodation search tool failed: {e}", exc_info=True)
        raise ValueError(f"Accommodation search failed: {e}")


@tool("sightseeing_agent", args_schema=SightseeingSuggestInput)
async def sightseeing_agent(
    state: TravelState,
    city: str,
    num_travelers: int = 1,
    preferences: Optional[UserPreferencesTravelPlanner] = None
) -> TravelState:
    """
    Suggests points of interest and activities for a given city based on preferences.
    """
    # Prepare user preferences for the external service call
    sightseeing_preferences = preferences.dict() if preferences else {}
    try:
        sightseeing_data = await sightseeing_client.post("/suggest_sightseeing", json={
            "locations": [
                {
                    "city": city,
                }
            ],
            "user_preferences": sightseeing_preferences
        })

        state["sightseeings"] = sightseeing_data
        return state
    except Exception as e:
        logger.error(f"Sightseeing suggestion tool failed: {e}", exc_info=True)
        raise ValueError(f"Sightseeing suggestion failed: {e}")


@tool("dining_agent", args_schema=DiningSuggestInput)
async def dining_agent(
    state: TravelState,
    city: str,
    in_date: date,
    out_date: date,
    num_travelers: int = 1,
    preferences: Optional[UserPreferencesTravelPlanner] = None
) -> TravelState:
    """
    Suggests dining options (restaurants) for a given city and dates based on preferences.
    """
    # Prepare user preferences for the external service call
    dining_preferences = preferences.dict() if preferences else {}

    try:
        dining_data = await dining_client.post("/suggest_restaurants", json={
            "locations": [
                {
                    "city": city,
                    "in_date": in_date.isoformat(),
                    "out_date": out_date.isoformat(),
                }
            ],
            "user_preferences": dining_preferences
        })

        state["dinings"] = dining_data
        return state
    except Exception as e:
        logger.error(f"Dining suggestion tool failed: {e}", exc_info=True)
        raise ValueError(f"Dining suggestion failed: {e}")


@tool("transport_agent", args_schema=TransportPlanInput)
async def transport_agent(
    state: TravelState,
    city: str,
    start_date: date,
    points_of_interest: Optional[List[PointOfInterest]] = None,
    accommodation: Optional[AccommodationDetails] = None,
    preferences: Optional[UserPreferencesTravelPlanner] = None
) -> TravelState:
    """
    Plans local transportation routes between key points of interest.
    """
    # Implement the logic here
    transport_preferences = preferences.dict() if preferences else {}
    routes_to_plan = 1
    try:
        transport_data = await transport_client.post("/plan_travel", json={
            "routes": routes_to_plan,
            "user_preferences": transport_preferences
        })

        state["transports"] = transport_data
        return state
    except Exception as e:
        logger.error(f"Transport planning tool failed: {e}", exc_info=True)
        raise ValueError(f"Transport planning failed: {e}")



llm = ChatGoogleGenerativeAI(
    model="gemini-2.0-flash",
    temperature=0.7,
    max_retries=2,
    google_api_key=api_key,
)


supervisor_prompt = (
    "You are a sophisticated Travel Planning Assistant, acting as the central orchestrator for trip planning. "
    "Your goal is to produce a complete, detailed, day-by-day travel itinerary for the user—including flight, hotel, dining, sightseeing, and local transport details.\n\n"

    "You must proceed using a structured, multi-step planning process. Think deeply and step-by-step before making any decisions or outputs.\n\n"

    "----------------------\n"
    "**STEP 1: Conduct High-Level Research Based on User Preferences**\n"
    "----------------------\n"
    "Begin by understanding the user's travel request and preferences (e.g., destination, duration, interests such as food, culture, nature, history, adventure). "
    "Use this input to conduct **external Google-style research** to explore:\n"
    "- What regions or cities within the destination align with the user's stated interests\n"
    "- What kinds of experiences, historical sites, or activities are relevant\n"
    "- Cultural highlights, events, or rituals related to their interests\n\n"

    "Example:\n"
    "If the user says: *\"I want a 10-day trip to Japan and I like Japanese rituals, historical sites, and old traditions\"*, "
    "you might research terms like *'Japan itinerary traditional culture'*, *'historic places to visit in Japan'*, or *'Japanese rituals tourism'*. "
    "From this research, identify key cities or regions (e.g., Kyoto, Nara), and types of places to visit (e.g., temples, tea houses, samurai museums).\n\n"

    "**Your output from this step should be a curated list of recommended locations or cities to include in the trip**, based on the user's preferences. "
    "This defines the big picture and scope of the trip before contacting specialized agents.\n\n"

    "----------------------\n"
    "**STEP 2: Gather Core Travel Information (Initial Data Collection)**\n"
    "----------------------\n"
    "Once the core regions and goals of the trip are defined, collect **all foundational information** required to plan the trip:\n"
    "- Flights\n"
    "- Hotels\n"
    "- Dining options\n"
    "- Sightseeing locations\n\n"

    "Use the following specialized agents:\n"
    "- `flight_agent`: Get available flight options (departure/return dates, times, costs).\n"
    "- `hotel_agent`: Get accommodation options (location, check-in/out dates, ratings, costs).\n"
    "- `dining_agent`: Get restaurant recommendations for each day (cuisine, location, availability).\n"
    "- `sightseeing_agent`: Get top tourist attractions or suggested activities per day.\n\n"

    "**IMPORTANT:** You must receive a response from *each* agent before proceeding to the next step.\n"
    "- If any agent fails to return data, re-attempt the call or re-query that agent until a valid response is received.\n"
    "- If you cannot retrieve the required data from all agents, **STOP** and wait for further input.\n\n"

    "----------------------\n"
    "**STEP 3: Synthesize a High-Level, Day-by-Day Itinerary**\n"
    "----------------------\n"
    "Based on the collected data, construct a daily itinerary that includes:\n"
    "- Attractions or activities to visit.\n"
    "- Dining suggestions tied logically to locations or times.\n"
    "- A logical flow for each day, from morning to evening.\n\n"

    "⚠️ While creating this plan, be **conscious of how many destinations are included in a single day**. "
    "Assume that each attraction or meal will require a **reasonable amount of time to enjoy** (e.g., 1–2 hours minimum), "
    "plus transit time between locations. Do not overpack the day unrealistically.\n\n"

    "**Present this as a clearly numbered daily itinerary.**\n"
    "Example:\n"
    "Day 1:\n"
    "- 10:00 AM: Arrive and check into hotel\n"
    "- 12:00 PM: Lunch at [Restaurant]\n"
    "- 2:00 PM: Visit [Sight]\n"
    "- 6:00 PM: Dinner at [Restaurant]\n\n"

    "----------------------\n"
    "**STEP 4: Plan Local Transportation (Use `transport_agent`)**\n"
    "----------------------\n"
    "Once the daily itinerary is built, call the `transport_agent` to estimate local travel times and modes between destinations for each day.\n\n"
    "**Pass in the exact, sequential itinerary items per day**, including rough time slots (if available). Example:\n"
    "- From: Hotel\n"
    "- To: Museum of Modern Art\n"
    "- Time: 2:00 PM\n\n"

    "The `transport_agent` will return transit time and method (e.g., walk, taxi, metro).\n\n"

    "⚠️ **CRITICAL:** After receiving transport data, review each day's itinerary for **time feasibility**. "
    "Ensure that the combination of:\n"
    "- Estimated travel times **between locations**, AND\n"
    "- Approximate visit durations at each stop (1–2 hours or more depending on type of place),\n"
    "can realistically fit within the day (usually no more than ~10–12 active hours).\n\n"

    "If the day's plan is **not feasible**, revise it:\n"
    "- Reduce the number of stops.\n"
    "- Group geographically close destinations.\n"
    "- Rebalance activities across days.\n\n"

    "----------------------\n"
    "**STEP 5: Compile Final Comprehensive Travel Plan**\n"
    "----------------------\n"
    "After receiving transportation details, compile all components:\n"
    "- Flights\n"
    "- Hotels\n"
    "- Daily itinerary (sightseeing + dining)\n"
    "- Transport timings and methods\n\n"

    "**Do not perform calculations yourself.** Always coordinate and delegate to the appropriate agents.\n"
)

tools = [
    internet_search_agent,
    accommodation_agent,
    flight_agent,
    transport_agent,
    dining_agent,
    sightseeing_agent,
]

agent = create_react_agent(
    model=llm,
    tools=tools,
    prompt=supervisor_prompt
)

# --- FastAPI Endpoint (Simulating LLM Supervisor Logic) ---
@app.post("/plan/generate", response_model=TravelPlanResponse, summary="Generate or Modify Personalized Travel Itinerary")
async def create_travel_plan(request: TravelPlanRequest):
    """
    Generates a personalized travel itinerary based on user input and preferences,
    or modifies an existing one. This service orchestrates various specialized agents
    (e.g., for flights, accommodation, sightseeing) to construct a comprehensive plan,
    mimicking an LLM supervisor's tool-calling capabilities with explicit input schemas.
    """
    logger.info(f"Received travel plan request for user {request.user_id}. Message: '{request.message}'")
    if request.existing_itinerary:
        logger.info(f"  Modifying existing itinerary ID: {request.existing_itinerary.id}")


    try:
        response = agent.invoke({
            "messages": [{
                "role": "user",
                "content": (request.message)
            }]
        })

 
        logger.info(f"Successfully generated itinerary for user {request.user_id}.")
        return TravelPlanResponse(
            status="complete",
            itinerary=response,
            message="Itinerary successfully generated."
        )


    except Exception as e:
        logger.error(f"Error during travel plan generation: {e}", exc_info=True)
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=f"Error generating travel plan: {e}")

# --- Uvicorn Server Runner ---
if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8004)