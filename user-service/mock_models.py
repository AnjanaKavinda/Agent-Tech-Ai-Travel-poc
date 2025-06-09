# mock_db.py
from typing import List, Dict, Optional
from datetime import datetime, timezone
from uuid import uuid4
from copy import deepcopy

# In-memory "tables"
USERS: Dict[str, dict] = {}
ITINERARIES: Dict[str, dict] = {}
ACTIVITIES: Dict[str, dict] = {}
USER_SETTINGS: Dict[str, dict] = {}

# Utility
def utc_now():
    return datetime.now(timezone.utc)

# ---- USERS ----
def create_user(email: Optional[str], name: str, provider: str, password_hash: Optional[str] = None, preferences: Optional[dict] = None):
    user_id = str(uuid4())
    user = {
        "id": user_id,
        "email": email,
        "password_hash": password_hash,
        "name": name,
        "provider": provider,
        "preferences": preferences or {},
        "created_at": utc_now(),
        "updated_at": utc_now(),
        "itineraries": [],
        "user_settings": None
    }
    USERS[user_id] = user
    return deepcopy(user)

def get_user_by_id(user_id: str):
    return deepcopy(USERS.get(user_id))

# ---- USER SETTINGS ----
def set_user_settings(user_id: str, settings: dict):
    if user_id not in USERS:
        raise ValueError("User not found")
    settings_id = str(uuid4())
    settings_record = {
        "id": settings_id,
        "user_id": user_id,
        **settings
    }
    USER_SETTINGS[user_id] = settings_record
    USERS[user_id]["user_settings"] = settings_record
    return deepcopy(settings_record)

# ---- ITINERARIES ----
def create_itinerary(user_id: str, title: str, details: dict):
    if user_id not in USERS:
        raise ValueError("User not found")
    itinerary_id = str(uuid4())
    itinerary = {
        "id": itinerary_id,
        "user_id": user_id,
        "title": title,
        "details": details,
        "created_at": utc_now(),
        "updated_at": utc_now(),
        "activities": []
    }
    ITINERARIES[itinerary_id] = itinerary
    USERS[user_id]["itineraries"].append(itinerary)
    return deepcopy(itinerary)

# ---- ACTIVITIES ----
def add_activity(itinerary_id: str, name: str, **kwargs):
    if itinerary_id not in ITINERARIES:
        raise ValueError("Itinerary not found")
    activity_id = str(uuid4())
    activity = {
        "id": activity_id,
        "itinerary_id": itinerary_id,
        "name": name,
        "description": kwargs.get("description"),
        "location": kwargs.get("location"),
        "start_time": kwargs.get("start_time"),
        "end_time": kwargs.get("end_time"),
        "cost": kwargs.get("cost"),
        "notes": kwargs.get("notes")
    }
    ACTIVITIES[activity_id] = activity
    ITINERARIES[itinerary_id]["activities"].append(activity)
    return deepcopy(activity)
