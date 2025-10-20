from __future__ import annotations
from pydantic import BaseModel, Field
from typing import Optional, Dict, Any, List

class Preferences(BaseModel):
    user_id: str
    walking_level: Optional[str] = None  # low/medium/high
    diet: List[str] = Field(default_factory=list)
    hotel_stars_min: Optional[int] = None
    per_day_budget: Optional[float] = None
    accessibility: Dict[str, Any] = Field(default_factory=dict)  # wheelchair, step_free, etc.
    policy: Dict[str, Any] = Field(default_factory=dict)  # enterprise travel policy (fast-follow)

class SaveTripRequest(BaseModel):
    user_id: str
    name: str
    meta: Dict[str, Any] = Field(default_factory=dict)
    itinerary: List[Dict[str, Any]]  # send ItineraryItem.model_dump() list
