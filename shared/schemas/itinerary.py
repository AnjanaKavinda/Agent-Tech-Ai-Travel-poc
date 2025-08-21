from pydantic import BaseModel, Field
from typing import List, Optional
from datetime import date, datetime, time
########################################################
# 🚧 THIS IS A PLACEHOLDER CODE. TO BE IMPLEMENTED 🚧 #
########################################################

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
    accommodation: Optional[AccommodationDetails]
    daily_plan: List[DayItinerary]
    user_preferences: Optional[dict] = Field(default_factory=dict)