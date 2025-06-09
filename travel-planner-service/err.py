from datetime import date
from typing import Optional, List
from pydantic import BaseModel, Field, ConfigDict

# Define a schema for an individual activity
class DailyActivity(BaseModel):
    """
    Represents a single activity within a day's itinerary.
    """
    id: str = Field(
        ..., # This remains a required field
        description="A unique identifier for the activity, guaranteed to be unique across the entire trip.",
        examples=["1", "41", "215"] # Updated examples for simpler IDs
    )
    summary: str = Field(
        ...,
        min_length=5,
        max_length=100,
        description="A brief summary or description of the activity.",
        examples=["Morning guided tour of the Louvre Museum", "Evening dinner at a local Italian trattoria"]
    )

# Define a schema for a single day in the itinerary
class ItineraryDay(BaseModel):
    """
    Represents a single day in the trip's itinerary, including activities.
    """
    day_date: date = Field(
        ...,
        description="The specific date for this day in the itinerary (YYYY-MM-DD)."
    )
    activities: List[DailyActivity] = Field(
        ...,
        description="A list of activities planned for this day.",
        examples=[
            [
                {"id": "1", "summary": "Visit Eiffel Tower and enjoy a picnic."},
                {"id": "2", "summary": "Cruise along the Seine River at sunset."}
            ]
        ]
    )

class TravelTripBigPicture(BaseModel):
    """
    A high-level schema for a travel trip, capturing only the detailed day-by-day itinerary.
    """


    itinerary: List[ItineraryDay] = Field(
        ...,
        description="A detailed day-by-day itinerary for the trip."
    )



example_trip = TravelTripBigPicture(
    itinerary=[
        ItineraryDay(
            day_date=date(2024, 7, 1),
            activities=[
                DailyActivity(id="1", summary="Visit Eiffel Tower and enjoy a picnic."),
                DailyActivity(id="2", summary="Cruise along the Seine River at sunset.")
            ]
        ),
        ItineraryDay(
            day_date=date(2024, 7, 2),
            activities=[
                DailyActivity(id="3", summary="Morning guided tour of the Louvre Museum"),
                DailyActivity(id="4", summary="Evening dinner at a local Italian trattoria")
            ]
        )
    ]
)
