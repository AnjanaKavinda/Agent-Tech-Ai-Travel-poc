from __future__ import annotations
from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any

# Flights
class FlightQuery(BaseModel):
    origin: str
    destination: str
    depart_date: str
    return_date: Optional[str] = None
    pax: int = 1
    cabin: Optional[str] = "ECONOMY"
    max_price: Optional[float] = None

class FlightOption(BaseModel):
    id: str
    price: float
    currency: str = "USD"
    carrier: str
    segments: List[Dict[str, Any]] = Field(default_factory=list)
    meta: Dict[str, Any] = Field(default_factory=dict)

# Hotels
class HotelQuery(BaseModel):
    city: str
    checkin: str
    checkout: str
    guests: int = 2
    stars_min: Optional[int] = None
    max_price: Optional[float] = None

class HotelOption(BaseModel):
    id: str
    name: str
    price: float
    currency: str = "USD"
    address: str
    rating: Optional[float] = None
    meta: Dict[str, Any] = Field(default_factory=dict)

# Sightseeing
class PlaceQuery(BaseModel):
    city: str
    prefs: Dict[str, Any] = Field(default_factory=dict)
    limit: int = 10

class PlaceResult(BaseModel):
    id: str
    title: str
    location: str
    lat: Optional[float] = None
    lng: Optional[float] = None
    score: Optional[float] = None
    tags: List[str] = Field(default_factory=list)
    meta: Dict[str, Any] = Field(default_factory=dict)

# Dining
class DiningQuery(BaseModel):
    city: str
    prefs: Dict[str, Any] = Field(default_factory=dict)
    limit: int = 10

class DiningResult(BaseModel):
    id: str
    title: str
    location: str
    lat: Optional[float] = None
    lng: Optional[float] = None
    score: Optional[float] = None
    tags: List[str] = Field(default_factory=list)
    meta: Dict[str, Any] = Field(default_factory=dict)
