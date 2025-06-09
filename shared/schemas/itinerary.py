from pydantic import BaseModel, Field
from typing import List, Optional
from datetime import date, datetime, time
from typing import List, Optional, Literal
from pydantic import BaseModel, Field, conint


class FlightSegment(BaseModel):
    airline: str
    flight_number: str
    departure_airport_code: str
    arrival_airport_code: str
    departure_time: datetime
    arrival_time: datetime
    price: float
    currency: str

class FlightOption(BaseModel):
    segments: List[FlightSegment]
    total_price: float
    currency: str

class AccommodationDetails(BaseModel):
    name: str
    address: str
    rating: Optional[float]
    price_per_night: Optional[float]
    currency: Optional[str]
    booking_link: Optional[str]

class PointOfInterest(BaseModel):
    name: str
    address: str
    description: Optional[str]
    category: Optional[str]
    latitude: float
    longitude: float
    # Add details for time blocks for visits as per docs
    suggested_time_start: Optional[time]
    suggested_time_end: Optional[time]

class Restaurant(BaseModel):
    name: str
    address: str
    cuisine: Optional[str]
    rating: Optional[float]
    dietary_options: Optional[List[str]]
    # Add optimization for lunch/dinner slot timing as per docs
    suggested_time: Optional[time]

class TransportOption(BaseModel):
    mode: str # e.g., "Uber", "Public Transport", "Walk"
    estimated_fare: Optional[float]
    estimated_duration_minutes: Optional[int]
    # Add integration with sightseeing/dining locations as per docs
    from_location: Optional[str]
    to_location: Optional[str]

class DayItinerary(BaseModel):
    date: date
    activities: List[str] # Or a list of more detailed activity objects
    sightseeing: List[PointOfInterest]
    dining: Optional[List[Restaurant]]
    transport: Optional[List[TransportOption]]

class Itinerary(BaseModel):
    trip_name: str
    destination: str
    start_date: date
    end_date: date
    flights: Optional[List[FlightOption]]
    accommodation: Optional[List[AccommodationDetails]]
    dinning: List[Restaurant]
    transport: List[TransportOption]
    sightseeing: List[PointOfInterest]
    daily_plan: List[DayItinerary]
    user_preferences: Optional[dict] = Field(default_factory=dict)






class UserPreferences(BaseModel):
    """
    A Pydantic model representing various user preferences for travel planning.
    This schema is flexible and can be extended as new preference types are identified.
    """
    dietary_restrictions: Optional[List[str]] = Field(
        default_factory=list,
        description="List of dietary restrictions.",
        examples=[["vegetarian", "gluten-free"], ["vegan"]]
    )
    cuisine_preferences: Optional[List[str]] = Field(
        default_factory=list,
        description="List of preferred cuisine types.",
        examples=[["Italian", "Japanese"], ["local", "Thai"]]
    )
    travel_style: Optional[List[Literal["adventure", "luxury", "budget", "family-friendly", "solo-travel", "romantic", "cultural immersion"]]] = Field(
        default_factory=list,
        description="List of preferred travel styles.",
        examples=[["adventure"], ["cultural immersion", "romantic"]]
    )

    preferred_activities: Optional[List[str]] = Field(
        default_factory=list,
        description="List of preferred activities during travel.",
        examples=[["hiking", "cultural"], ["shopping", "nightlife"]]
    )
    interests: Optional[List[str]] = Field(
        default_factory=list,
        description="List of general interests.",
        examples=[["history", "art"], ["nature", "photography"]]
    )

    preferred_transportation: Optional[List[Literal["flights", "trains", "car_rental", "public transport", "cruise"]]] = Field(
        default_factory=list,
        description="List of preferred transportation methods.",
        examples=[["flights"], ["trains", "public transport"]]
    )
    accommodation_type: Optional[List[Literal["hotel", "hostel", "apartment", "resort", "guesthouse", "boutique hotel"]]] = Field(
        default_factory=list,
        description="List of preferred accommodation types.",
        examples=[["hotel"], ["apartment", "boutique hotel"]]
    )