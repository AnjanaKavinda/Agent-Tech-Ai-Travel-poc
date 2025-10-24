from __future__ import annotations
from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field
class PreferencesIn(BaseModel):
    user_id: str
    walking_level: Optional[str] = None        # "Low" | "Medium" | "High"
    diet: Optional[str] = None                 # simple string (or None)
    hotel_stars_min: Optional[int] = None
    per_day_budget: Optional[float] = None
    favourite_country: Optional[str] = None
    favourite_food: Optional[str] = None

class PreferencesOut(BaseModel):
    user_id: str
    walking_level: Optional[str] = None
    diet: Optional[str] = None
    hotel_stars_min: Optional[int] = None
    per_day_budget: Optional[float] = None
    favourite_country: Optional[str] = None
    favourite_food: Optional[str] = None
    updated_at: Optional[str] = None

class ItineraryItemIn(BaseModel):
    day: int
    start_time: str
    end_time: str
    title: str
    location: str
    tags: List[str] = Field(default_factory=list)

class ItineraryIn(BaseModel):
    user_id: str
    name: str
    meta: Dict[str, Any] = Field(default_factory=dict)
    itinerary: List[ItineraryItemIn]

class ItinerarySummary(BaseModel):
    id: str
    name: str
    created_at: str

class ItineraryOut(BaseModel):
    id: str
    user_id: str
    name: str
    meta: Dict[str, Any]
    created_at: str
    items: List[ItineraryItemIn]

class FeedbackIn(BaseModel):
    user_id: str
    itinerary_id: Optional[str] = None
    item_id: Optional[int] = None
    rating: int
    comment: Optional[str] = None
