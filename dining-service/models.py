from __future__ import annotations
from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Any
from datetime import date

# --- Request/Response Models ---

class ProximityDetail(BaseModel):
    latitude: float
    longitude: float
    location_name: Optional[str] = None

class LocationSegmentRestaurant(BaseModel):
    city: str
    in_date: date
    out_date: date
    proximity: Optional[List[ProximityDetail]] = None

class UserPreferencesRestaurant(BaseModel):
    diet: Optional[List[str]] = None
    cuisine: Optional[List[str]] = None
    extra_preferences: Optional[Dict[str, Any]] = None

class OpenHours(BaseModel):
    Monday: Optional[str] = None
    Tuesday: Optional[str] = None
    Wednesday: Optional[str] = None
    Thursday: Optional[str] = None
    Friday: Optional[str] = None
    Saturday: Optional[str] = None
    Sunday: Optional[str] = None

class RestaurantDetailsExtra(BaseModel):
    amenities: Optional[List[str]] = None
    promotions: Optional[List[str]] = None
    reservations_recommended: Optional[bool] = None
    dress_code: Optional[str] = None
    takeaway_available: Optional[bool] = None
    delivery_available: Optional[bool] = None
    wheelchair_accessible: Optional[bool] = None
    bar_on_site: Optional[bool] = None
    other_details: Optional[Dict[str, Any]] = None

class RestaurantDetails(BaseModel):
    name: str
    type: str
    rating: float
    price: str
    address: str
    location_latitude: float
    location_longitude: float
    phone_number: Optional[str] = None
    business_url: Optional[str] = None
    Maps_url: str
    directions_url: str                           # <-- NEW
    open_hours: Optional[OpenHours] = None
    description: Optional[str] = None
    details: Optional[RestaurantDetailsExtra] = None

class MealRecommendations(BaseModel):
    breakfast: List[RestaurantDetails] = Field(default_factory=list)
    lunch: List[RestaurantDetails] = Field(default_factory=list)
    dinner: List[RestaurantDetails] = Field(default_factory=list)

class CityRestaurantResult(BaseModel):
    city: str
    recommendations: MealRecommendations

class RestaurantSearchRequest(BaseModel):
    locations: List[LocationSegmentRestaurant]
    user_preferences: Optional[UserPreferencesRestaurant] = None

class RestaurantSearchResponse(BaseModel):
    restaurants: List[CityRestaurantResult]
