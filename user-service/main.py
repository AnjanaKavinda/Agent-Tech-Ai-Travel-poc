# main.py (snip top imports)
import uuid
from typing import List
from fastapi import FastAPI, Depends, HTTPException, Query, Header
from sqlalchemy.orm import Session

from database import SessionLocal, init_db
import models
from schemas import (
    PreferencesIn, PreferencesOut,
    ItineraryIn, ItineraryOut, ItinerarySummary,
    FeedbackIn
)
from auth import require_user
from admin_client import get_preferences as admin_get_prefs, put_preferences as admin_put_prefs

app = FastAPI(title="user-service", version="1.0.0")

@app.on_event("startup")
def on_startup():
    init_db()

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

@app.get("/health")
def health():
    return {"status": "ok"}

# ---- Preferences (PROXY to .NET) ----
@app.get("/preferences", response_model=PreferencesOut)
async def get_preferences(
    user_id: str = Query(...),
    authorization: str | None = Header(default=None),
    _uid: str = Depends(require_user)  # still validate locally
):
    bearer = authorization.split(" ", 1)[1] if authorization and authorization.lower().startswith("bearer ") else None
    data = await admin_get_prefs(user_id, bearer)
    return PreferencesOut(**data)

@app.post("/preferences", response_model=PreferencesOut)
async def put_preferences(
    payload: PreferencesIn,
    authorization: str | None = Header(default=None),
    _uid: str = Depends(require_user)
):
    bearer = authorization.split(" ", 1)[1] if authorization and authorization.lower().startswith("bearer ") else None
    data = await admin_put_prefs(payload.user_id, payload.model_dump(), bearer)
    return PreferencesOut(**data)

# ---- (unchanged) Itineraries, Feedback ----
# ... keep your existing itinerary + feedback handlers as-is ...
