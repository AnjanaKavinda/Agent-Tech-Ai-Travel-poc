# models.py
import uuid
from sqlalchemy import Column, String, JSON, DateTime, ForeignKey, Numeric
from sqlalchemy.orm import relationship
from sqlalchemy import UniqueConstraint
from .db import Base
from datetime import datetime, timezone # Import timezone for utcnow replacement

# Assuming shared.schemas.itinerary and shared.schemas.preferences exist as Pydantic models
# For simplicity in this context, we will treat JSON fields as directly storing dicts.
########################################################
# 🚧 THIS IS A PLACEHOLDER CODE. TO BE IMPLEMENTED 🚧 #
########################################################

class User(Base):
    __tablename__ = "users"

    id = Column(String(255), primary_key=True, index=True, default=lambda: str(uuid.uuid4())) # UUID for VARCHAR(255) [cite: 94]
    email = Column(String(255), unique=True, index=True, nullable=True) # NULLABLE for social logins [cite: 95]
    password_hash = Column(String(255), nullable=True) # Renamed from hashed_password, NULLABLE [cite: 96]
    name = Column(String(255), nullable=False) # Renamed from full_name, NOT NULL [cite: 98]
    provider = Column(String(50), nullable=False) # e.g., 'email', 'google', 'facebook', NOT NULL [cite: 99]
    preferences = Column(JSON, default={}) # Stores user preferences as JSON string [cite: 100]
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc)) # UTC timestamp [cite: 100]
    updated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc)) # UTC timestamp [cite: 101]

    itineraries = relationship("SavedItinerary", back_populates="user") # One-to-Many [cite: 102, 103]
    user_settings = relationship("UserSettings", back_populates="user", uselist=False) # One-to-One [cite: 104, 105]

class SavedItinerary(Base):
    __tablename__ = "itineraries"

    id = Column(String(255), primary_key=True, index=True, default=lambda: str(uuid.uuid4())) # UUID for VARCHAR(255) [cite: 107]
    user_id = Column(String(255), ForeignKey("users.id"), nullable=False) # Foreign Key, NOT NULL [cite: 108]
    title = Column(String(255), index=True, nullable=False) # Renamed from trip_name, NOT NULL [cite: 109]
    details = Column(JSON, nullable=False) # Stores the full itinerary structure as JSON [cite: 110]
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc)) # UTC timestamp [cite: 111]
    updated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc)) # UTC timestamp [cite: 112]

    user = relationship("User", back_populates="itineraries") # Many-to-One [cite: 112]
    activities = relationship("Activity", back_populates="itinerary") # One-to-Many [cite: 113, 114, 115]

class Activity(Base):
    __tablename__ = "activities"

    id = Column(String(255), primary_key=True, index=True, default=lambda: str(uuid.uuid4())) # UUID for VARCHAR(255) [cite: 117]
    itinerary_id = Column(String(255), ForeignKey("itineraries.id"), nullable=False) # Foreign Key, NOT NULL [cite: 118]
    name = Column(String(255), nullable=False) # NOT NULL [cite: 119]
    description = Column(String, nullable=True) # TEXT type in ERD [cite: 119]
    location = Column(String(255), nullable=True) # [cite: 120]
    start_time = Column(DateTime, nullable=True) # DATETIME [cite: 121]
    end_time = Column(DateTime, nullable=True) # DATETIME [cite: 121]
    cost = Column(Numeric(10, 2), nullable=True) # DECIMAL(10,2) [cite: 122]
    notes = Column(String, nullable=True) # TEXT type in ERD [cite: 123]

    itinerary = relationship("SavedItinerary", back_populates="activities") # Many-to-One [cite: 124]

class UserSettings(Base):
    __tablename__ = "user_settings"

    id = Column(String(255), primary_key=True, index=True, default=lambda: str(uuid.uuid4())) # UUID for VARCHAR(255) [cite: 126]
    user_id = Column(String(255), ForeignKey("users.id"), unique=True, nullable=False) # Foreign Key with UNIQUE constraint for One-to-One [cite: 127, 128]
    notification_email = Column(String(255), nullable=True) # [cite: 128]
    theme_preference = Column(String(50), nullable=True) # [cite: 129]
    timezone = Column(String(50), nullable=True) # [cite: 130]
    currency_preference = Column(String(10), nullable=True) # [cite: 130]

    user = relationship("User", back_populates="user_settings") # One-to-One [cite: 131, 132]