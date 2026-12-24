"""
Comprehensive Trip Context for Progressive Disclosure Travel Planning

This module defines the complete trip context schema with three phases:
- Phase 1: Essential (required) - 30 seconds
- Phase 2: Core Preferences (should have) - 2 minutes  
- Phase 3: Refinement (nice to have) - 2 minutes

Supports progressive disclosure: collect info incrementally without overwhelming users.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta
from enum import Enum
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field, field_validator


# ---------------------
# Enums for Validation
# ---------------------

class TravelStyle(str, Enum):
    """How the user prefers to travel"""
    RELAXED = "relaxed"  # Slow pace, lots of free time
    MODERATE = "moderate"  # Balanced mix
    PACKED = "packed"  # See everything, busy schedule


class ActivityLevel(str, Enum):
    """Physical activity intensity"""
    LIGHT = "light"  # Minimal walking, mostly relaxing
    MODERATE = "moderate"  # Normal tourism activities
    ACTIVE = "active"  # Hiking, biking, physical activities
    VERY_ACTIVE = "very_active"  # Extreme sports, intense activities


class BudgetFlexibility(str, Enum):
    """How flexible is the budget"""
    STRICT = "strict"  # Must stay within budget
    MODERATE = "moderate"  # Some flexibility
    FLEXIBLE = "flexible"  # Budget is a guideline


class AccommodationType(str, Enum):
    """Types of accommodation"""
    HOTEL = "hotel"
    BOUTIQUE_HOTEL = "boutique"
    HOSTEL = "hostel"
    AIRBNB = "airbnb"
    RESORT = "resort"
    GUESTHOUSE = "guesthouse"
    HOMESTAY = "homestay"


class TransportComfortLevel(str, Enum):
    """Transport preference"""
    BUDGET = "budget"  # Cheapest options
    COMFORTABLE = "comfortable"  # Balance of cost and comfort
    LUXURY = "luxury"  # Premium transport


# ---------------------
# Nested Models
# ---------------------

class BudgetInfo(BaseModel):
    """Budget details with breakdown"""
    total: Optional[float] = None
    currency: str = "USD"
    flexibility: BudgetFlexibility = BudgetFlexibility.MODERATE
    
    # Optional breakdown (percentages should sum to ~100)
    accommodation_percent: Optional[int] = Field(default=40, ge=0, le=100)
    food_percent: Optional[int] = Field(default=25, ge=0, le=100)
    activities_percent: Optional[int] = Field(default=20, ge=0, le=100)
    transport_percent: Optional[int] = Field(default=15, ge=0, le=100)


class TravelerInfo(BaseModel):
    """Information about travelers"""
    adults: int = Field(default=1, ge=1, le=20)
    children: int = Field(default=0, ge=0, le=10)
    infants: int = Field(default=0, ge=0, le=5)
    ages: List[int] = Field(default_factory=list)  # Ages of all travelers
    
    @property
    def total_travelers(self) -> int:
        return self.adults + self.children + self.infants


class AccommodationPreferences(BaseModel):
    """Accommodation preferences"""
    types: List[AccommodationType] = Field(default_factory=list)
    star_rating: Optional[str] = None  # "3-4", "4-5", etc.
    must_have: List[str] = Field(default_factory=list)  # ["wifi", "pool", "breakfast"]
    budget_per_night: Optional[float] = None


class DiningPreferences(BaseModel):
    """Dining and food preferences"""
    styles: List[str] = Field(default_factory=list)  # ["local", "fine_dining", "street_food"]
    dietary: List[str] = Field(default_factory=list)  # ["vegetarian", "vegan", "halal"]
    allergies: List[str] = Field(default_factory=list)
    budget_per_meal: Optional[float] = None


class TransportPreferences(BaseModel):
    """Transport preferences"""
    comfort_level: TransportComfortLevel = TransportComfortLevel.COMFORTABLE
    preferred_modes: List[str] = Field(default_factory=list)  # ["train", "private_car"]
    avoid_modes: List[str] = Field(default_factory=list)  # ["overnight_bus"]
    max_travel_hours_per_day: int = Field(default=4, ge=1, le=12)


class SchedulingPreferences(BaseModel):
    """Daily schedule preferences"""
    wake_up_time: Optional[str] = "7:00"  # HH:MM format
    free_time_percentage: int = Field(default=50, ge=0, le=100)  # % of day unscheduled
    flexible_timing: bool = True  # Allow flexible schedule vs strict times
    
    preferred_meal_times: Dict[str, str] = Field(
        default_factory=lambda: {
            "breakfast": "8:00",
            "lunch": "13:00",
            "dinner": "19:00"
        }
    )


class SpecialOccasion(BaseModel):
    """Special event during trip"""
    type: str  # "birthday", "anniversary", "honeymoon"
    date: Optional[date] = None
    special_requests: Optional[str] = None


class AccessibilityNeeds(BaseModel):
    """Accessibility requirements"""
    wheelchair_access: bool = False
    elevator_required: bool = False
    mobility_level: str = "full"  # "full", "limited", "wheelchair"
    special_assistance: List[str] = Field(default_factory=list)


# ---------------------
# Main Context Model
# ---------------------

class ComprehensiveTripContext(BaseModel):
    """
    Complete trip planning context with progressive disclosure support.
    
    Organizes fields by collection phase:
    - Phase 1 (Essential): destination, duration, dates, budget
    - Phase 2 (Core): interests, style, accommodation, activities
    - Phase 3 (Refinement): must-visit, special occasions, accessibility
    """
    
    # ==================
    # PHASE 1: ESSENTIAL (Required - 30 seconds)
    # ==================
    
    destination: Optional[str] = None
    additional_destinations: List[str] = Field(default_factory=list)
    origin: Optional[str] = None
    
    duration_days: Optional[int] = Field(default=None, ge=1, le=90)
    start_date: Optional[date] = None
    end_date: Optional[date] = None
    
    budget: BudgetInfo = Field(default_factory=BudgetInfo)
    
    # ==================
    # PHASE 2: CORE PREFERENCES (Should have - 2 minutes)
    # ==================
    
    travelers: TravelerInfo = Field(default_factory=TravelerInfo)
    
    # Interests: culture, nature, adventure, food, relaxation, etc.
    interests: List[str] = Field(default_factory=list)
    priority_interests: List[str] = Field(default_factory=list, max_length=3)
    
    travel_style: Optional[TravelStyle] = TravelStyle.MODERATE
    activity_level: Optional[ActivityLevel] = ActivityLevel.MODERATE
    activities_per_day: int = Field(default=2, ge=1, le=6)
    
    accommodation_preferences: AccommodationPreferences = Field(
        default_factory=AccommodationPreferences
    )
    dining_preferences: DiningPreferences = Field(default_factory=DiningPreferences)
    transport_preferences: TransportPreferences = Field(
        default_factory=TransportPreferences
    )
    
    # ==================
    # PHASE 3: REFINEMENT (Nice to have - Optional)
    # ==================
    
    must_visit_places: List[str] = Field(default_factory=list)
    avoid_places: List[str] = Field(default_factory=list)
    already_visited: List[str] = Field(default_factory=list)
    bucket_list_items: List[str] = Field(default_factory=list)
    
    special_occasions: List[SpecialOccasion] = Field(default_factory=list)
    accessibility_needs: AccessibilityNeeds = Field(default_factory=AccessibilityNeeds)
    
    scheduling_preferences: SchedulingPreferences = Field(
        default_factory=SchedulingPreferences
    )
    
    # Travel experience context
    previous_destinations: List[str] = Field(default_factory=list)
    travel_frequency: Optional[str] = None  # "frequent", "occasional", "first_time"
    comfort_with_local_culture: str = "medium"  # "high", "medium", "low"
    
    # ==================
    # METADATA (System use)
    # ==================
    
    phase_completed: int = Field(default=0, ge=0, le=3)
    completion_percentage: float = Field(default=0.0, ge=0, le=100)
    
    # Internal tracking
    fields_collected: List[str] = Field(default_factory=list)
    questions_asked: List[str] = Field(default_factory=list)
    
    class Config:
        json_encoders = {
            date: lambda v: v.isoformat() if v and hasattr(v, 'isoformat') else (v if isinstance(v, str) else None),
            datetime: lambda v: v.isoformat() if v and hasattr(v, 'isoformat') else (v if isinstance(v, str) else None),
        }
        use_enum_values = True
    
    @field_validator('start_date', 'end_date', mode='before')
    @classmethod
    def parse_date(cls, v):
        """Parse date from string or date object"""
        if v is None:
            return None
        if isinstance(v, date):
            return v
        if isinstance(v, str):
            try:
                return date.fromisoformat(v)
            except ValueError:
                return None
        return None
    
    @field_validator('duration_days', mode='after')
    @classmethod
    def sync_duration_with_dates(cls, v, info):
        """Auto-calculate duration from dates if not provided"""
        if v is not None:
            return v
        
        data = info.data
        start = data.get('start_date')
        end = data.get('end_date')
        
        if start and end and isinstance(start, date) and isinstance(end, date):
            return (end - start).days
        
        return v
    
    # ==================
    # HELPER METHODS
    # ==================
    
    def planned_dates(self) -> tuple[Optional[date], Optional[date]]:
        """
        First and last day to plan, both inclusive.
        
        The last day comes from end_date, or from the number of days when there is no
        usable end_date. It is None when neither is known.
        """
        def as_date(value):
            if isinstance(value, str):
                try:
                    return date.fromisoformat(value)
                except ValueError:
                    return None
            return value
        
        start, end = as_date(self.start_date), as_date(self.end_date)
        if start and self.duration_days and (end is None or end < start):
            end = start + timedelta(days=self.duration_days - 1)
        return start, end
    
    def get_missing_essential_fields(self) -> List[Dict[str, str]]:
        """
        Return list of missing Phase 1 (essential) fields with friendly prompts.
        
        SMART LOGIC: Only ask for information that hasn't been provided yet.
        E.g., if user says "3-day trip", don't ask "how many days?"
        
        Returns:
            List of dicts with 'field' and 'question' keys
        """
        missing = []
        
        if not self.destination:
            missing.append({
                "field": "destination",
                "question": "Where would you like to go? 🌍"
            })
        
        # SMART CHECK: Only ask for duration if BOTH duration_days AND date range are missing
        # If user said "3-day trip", duration_days is populated, so don't ask again
        if not self.duration_days and not (self.start_date and self.end_date):
            missing.append({
                "field": "duration",
                "question": "How many days is your trip? 📅"
            })
        
        # SMART CHECK: Only ask for start_date if we have duration but not dates
        # Don't ask for start_date if we don't even have duration yet
        # ✅ ENHANCED: Also check if user provided a flexible date range (e.g., "flexible in April")
        # If start_date and end_date span a full month or more, treat it as sufficient
        has_flexible_date_range = False
        if self.start_date and self.end_date:
            # Ensure dates are date objects (not strings) before subtraction
            start = self.start_date if isinstance(self.start_date, date) else date.fromisoformat(str(self.start_date))
            end = self.end_date if isinstance(self.end_date, date) else date.fromisoformat(str(self.end_date))
            date_range_days = (end - start).days
            # If date range is >= 20 days, it's likely a flexible range like "April" or "Summer"
            has_flexible_date_range = date_range_days >= 20
        
        if not self.start_date and not has_flexible_date_range:
            if self.duration_days:
                # We know duration, now ask when
                missing.append({
                    "field": "start_date",
                    "question": "When does your trip start? 🗓️"
                })
            # Otherwise, we'll ask for duration first
        
        if not self.budget.total:
            missing.append({
                "field": "budget",
                "question": "What's your approximate budget? 💰"
            })
        
        # ✅ CRITICAL: Add travelers check - essential for accurate planning
        # Check if 'num_travelers' was explicitly provided (not just default value)
        travelers_provided = 'num_travelers' in self.fields_collected or (
            self.travelers and (
                self.travelers.adults != 1 or  # Default is 1, so if it's different, user provided it
                self.travelers.children > 0 or 
                self.travelers.infants > 0
            )
        )
        
        if not travelers_provided:
            missing.append({
                "field": "travelers",
                "question": "How many people are traveling? 👥"
            })
        
        return missing
    
    def get_missing_core_fields(self) -> List[Dict[str, str]]:
        """
        Return list of missing Phase 2 (core preferences) fields.
        
        Returns:
            List of dicts with 'field' and 'question' keys
        """
        missing = []
        
        if not self.interests or len(self.interests) == 0:
            missing.append({
                "field": "interests",
                "question": (
                    "What interests you most? (Pick 2-3 or more)\n\n"
                    "🌿 **Nature & Wildlife** - National parks, safaris, bird watching, natural reserves\n"
                    "🏛️ **Culture & History** - Temples, heritage sites, local traditions, historical landmarks\n"
                    "🏖️ **Beach & Relaxation** - Coastal escapes, sunset views, water activities\n"
                    "🥾 **Adventure & Hiking** - Trekking, climbing, outdoor exploration\n"
                    "🍜 **Food & Culinary** - Local cuisine, street food, cooking classes, food tours\n"
                    "📸 **Photography** - Scenic viewpoints, golden hour spots, unique landscapes\n"
                    "🎨 **Art & Museums** - Galleries, exhibitions, cultural centers\n"
                    "🎭 **Entertainment & Nightlife** - Shows, live music, evening entertainment\n"
                    "🛍️ **Shopping** - Local markets, crafts, souvenirs, shopping districts\n"
                    "💆 **Wellness & Spa** - Ayurveda, yoga retreats, meditation, spa treatments\n"
                    "🏃 **Sports & Fitness** - Active experiences, water sports, fitness activities\n"
                    "👨‍👩‍👧‍👦 **Family Activities** - Kid-friendly attractions, family experiences\n"
                    "🌅 **Scenic Views** - Panoramic vistas, sunrise/sunset spots, scenic routes\n"
                    "🚂 **Local Transportation** - Train journeys, tuk-tuk rides, authentic commutes\n"
                    "🤝 **Meeting Locals** - Community experiences, home stays, cultural exchanges"
                )
            })
        
        if not self.travel_style:
            missing.append({
                "field": "travel_style",
                "question": (
                    "How do you like to travel?\n\n"
                    "a) 🧘 **Relaxed** - Slow pace, lots of free time, flexibility\n"
                    "b) ⚖️ **Balanced** - Mix of activities and rest\n"
                    "c) 🏃 **Packed** - See everything, busy schedule!"
                )
            })
        
        if not self.accommodation_preferences.types:
            missing.append({
                "field": "accommodation",
                "question": (
                    "What type of accommodation do you prefer?\n\n"
                    "a) 🏨 **Hotels** (Standard comfort and amenities)\n"
                    "b) 🏩 **Boutique Hotels** (Unique, design-focused)\n"
                    "c) 🏠 **Airbnb/Vacation Rentals** (Home-like, more space)\n"
                    "d) 🏖️ **Resorts** (All-inclusive, beach/pool)\n"
                    "e) 🛏️ **Hostels** (Budget-friendly, social)\n"
                    "f) 🏡 **Guesthouses/B&Bs** (Local charm, personal touch)\n"
                    "g) 🏘️ **Homestays** (Live with locals)\n\n"
                    "You can choose multiple!"
                )
            })
        
        if self.activities_per_day == 2:  # Default value, likely not explicitly set
            missing.append({
                "field": "activities_per_day",
                "question": (
                    "How many activities per day?\n\n"
                    "a) 1-2 activities (🧘 Relaxed pace)\n"
                    "b) 2-3 activities (⚖️ Moderate pace)\n"
                    "c) 4+ activities (🏃 Active pace)"
                )
            })
        
        return missing
    
    def get_missing_refinement_fields(self) -> List[Dict[str, str]]:
        """
        Return list of missing Phase 3 (optional refinement) fields.
        
        Returns:
            List of dicts with 'field' and 'question' keys
        """
        missing = []
        
        if not self.must_visit_places:
            missing.append({
                "field": "must_visit",
                "question": (
                    "Any must-visit places on your list? (Optional)\n\n"
                    "Examples: specific landmarks, neighborhoods, attractions, hidden gems..."
                )
            })
        
        if not self.dining_preferences.dietary and not self.dining_preferences.allergies:
            missing.append({
                "field": "dietary",
                "question": (
                    "Any dietary preferences or restrictions? (Optional)\n\n"
                    "🥗 Vegetarian\n"
                    "🌱 Vegan\n"
                    "🍖 Halal\n"
                    "✡️ Kosher\n"
                    "🌾 Gluten-free\n"
                    "🥜 Nut allergy\n"
                    "🦐 Seafood allergy\n"
                    "🥛 Lactose intolerant\n"
                    "Or let me know your specific needs!"
                )
            })
        
        if not self.special_occasions:
            missing.append({
                "field": "special_occasion",
                "question": (
                    "Celebrating anything special during the trip? (Optional)\n\n"
                    "🎂 Birthday\n"
                    "💍 Anniversary\n"
                    "💒 Honeymoon\n"
                    "🎓 Graduation\n"
                    "🎉 Reunion\n"
                    "🎊 Other celebration\n\n"
                    "I can help arrange special experiences!"
                )
            })
        
        return missing
    
    def is_ready_for_planning(self) -> bool:
        """
        Check if we have minimum required information for trip planning.
        
        Returns:
            True if all essential (Phase 1) fields are present
        """
        return len(self.get_missing_essential_fields()) == 0
    
    def calculate_completion(self) -> float:
        """
        Calculate how complete the trip context is (0-100).
        
        Weighting:
        - Phase 1 (Essential): 50%
        - Phase 2 (Core): 35%
        - Phase 3 (Refinement): 15%
        
        Returns:
            Completion percentage (0-100)
        """
        # Phase 1: Essential fields (50% weight)
        # ✅ UPDATED: Added travelers to essential fields (5 total now)
        phase1_fields = ['destination', 'duration_days', 'start_date', 'budget.total', 'travelers']
        phase1_filled = 0
        
        if self.destination:
            phase1_filled += 1
        if self.duration_days or (self.start_date and self.end_date):
            phase1_filled += 1
        if self.start_date:
            phase1_filled += 1
        if self.budget.total:
            phase1_filled += 1
        # Check if travelers info was explicitly provided (not just default)
        travelers_provided = 'num_travelers' in self.fields_collected or (
            self.travelers and (
                self.travelers.adults != 1 or  # Default is 1
                self.travelers.children > 0 or 
                self.travelers.infants > 0
            )
        )
        if travelers_provided:
            phase1_filled += 1
        
        phase1_score = (phase1_filled / len(phase1_fields)) * 50
        
        # Phase 2: Core preferences (35% weight)
        phase2_checks = [
            len(self.interests) > 0,
            self.travel_style is not None,
            len(self.accommodation_preferences.types) > 0,
            self.activities_per_day != 2 or self.activity_level is not None
        ]
        phase2_filled = sum(phase2_checks)
        phase2_score = (phase2_filled / len(phase2_checks)) * 35
        
        # Phase 3: Refinement (15% weight)
        phase3_checks = [
            len(self.must_visit_places) > 0,
            len(self.special_occasions) > 0,
            len(self.dining_preferences.dietary) > 0 or len(self.dining_preferences.allergies) > 0
        ]
        phase3_filled = sum(phase3_checks)
        phase3_score = (phase3_filled / len(phase3_checks)) * 15
        
        total = phase1_score + phase2_score + phase3_score
        self.completion_percentage = round(total, 1)
        
        # Update phase completed
        if phase1_filled == len(phase1_fields):
            self.phase_completed = max(self.phase_completed, 1)
        if phase1_filled == len(phase1_fields) and phase2_filled >= 3:
            self.phase_completed = max(self.phase_completed, 2)
        if phase1_filled == len(phase1_fields) and phase2_filled == len(phase2_checks):
            self.phase_completed = max(self.phase_completed, 3)
        
        return self.completion_percentage
    
    def to_planner_format(self) -> Dict[str, Any]:
        """
        Convert to format expected by travel-planner-service.
        
        Returns:
            Dict with planner-compatible fields including trip_context for accommodations
        """
        # Calculate duration in days
        start_date, end_date = self.planned_dates()
        duration_days = None
        if start_date and end_date:
            duration_days = (end_date - start_date).days + 1
        
        # Build accommodation preference mapping
        accommodation_types = []
        for acc_type in self.accommodation_preferences.types:
            if acc_type == AccommodationType.HOTEL:
                accommodation_types.append("hotel")
            elif acc_type == AccommodationType.BOUTIQUE_HOTEL:
                accommodation_types.append("boutique")
            elif acc_type == AccommodationType.HOSTEL:
                accommodation_types.append("hostel")
            elif acc_type == AccommodationType.AIRBNB:
                accommodation_types.append("apartment")
            elif acc_type == AccommodationType.RESORT:
                accommodation_types.append("resort")
            else:
                accommodation_types.append(acc_type.value)
        
        # If no specific types, derive from budget
        if not accommodation_types and self.budget.total:
            if self.budget.total >= 5000:
                accommodation_types = ["luxury", "hotel"]
            elif self.budget.total >= 2000:
                accommodation_types = ["comfortable", "hotel"]
            else:
                accommodation_types = ["budget", "hostel"]
        
        # Default to comfortable if nothing specified
        if not accommodation_types:
            accommodation_types = ["comfortable"]
        
        return {
            "user_id": None,  # Filled by caller
            "origin": self.origin,
            "destination": self.destination,
            "depart_date": start_date.isoformat() if start_date else None,
            "return_date": end_date.isoformat() if end_date else None,
            "pax": self.travelers.total_travelers,
            "budget": self.budget.total,
            "budget_currency": self.budget.currency,
            "prefs": {
                "interests": self.interests,
                "accommodation_type": [t.value for t in self.accommodation_preferences.types],
                "activity_level": self.activity_level.value if self.activity_level else None,
                "dietary_restrictions": self.dining_preferences.dietary,
                "must_visit": self.must_visit_places,
                "avoid_places": self.avoid_places
            },
            "experience_queries": self.interests[:3] if self.interests else [],
            # Include accommodations by default if we have enough context
            "include_accommodations": bool(start_date and end_date and self.budget.total),
            # Full trip context for accommodation suggester
            "trip_context": {
                "budget": {
                    "total": self.budget.total,
                    "currency": self.budget.currency,
                    "breakdown": {
                        "accommodation": self.budget.accommodation_percent or 40,
                        "food": self.budget.food_percent or 25,
                        "activities": self.budget.activities_percent or 20,
                        "transport": self.budget.transport_percent or 15
                    }
                },
                "accommodation_preference": {
                    "type": accommodation_types,
                    "star_rating": self.accommodation_preferences.star_rating,
                    "must_have": self.accommodation_preferences.must_have,
                    "budget_per_night": self.accommodation_preferences.budget_per_night
                },
                "duration_days": duration_days,
                "travelers": {
                    "adults": self.travelers.adults,
                    "children": self.travelers.children,
                    "infants": self.travelers.infants,
                    "total": self.travelers.total_travelers
                },
                "dates": {
                    "start": start_date.isoformat() if start_date else None,
                    "end": end_date.isoformat() if end_date else None
                },
                "preferences": {
                    "interests": self.interests,
                    "activity_level": self.activity_level.value if self.activity_level else "moderate",
                    "travel_style": self.travel_style.value if self.travel_style else "moderate"
                }
            }
        }
    
    def update_from_entities(self, entities: Dict[str, Any]) -> List[str]:
        """
        Update context from extracted entities dictionary.
        
        Args:
            entities: Dictionary of extracted entities from user message
            
        Returns:
            List of field names that were updated
        """
        updated = []
        
        # Map extracted entities to context fields
        field_mapping = {
            'destination': 'destination',
            'origin': 'origin',
            'start_date': 'start_date',
            'end_date': 'end_date',
            'duration_days': 'duration_days',  # ✅ ADDED - Maps duration_days from extraction to trip_context
            'budget': ('budget', 'total'),
            'budget_currency': ('budget', 'currency'),
            'num_travelers': ('travelers', 'adults'),
            'accommodation_type': ('accommodation_preferences', 'types'),
            'interests': 'interests',
            'dietary_restrictions': ('dining_preferences', 'dietary'),
            'activity_pace': 'travel_style'
        }
        
        for entity_key, value in entities.items():
            if value is None:
                continue
            
            field_path = field_mapping.get(entity_key)
            if not field_path:
                continue
            
            try:
                if isinstance(field_path, tuple):
                    # Nested field
                    obj = getattr(self, field_path[0])
                    setattr(obj, field_path[1], value)
                else:
                    # Top-level field
                    # ✅ FIX: Deduplicate list fields (e.g. interests)
                    if isinstance(value, list):
                        value = list(dict.fromkeys(value))  # preserve order, remove dupes
                    setattr(self, field_path, value)
                
                updated.append(entity_key)
                if entity_key not in self.fields_collected:
                    self.fields_collected.append(entity_key)
            except Exception:
                pass
        
        # Recalculate completion after update
        self.calculate_completion()
        
        return updated
