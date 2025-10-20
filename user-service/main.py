from __future__ import annotations
import uuid
from typing import List
from fastapi import FastAPI, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from database import SessionLocal, init_db
import models
from schemas import (
    PreferencesIn, PreferencesOut,
    ItineraryIn, ItineraryOut, ItinerarySummary,
    FeedbackIn
)
from auth import require_user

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

# ---- Preferences ----
@app.get("/preferences", response_model=PreferencesOut)
def get_preferences(user_id: str = Query(...), db: Session = Depends(get_db), _uid: str = Depends(require_user)):
    prefs = db.get(models.UserPreference, user_id)
    if not prefs:
        # return empty/defaults if not set
        return PreferencesOut(user_id=user_id, diet=[], accessibility={}, policy={})
    return PreferencesOut(
        user_id=prefs.user_id,
        walking_level=prefs.walking_level,
        diet=prefs.diet or [],
        hotel_stars_min=prefs.hotel_stars_min,
        per_day_budget=prefs.per_day_budget,
        accessibility=prefs.accessibility or {},
        policy=prefs.policy or {},
    )

@app.post("/preferences", response_model=PreferencesOut)
def put_preferences(payload: PreferencesIn, db: Session = Depends(get_db), _uid: str = Depends(require_user)):
    prefs = db.get(models.UserPreference, payload.user_id)
    if not prefs:
        prefs = models.UserPreference(
            user_id=payload.user_id,
            walking_level=payload.walking_level,
            diet=payload.diet,
            hotel_stars_min=payload.hotel_stars_min,
            per_day_budget=payload.per_day_budget,
            accessibility=payload.accessibility,
            policy=payload.policy
        )
        db.add(prefs)
    else:
        prefs.walking_level = payload.walking_level
        prefs.diet = payload.diet
        prefs.hotel_stars_min = payload.hotel_stars_min
        prefs.per_day_budget = payload.per_day_budget
        prefs.accessibility = payload.accessibility
        prefs.policy = payload.policy
    db.commit()
    db.refresh(prefs)
    return PreferencesOut(**{
        "user_id": prefs.user_id,
        "walking_level": prefs.walking_level,
        "diet": prefs.diet or [],
        "hotel_stars_min": prefs.hotel_stars_min,
        "per_day_budget": prefs.per_day_budget,
        "accessibility": prefs.accessibility or {},
        "policy": prefs.policy or {}
    })

# ---- Itineraries ----
@app.get("/itineraries", response_model=List[ItinerarySummary])
def list_itineraries(user_id: str = Query(...), db: Session = Depends(get_db), _uid: str = Depends(require_user)):
    rows = db.query(models.Itinerary).filter(models.Itinerary.user_id == user_id).order_by(models.Itinerary.created_at.desc()).all()
    return [{"id": r.id, "name": r.name, "created_at": r.created_at.isoformat()} for r in rows]

@app.get("/itineraries/{itinerary_id}", response_model=ItineraryOut)
def get_itinerary(itinerary_id: str, db: Session = Depends(get_db), _uid: str = Depends(require_user)):
    it = db.get(models.Itinerary, itinerary_id)
    if not it:
        raise HTTPException(404, "not_found")
    return ItineraryOut(
        id=it.id, user_id=it.user_id, name=it.name, meta=it.meta, created_at=it.created_at.isoformat(),
        items=[{"day":i.day, "start_time":i.start_time, "end_time":i.end_time, "title":i.title, "location":i.location, "tags":i.tags or []} for i in it.items]
    )

@app.post("/itineraries")
def save_itinerary(payload: ItineraryIn, db: Session = Depends(get_db), _uid: str = Depends(require_user)):
    it_id = str(uuid.uuid4())
    it = models.Itinerary(id=it_id, user_id=payload.user_id, name=payload.name, meta=payload.meta)
    db.add(it)
    db.flush()
    for item in payload.itinerary:
        db.add(models.ItineraryItem(
            itinerary_id=it_id, day=item.day, start_time=item.start_time, end_time=item.end_time,
            title=item.title, location=item.location, tags=item.tags
        ))
    db.commit()
    return {"id": it_id, "status": "ok"}

# ---- Feedback ----
@app.post("/feedback")
def feedback(payload: FeedbackIn, db: Session = Depends(get_db), _uid: str = Depends(require_user)):
    fb = models.Feedback(
        user_id=payload.user_id,
        itinerary_id=payload.itinerary_id,
        item_id=payload.item_id,
        rating=payload.rating,
        comment=payload.comment
    )
    db.add(fb)
    db.commit()
    return {"status":"ok"}
