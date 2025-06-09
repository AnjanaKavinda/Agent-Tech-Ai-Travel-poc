from fastapi import FastAPI, Depends, HTTPException, status, Header
from pydantic import BaseModel
from typing import List, Optional, Dict, Any
from datetime import datetime, date, timezone
import uuid

# Utility
def utc_now():
    return datetime.now(timezone.utc)

app = FastAPI()

# --- Mock data storage ---
mock_users = {}
mock_itineraries = {}
mock_preferences = {}

preferences = {
        "dietary_restrictions": ["vegetarian"],
        "cuisine_preferences": ["Italian", "Japanese"],
        "travel_style": ["cultural immersion"],
        "preferred_activities": ["museums", "food tours"],
        "interests": ["art", "history"],
        "preferred_transportation": ["flights"],
        "accommodation_type": ["boutique hotel"]
    }

user_id = 123
mock_users[user_id] = {
    "id": user_id,
    "email": "sd@fdsf",
    "password_hash": "password_hash",
    "name": "user_name",
    "provider": "provider",
    "preferences": preferences,
    "created_at": utc_now(),
    "updated_at": utc_now(),
    "itineraries": [],
    "user_settings": None
}

# --- Mock Auth Dependency ---
async def get_current_user_id(authorization: str = Header(None)) -> str:
    print(f"Authorization header received: {authorization}")
    if not authorization or not authorization.startswith("Bearer "):
        print("Invalid or missing Bearer token")
        raise HTTPException(status_code=401, detail="Invalid or missing Bearer token")
    token = authorization.split(" ")[1]
    print(f"Extracted user_id from token: {token}")
    return int(token)

# --- Pydantic Schemas (simplified, similar to your original) ---

class ItinerarySchema(BaseModel):
    destination: str
    start_date: date
    end_date: date
    activities: List[Dict[str, Any]] = []

class UserCreate(BaseModel):
    email: str
    password: str
    name: str
    provider: str = "email"
    preferences: Optional[Dict[str, Any]] = {}

class UserResponse(BaseModel):
    id: str
    email: Optional[str]
    name: str
    provider: str
    preferences: Dict[str, Any]
    created_at: datetime
    updated_at: datetime

class ItinerarySave(BaseModel):
    title: str
    details: ItinerarySchema

class ItinerarySummary(BaseModel):
    id: str
    title: str
    details: ItinerarySchema
    created_at: datetime
    updated_at: datetime

class ItineraryListResponse(BaseModel):
    user_id: str
    itineraries: List[ItinerarySummary]

class ItinerarySaveResponse(BaseModel):
    status: str = "saved"
    id: str

class ItineraryUpdate(BaseModel):
    title: Optional[str] = None
    details: Optional[ItinerarySchema] = None

class ItineraryUpdateResponse(BaseModel):
    status: str = "updated"

class PreferencesUpdate(BaseModel):
    preferences: Dict[str, Any]

class PreferencesResponse(BaseModel):
    user_id: int
    preferences: Dict[str, Any]

class PreferencesUpdateResponse(BaseModel):
    status: str = "preferences updated"


# --- Itinerary Endpoints ---

@app.get("/user_service/itineraries", response_model=ItineraryListResponse)
def get_saved_itineraries(current_user_id: str = Depends(get_current_user_id)):
    print(f"GET /user_service/itineraries called by user {current_user_id}")
    itineraries = [
        ItinerarySummary(
            id=itin_id,
            title=itin["title"],
            details=itin["details"],
            created_at=itin["created_at"],
            updated_at=itin["updated_at"],
        )
        for itin_id, itin in mock_itineraries.items()
        if itin["user_id"] == current_user_id
    ]
    print(f"Returning {len(itineraries)} itineraries")
    return {"user_id": current_user_id, "itineraries": itineraries}

@app.post("/user_service/itineraries", response_model=ItinerarySaveResponse)
def save_itinerary(itinerary: ItinerarySave, current_user_id: str = Depends(get_current_user_id)):
    print(f"POST /user_service/itineraries called by user {current_user_id}")
    print(f"Request body: {itinerary.json()}")
    itinerary_id = str(uuid.uuid4())
    now = datetime.now(timezone.utc)
    mock_itineraries[itinerary_id] = {
        "id": itinerary_id,
        "user_id": current_user_id,
        "title": itinerary.title,
        "details": itinerary.details,
        "created_at": now,
        "updated_at": now,
    }
    print(f"Itinerary saved with id {itinerary_id}")
    return ItinerarySaveResponse(id=itinerary_id)


# --- Preferences Endpoints ---

@app.get("/user_service/preferences", response_model=PreferencesResponse)
def get_user_preferences(current_user_id: str = Depends(get_current_user_id)):
    print(f"GET /user_service/preferences called by user {current_user_id}")
    user = mock_users.get(current_user_id)
    if not user:
        print(f"User {current_user_id} not found")
        raise HTTPException(status_code=404, detail="User not found")
    preferences = user.get("preferences", {})
    print(f"Returning preferences: {preferences}")
    print(type(preferences))
    return PreferencesResponse(user_id=int(current_user_id), preferences=user.get("preferences", {}))

@app.put("/user_service/preferences", response_model=PreferencesUpdateResponse)
def update_user_preferences(preferences_update: PreferencesUpdate, current_user_id: str = Depends(get_current_user_id)):
    print(f"PUT /user_service/preferences called by user {current_user_id}")
    print(f"Request body: {preferences_update.json()}")
    user = mock_users.get(current_user_id)
    if not user:
        print(f"User {current_user_id} not found")
        raise HTTPException(status_code=404, detail="User not found")
    user["preferences"] = preferences_update.preferences
    user["updated_at"] = datetime.now(timezone.utc)
    print(f"Preferences updated for user {current_user_id}")
    return PreferencesUpdateResponse()

# --- Run locally ---
if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8002)
