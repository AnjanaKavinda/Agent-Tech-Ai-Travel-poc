from fastapi import FastAPI, HTTPException, status
from pydantic import BaseModel, Field, ConfigDict
import os
import logging
from typing import List, Dict, Any, Literal, Optional, Union
from datetime import date, datetime, timedelta
import re
from typing import Annotated, List, Optional

logger = logging.getLogger(__name__)

# Initialize FastAPI app
app = FastAPI()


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


# --- Pydantic Models for Internal Data Accumulation (mimicking state) ---


# --- Mock Models for Itinerary (minimal for demonstration) ---
class FlightOption(BaseModel):
    airline: str
    flight_number: str
    departure: str
    arrival: str
    price: float

class AccommodationDetails(BaseModel):
    name: str
    address: str
    check_in: date
    check_out: date

class PointOfInterest(BaseModel):
    name: str
    description: str

class Restaurant(BaseModel):
    name: str
    cuisine: str

class TransportOption(BaseModel):
    type: str
    details: str

class Itinerary(BaseModel):
    destination: str
    start_date: date
    end_date: date
    flights: Optional[list[FlightOption]] = None
    accommodation: Optional[AccommodationDetails] = None
    sightseeing: Optional[list[PointOfInterest]] = None
    dining: Optional[list[Restaurant]] = None
    transport: Optional[list[TransportOption]] = None

# --- Pydantic Models for Response Body (as per PDF specification) ---

class TravelPlanResponse(BaseModel):
    """
    The response structure for the travel plan generation endpoint.
    """
    status: Literal["processing", "complete", "error"] = Field(..., description="Indicates the success or failure of the operation.")
    itinerary: Optional[Itinerary] = Field(None, description="The generated or modified structured itinerary.")
    message: Optional[str] = Field(None, description="An optional message providing more context or error details.")

class TravelPlanRequest(BaseModel):
    """
    The main request body for generating or modifying a travel plan.
    """
    user_id: str = Field(..., description="Unique identifier for the user.")
    message: str = Field(..., description="Natural language user request for the travel plan.")


# --- FastAPI Endpoint (Simulating LLM Supervisor Logic) ---
@app.post("/plan/generate", response_model=TravelPlanResponse)
async def create_travel_plan(request: TravelPlanRequest):
    """
    Generates a personalized travel itinerary based on user input and preferences,
    or modifies an existing one. This service orchestrates various specialized agents
    (e.g., for flights, accommodation, sightseeing) to construct a comprehensive plan,
    mimicking an LLM supervisor's tool-calling capabilities with explicit input schemas.
    """
    print(f"Received request: {request}")
    logger.info(f"Received travel plan request for user {request.user_id}. Message: '{request.message}'")
    

    # --- MOCK ITINERARY RESPONSE ---
    mock_itinerary = Itinerary(
        destination="Paris",
        start_date=date.today(),
        end_date=date.today() + timedelta(days=5),
        flights=[
            FlightOption(
                airline="Air France",
                flight_number="AF123",
                departure="JFK",
                arrival="CDG",
                price=750.0
            )
        ],
        accommodation=AccommodationDetails(
            name="Hotel Parisienne",
            address="123 Rue de Paris, Paris, France",
            check_in=date.today(),
            check_out=date.today() + timedelta(days=5)
        ),
        sightseeing=[
            PointOfInterest(name="Eiffel Tower", description="Iconic Paris landmark."),
            PointOfInterest(name="Louvre Museum", description="World-famous art museum.")
        ],
        dining=[
            Restaurant(name="Le Gourmet", cuisine="French"),
            Restaurant(name="Pasta Bella", cuisine="Italian")
        ],
        transport=[
            TransportOption(type="Metro", details="Unlimited metro pass for 5 days")
        ]
    )

    print(f"Generated mock itinerary: {mock_itinerary}")
    return TravelPlanResponse(
        status="complete",
        itinerary=mock_itinerary,
        message="Your personalized travel itinerary has been successfully generated."
    )

# --- Uvicorn Server Runner ---
if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8004)