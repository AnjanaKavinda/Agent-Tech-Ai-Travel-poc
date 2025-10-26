from __future__ import annotations
import uuid
from datetime import datetime
from typing import List, Optional, Dict, Any
from pydantic import BaseModel

from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship
from sqlalchemy import String, DateTime, ForeignKey, JSON

def gen_uuid() -> str:
    return str(uuid.uuid4())

class Base(DeclarativeBase):
    pass

class Itinerary(Base):
    __tablename__ = "itineraries"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=gen_uuid)
    user_id: Mapped[str] = mapped_column(String, index=True)
    title: Mapped[Optional[str]] = mapped_column(String, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    items: Mapped[List["ItineraryItem"]] = relationship(back_populates="itinerary", cascade="all, delete-orphan")

class ItineraryItem(Base):
    __tablename__ = "itinerary_items"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=gen_uuid)
    itinerary_id: Mapped[str] = mapped_column(ForeignKey("itineraries.id", ondelete="CASCADE"), index=True)
    day: Mapped[Optional[int]] = mapped_column(nullable=True)
    kind: Mapped[Optional[str]] = mapped_column(String, nullable=True)  # e.g. "sight", "meal", "transport"
    payload: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)

    itinerary: Mapped[Itinerary] = relationship(back_populates="items")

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