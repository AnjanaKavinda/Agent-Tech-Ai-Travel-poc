# main.py
from fastapi import FastAPI, Depends, HTTPException, status, Header
from sqlalchemy.orm import Session
from typing import List, Optional, Dict, Any
import os
import logging
from datetime import datetime, date, timezone # Import timezone

from . import models, db
# Assuming shared.utils.logging and shared.schemas.itinerary exist
# from shared.utils.logging import setup_logging
# from shared.schemas.itinerary import Itinerary as ItinerarySchema

# Mock setup_logging if shared package is not available for standalone testing
try:
    from shared.utils.logging import setup_logging
    from shared.schemas.itinerary import Itinerary as ItinerarySchema # Re-use schema for saved itineraries
except ImportError:
    print("Warning: 'shared' package not found. Using dummy setup_logging and ItinerarySchema.")
    def setup_logging():
        logging.basicConfig(level=logging.INFO)
    from pydantic import BaseModel
    class ItinerarySchema(BaseModel):
        # Define a minimal structure if the actual schema is not available
        # This should match the expected structure of the 'details' field in models.py
        destination: str
        start_date: date
        end_date: date
        activities: List[Dict[str, Any]] = []

setup_logging()
logger = logging.getLogger(__name__)
########################################################
# 🚧 THIS IS A PLACEHOLDER CODE. TO BE IMPLEMENTED 🚧 #
########################################################

app = FastAPI()

# --- Dependency for User Authorization (Mock for now) ---
# In a real application, this would involve validating the JWT.
# For this exercise, it simulates extraction of user_id from a valid token.
async def get_current_user_id(authorization: str = Header(None)) -> str:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authorization header missing or invalid (Bearer token required)" # [cite: 17, 35, 53, 70, 86]
        )
    jwt_token = authorization.split(" ")[1]
    # In a real app: Validate JWT, decode payload, extract user_id
    # For now, let's just assume a valid token means user_id "test_user_123"
    # or you could pass a dummy user_id in the header for testing, e.g., Bearer user123
    try:
        # Example of decoding (replace with actual JWT validation library)
        # from jose import jwt
        # payload = jwt.decode(jwt_token, SECRET_KEY, algorithms=["HS256"])
        # user_id = payload.get("sub") # 'sub' is common for subject (user_id)
        # For mock:
        user_id = jwt_token # Assume the token itself is the user_id for simplicity in this mock
        if not user_id:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid or expired JWT: User ID not found in token payload" # [cite: 17, 35, 53, 70, 86]
            )
        return user_id
    except Exception as e:
        logger.error(f"JWT validation error: {e}")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired JWT" # [cite: 17, 35, 53, 70, 86]
        )


# --- Pydantic Schemas ---
class UserCreate(BaseModel):
    email: str
    password: str # This would be hashed in a real scenario
    name: str
    provider: str = "email" # Default provider [cite: 99]
    preferences: Optional[Dict[str, Any]] = {} # [cite: 100]

class UserResponse(BaseModel):
    id: str
    email: Optional[str] = None
    name: str
    provider: str
    preferences: Dict[str, Any]
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True

class ItinerarySave(BaseModel):
    title: str # [cite: 22]
    details: ItinerarySchema # Full structured itinerary content [cite: 22, 25]

class ItineraryResponse(BaseModel):
    user_id: str
    itineraries: List[Dict[str, Any]] # Adjusted to match the GET response structure [cite: 9]

    class Config:
        from_attributes = True

class ItinerarySummary(BaseModel):
    id: str
    title: str
    details: ItinerarySchema # Assuming this should be the full schema for display [cite: 9]
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True

class ItineraryListResponse(BaseModel):
    user_id: str
    itineraries: List[ItinerarySummary] # [cite: 9]

class ItinerarySaveResponse(BaseModel):
    status: str = "saved" # [cite: 32]
    id: str # [cite: 32]

class ItineraryUpdate(BaseModel):
    title: Optional[str] = None # Optional for partial update [cite: 42, 57]
    details: Optional[ItinerarySchema] = None # Optional for partial update [cite: 43, 57]

class ItineraryUpdateResponse(BaseModel):
    status: str = "updated" # [cite: 50]

class PreferencesUpdate(BaseModel):
    preferences: Dict[str, Any] # Structured JSON object [cite: 76]

class PreferencesResponse(BaseModel):
    user_id: str # [cite: 67]
    preferences: Dict[str, Any] # [cite: 68]

class PreferencesUpdateResponse(BaseModel):
    status: str = "preferences updated" # [cite: 84]

# --- Error Response Model ---
class ErrorResponse(BaseModel):
    error: str


@app.on_event("startup")
def on_startup():
    db.init_db()

# --- User Management Endpoints (adapted to ERD) ---
@app.post("/users/", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
def create_user(user: UserCreate, db_session: Session = Depends(db.get_db)):
    # In a real app, hash the password before saving
    db_user = models.User(
        email=user.email,
        password_hash=user.password, # Hash this!
        name=user.name,
        provider=user.provider,
        preferences=user.preferences
    )
    try:
        db_session.add(db_user)
        db_session.commit()
        db_session.refresh(db_user)
        logger.info(f"User created: {db_user.id}")
        return db_user
    except Exception as e:
        logger.error(f"Error creating user: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="An unexpected error occurred during user creation."
        )

@app.get("/users/{user_id}", response_model=UserResponse)
def get_user(user_id: str, db_session: Session = Depends(db.get_db)):
    user = db_session.query(models.User).filter(models.User.id == user_id).first()
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    return user

# --- Itinerary Endpoints ---

@app.get("/user_service/itineraries", response_model=ItineraryListResponse)
def get_saved_itineraries(current_user_id: str = Depends(get_current_user_id), db_session: Session = Depends(db.get_db)):
    """
    Retrieves all previously saved itineraries for the authenticated user.
    This endpoint provides a list of high-level itinerary summaries, allowing clients to display a user's travel history.
    """
    try:
        itineraries_db = db_session.query(models.SavedItinerary).filter(
            models.SavedItinerary.user_id == current_user_id
        ).all()
        
        # Manually construct response to match the API doc's "itineraries" array format
        # The 'details' field is the full structured content.
        itinerary_summaries = []
        for itin in itineraries_db:
            itinerary_summaries.append({
                "id": itin.id,
                "title": itin.title,
                "details": itin.details, # The raw JSON object [cite: 9]
                "created_at": itin.created_at.isoformat() + 'Z', # ISO 8601 [cite: 14]
                "updated_at": itin.updated_at.isoformat() + 'Z' # ISO 8601 [cite: 15]
            })

        return {
            "user_id": current_user_id, # [cite: 10]
            "itineraries": itinerary_summaries
        }
    except Exception as e:
        logger.error(f"Error retrieving itineraries for user {current_user_id}: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={"error": "Internal Server Error"} # [cite: 18]
        )

@app.post("/user_service/itineraries", response_model=ItinerarySaveResponse, status_code=status.HTTP_200_OK)
def save_itinerary(
    itinerary: ItinerarySave,
    current_user_id: str = Depends(get_current_user_id),
    db_session: Session = Depends(db.get_db)
):
    """
    Saves a newly generated or finalized itinerary to the Azure SQL Database for persistent storage. [cite: 21]
    This allows users to access their travel plans across sessions. [cite: 22]
    """
    # Data Validation is handled by Pydantic ItinerarySave schema [cite: 28]
    try:
        db_itinerary = models.SavedItinerary(
            user_id=current_user_id, # [cite: 30]
            title=itinerary.title, # [cite: 22]
            details=itinerary.details.model_dump(mode='json') if hasattr(itinerary.details, 'model_dump') else itinerary.details # Store Pydantic model as JSON [cite: 25]
        )
        db_session.add(db_itinerary)
        db_session.commit()
        db_session.refresh(db_itinerary)
        logger.info(f"Itinerary '{itinerary.title}' saved for user {current_user_id} with ID {db_itinerary.id}")
        return ItinerarySaveResponse(id=db_itinerary.id) # [cite: 31, 32]
    except Exception as e:
        logger.error(f"Error saving itinerary for user {current_user_id}: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={"error": "Internal Server Error"} # [cite: 36]
        )

@app.put("/user_service/itineraries/{itinerary_id}", response_model=ItineraryUpdateResponse, status_code=status.HTTP_200_OK)
def update_itinerary(
    itinerary_id: str, # Path parameter [cite: 40]
    itinerary_update: ItineraryUpdate,
    current_user_id: str = Depends(get_current_user_id),
    db_session: Session = Depends(db.get_db)
):
    """
    Updates an existing itinerary identified by its unique ID. [cite: 38]
    This allows users to modify previously saved travel plans. [cite: 39]
    """
    itinerary = db_session.query(models.SavedItinerary).filter(models.SavedItinerary.id == itinerary_id).first()

    if not itinerary:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"error": "An itinerary with the specified id does not exist."} # [cite: 55]
        )

    # Verify that the authenticated user owns the itinerary [cite: 46, 47]
    if itinerary.user_id != current_user_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={"error": "The authenticated user does not own the itinerary specified by id."} # [cite: 54]
        )

    # Apply partial updates [cite: 57]
    if itinerary_update.title is not None:
        itinerary.title = itinerary_update.title # [cite: 42, 49]
    if itinerary_update.details is not None:
        # Validate details against schema if needed, Pydantic handles basic structure
        # Ensure details is stored as a JSON-compatible format
        itinerary.details = itinerary_update.details.model_dump(mode='json') if hasattr(itinerary_update.details, 'model_dump') else itinerary_update.details # [cite: 43, 49]

    try:
        itinerary.updated_at = datetime.now(timezone.utc) # Update timestamp [cite: 49]
        db_session.add(itinerary)
        db_session.commit()
        db_session.refresh(itinerary)
        logger.info(f"Itinerary '{itinerary_id}' updated for user {current_user_id}")
        return ItineraryUpdateResponse() # [cite: 50]
    except Exception as e:
        logger.error(f"Error updating itinerary {itinerary_id} for user {current_user_id}: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={"error": "Internal Server Error"} # [cite: 56]
        )

# --- Preferences Endpoints ---

@app.get("/user_service/preferences", response_model=PreferencesResponse)
def get_user_preferences(current_user_id: str = Depends(get_current_user_id), db_session: Session = Depends(db.get_db)):
    """
    Retrieves the authenticated user's stored preferences from the database. [cite: 60]
    This endpoint is used to display or pre-fill user preference settings in the application's UI. [cite: 61]
    """
    user = db_session.query(models.User).filter(models.User.id == current_user_id).first()

    if not user:
        # This case should ideally be caught by get_current_user_id, but as a safeguard
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"error": "User preferences not found (user ID mismatch)."}
        )
    
    # If no preferences are stored, an empty object might be returned [cite: 72]
    preferences_data = user.preferences if user.preferences is not None else {}

    return PreferencesResponse(user_id=current_user_id, preferences=preferences_data) # [cite: 67, 68]


@app.put("/user_service/preferences", response_model=PreferencesUpdateResponse, status_code=status.HTTP_200_OK)
def update_user_preferences(
    preferences_update: PreferencesUpdate,
    current_user_id: str = Depends(get_current_user_id),
    db_session: Session = Depends(db.get_db)
):
    """
    Updates the authenticated user's preferences in the database. [cite: 74]
    This endpoint allows to directly modify and save user preference settings. [cite: 74]
    """
    user = db_session.query(models.User).filter(models.User.id == current_user_id).first()

    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"error": "User not found for preferences update."}
        )

    # Validate the provided preferences object against the Preferences Schema [cite: 80]
    # Pydantic handles initial structure validation, further semantic validation might be needed here.
    
    # Merge new preferences with existing ones [cite: 82]
    # For a full update where the client sends the complete preferences object:
    user.preferences = preferences_update.preferences
    # If it was a partial merge, one would do:
    # if user.preferences is None:
    #     user.preferences = {}
    # user.preferences.update(preferences_update.preferences)

    try:
        user.updated_at = datetime.now(timezone.utc) # Update user's updated_at timestamp
        db_session.add(user)
        db_session.commit()
        db_session.refresh(user)
        logger.info(f"Preferences updated for user {current_user_id}")
        return PreferencesUpdateResponse() # [cite: 83, 84]
    except Exception as e:
        logger.error(f"Error updating preferences for user {current_user_id}: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={"error": "Internal Server Error"} # [cite: 87]
        )


if __name__ == "__main__":
    import uvicorn
    # Set a dummy connection string for local SQLite if not provided via env
    if "USER_DB_CONNECTION_STRING" not in os.environ:
        os.environ["USER_DB_CONNECTION_STRING"] = "sqlite:///./user_service.db"
    
    # Run init_db on startup for local testing
    db.init_db()
    uvicorn.run(app, host="0.0.0.0", port=8002)