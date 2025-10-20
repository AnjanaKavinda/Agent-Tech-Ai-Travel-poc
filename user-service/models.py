from __future__ import annotations
from datetime import datetime
from sqlalchemy import Column, String, Integer, Float, DateTime, JSON, ForeignKey, Text
from sqlalchemy.orm import relationship
from .database import Base

class UserPreference(Base):
    __tablename__ = "user_preferences"
    user_id = Column(String, primary_key=True, index=True)
    walking_level = Column(String, nullable=True)
    diet = Column(JSON, nullable=False, default=list)
    hotel_stars_min = Column(Integer, nullable=True)
    per_day_budget = Column(Float, nullable=True)
    accessibility = Column(JSON, nullable=False, default=dict)
    policy = Column(JSON, nullable=False, default=dict)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

class Itinerary(Base):
    __tablename__ = "itineraries"
    id = Column(String, primary_key=True)  # use UUID string from app
    user_id = Column(String, index=True)
    name = Column(String, nullable=False)
    meta = Column(JSON, nullable=False, default=dict)
    created_at = Column(DateTime, default=datetime.utcnow)
    items = relationship("ItineraryItem", cascade="all, delete-orphan", back_populates="itinerary")

class ItineraryItem(Base):
    __tablename__ = "itinerary_items"
    id = Column(Integer, primary_key=True, autoincrement=True)
    itinerary_id = Column(String, ForeignKey("itineraries.id"))
    day = Column(Integer, nullable=False)
    start_time = Column(String, nullable=False)
    end_time = Column(String, nullable=False)
    title = Column(String, nullable=False)
    location = Column(String, nullable=False)
    tags = Column(JSON, nullable=False, default=list)
    itinerary = relationship("Itinerary", back_populates="items")

class Feedback(Base):
    __tablename__ = "feedback"
    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(String, index=True)
    itinerary_id = Column(String, nullable=True)
    item_id = Column(Integer, nullable=True)  # ItineraryItem.id
    rating = Column(Integer, nullable=False)  # -1, 0, +1 (or 1-5 later)
    comment = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
