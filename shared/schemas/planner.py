# shared/schemas/planner.py
from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Any

class PlannerRequest(BaseModel):
    user_id: str
    origin: Optional[str] = None
    destination: Optional[str] = None
    depart_date: Optional[str] = None
    return_date: Optional[str] = None
    pax: int = 1
    budget: Optional[float] = None
    prefs: Dict[str, Any] = Field(default_factory=dict)
    # optional: free-form extracted from chat
    experience_queries: List[str] = Field(default_factory=list)

class ItineraryItem(BaseModel):
    day: int
    start_time: str
    end_time: str
    title: str
    location: str
    tags: List[str] = []

class PlannerResponse(BaseModel):
    itinerary: List[ItineraryItem]
    errors: Dict[str, str] = Field(default_factory=dict)
