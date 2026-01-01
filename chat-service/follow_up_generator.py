"""
Intelligent Follow-up Question Generator for Chat Service

This module provides context-aware follow-up question generation to ensure
complete trip information is collected before invoking the travel planner service.
"""

from typing import List, Dict, Optional, Any
from datetime import datetime, date
from pydantic import BaseModel, Field


class TripPlanningContext(BaseModel):
    """Represents the current state of trip planning conversation"""
    
    # Core trip information
    destination: Optional[str] = None
    origin: Optional[str] = None
    start_date: Optional[date] = None
    end_date: Optional[date] = None
    
    # Travel preferences
    budget: Optional[float] = None
    budget_currency: str = "USD"
    num_travelers: Optional[int] = None
    accommodation_type: Optional[str] = None  # hotel, hostel, airbnb, etc.
    
    # Interests and preferences
    interests: List[str] = Field(default_factory=list)  # culture, adventure, food, etc.
    dietary_restrictions: List[str] = Field(default_factory=list)
    activity_pace: Optional[str] = None  # relaxed, moderate, packed
    
    # Additional context
    special_requirements: List[str] = Field(default_factory=list)
    previous_visits: bool = False
    
    class Config:
        json_encoders = {
            date: lambda v: v.isoformat() if v else None
        }


class FollowUpGenerator:
    """Generates intelligent follow-up questions based on missing trip information"""
    
    REQUIRED_FIELDS = {
        'destination': 'Where would you like to travel?',
        'start_date': 'When would you like to start your trip?',
        'end_date': 'When would you like to end your trip?',
        'num_travelers': 'How many people will be traveling?'
    }
    
    RECOMMENDED_FIELDS = {
        'budget': 'What is your approximate budget for this trip?',
        'interests': 'What are your main interests? (e.g., culture, adventure, food, nightlife)',
        'accommodation_type': 'What type of accommodation do you prefer?',
        'activity_pace': 'What pace do you prefer for activities?',
        'dietary_restrictions': 'Do you have any dietary restrictions or preferences?'
    }
    
    CONTEXTUAL_QUESTIONS = {
        'multi_city': [
            "Would you like to visit multiple cities during your trip?",
            "Are you interested in a multi-city itinerary?"
        ],
        'budget_clarification': [
            "Is this budget per person or for the entire group?",
            "Does this budget include flights and accommodation, or just activities?"
        ],
        'date_flexibility': [
            "Are your travel dates flexible by a few days?",
            "Do you have any date constraints (weekends, holidays, etc.)?"
        ],
        'travel_style': [
            "Do you prefer a structured itinerary or flexibility?",
            "Are you interested in guided tours or independent exploration?"
        ]
    }
    
    def __init__(self):
        self.context = TripPlanningContext()
    
    def update_context_from_message(self, message: str, extracted_entities: Dict[str, Any] = None) -> None:
        """
        Update trip context from user message and extracted entities.
        
        Args:
            message: The user's message text
            extracted_entities: Optional dict of pre-extracted entities from LLM
        """
        if extracted_entities:
            # Update from extracted entities (from LLM processing)
            for field, value in extracted_entities.items():
                if hasattr(self.context, field) and value is not None:
                    setattr(self.context, field, value)
        
        # Basic keyword detection as fallback
        message_lower = message.lower()
        
        # Detect budget mentions
        if any(word in message_lower for word in ['budget', '$', 'usd', 'eur', 'cost']):
            # Let LLM extract actual amount
            pass
        
        # Detect interest keywords
        interest_keywords = {
            'culture': ['museum', 'history', 'culture', 'heritage', 'art'],
            'adventure': ['adventure', 'hiking', 'trek', 'climb', 'outdoor'],
            'food': ['food', 'cuisine', 'restaurant', 'dining', 'culinary'],
            'nightlife': ['nightlife', 'bar', 'club', 'party'],
            'relaxation': ['relax', 'spa', 'beach', 'peaceful', 'quiet']
        }
        
        for interest, keywords in interest_keywords.items():
            if any(kw in message_lower for kw in keywords):
                if interest not in self.context.interests:
                    self.context.interests.append(interest)
    
    def get_missing_required_fields(self) -> List[str]:
        """Returns list of required fields that are still missing"""
        missing = []
        for field in self.REQUIRED_FIELDS.keys():
            value = getattr(self.context, field)
            if value is None:
                missing.append(field)
        return missing
    
    def get_missing_recommended_fields(self) -> List[str]:
        """Returns list of recommended fields that are still missing"""
        missing = []
        for field in self.RECOMMENDED_FIELDS.keys():
            value = getattr(self.context, field)
            if field == 'interests':
                if not value or len(value) == 0:
                    missing.append(field)
            elif value is None:
                missing.append(field)
        return missing
    
    def is_ready_for_planning(self) -> bool:
        """Check if we have minimum required information for trip planning"""
        required_missing = self.get_missing_required_fields()
        return len(required_missing) == 0
    
    def get_completion_percentage(self) -> float:
        """Calculate how complete the trip context is (0-100)"""
        total_fields = len(self.REQUIRED_FIELDS) + len(self.RECOMMENDED_FIELDS)
        
        filled = 0
        # Count required fields
        for field in self.REQUIRED_FIELDS.keys():
            if getattr(self.context, field) is not None:
                filled += 1
        
        # Count recommended fields
        for field in self.RECOMMENDED_FIELDS.keys():
            value = getattr(self.context, field)
            # For list fields, check if they have content
            if field in ['interests', 'dietary_restrictions']:
                if value and len(value) > 0:
                    filled += 1
            elif value is not None:
                filled += 1
        
        return (filled / total_fields) * 100
    
    def generate_follow_up_questions(self, max_questions: int = 2) -> List[str]:
        """
        Generate prioritized follow-up questions based on missing information.
        
        Args:
            max_questions: Maximum number of questions to return
            
        Returns:
            List of follow-up question strings
        """
        questions = []
        
        # Priority 1: Required fields
        missing_required = self.get_missing_required_fields()
        for field in missing_required[:max_questions]:
            questions.append(self.REQUIRED_FIELDS[field])
        
        # Priority 2: Recommended fields (if space available)
        if len(questions) < max_questions:
            missing_recommended = self.get_missing_recommended_fields()
            remaining_slots = max_questions - len(questions)
            for field in missing_recommended[:remaining_slots]:
                questions.append(self.RECOMMENDED_FIELDS[field])
        
        # Priority 3: Contextual questions (if we have basic info)
        if len(questions) < max_questions and self.is_ready_for_planning():
            questions.extend(self._get_contextual_questions(max_questions - len(questions)))
        
        return questions
    
    def _get_contextual_questions(self, max_questions: int) -> List[str]:
        """Generate contextual questions based on current trip context"""
        questions = []
        
        # Ask about multi-city if trip is longer than 3 days
        if self.context.start_date and self.context.end_date:
            duration = (self.context.end_date - self.context.start_date).days
            if duration > 3 and len(questions) < max_questions:
                questions.append(self.CONTEXTUAL_QUESTIONS['multi_city'][0])
        
        # Ask about budget clarification if budget is set but group size unknown
        if self.context.budget and self.context.num_travelers and self.context.num_travelers > 1:
            if len(questions) < max_questions:
                questions.append(self.CONTEXTUAL_QUESTIONS['budget_clarification'][0])
        
        # Ask about travel style preferences
        if not self.context.activity_pace and len(questions) < max_questions:
            questions.append(self.CONTEXTUAL_QUESTIONS['travel_style'][0])
        
        return questions
    
    def generate_confirmation_summary(self) -> str:
        """Generate a summary of collected information for user confirmation"""
        summary_parts = []
        
        if self.context.destination:
            summary_parts.append(f"**Destination:** {self.context.destination}")
        
        if self.context.start_date and self.context.end_date:
            duration = (self.context.end_date - self.context.start_date).days
            summary_parts.append(
                f"**Dates:** {self.context.start_date.strftime('%B %d, %Y')} to "
                f"{self.context.end_date.strftime('%B %d, %Y')} ({duration} days)"
            )
        
        if self.context.num_travelers:
            travelers_text = "traveler" if self.context.num_travelers == 1 else "travelers"
            summary_parts.append(f"**Travelers:** {self.context.num_travelers} {travelers_text}")
        
        if self.context.budget:
            summary_parts.append(f"**Budget:** {self.context.budget_currency} {self.context.budget:,.2f}")
        
        if self.context.interests:
            summary_parts.append(f"**Interests:** {', '.join(self.context.interests)}")
        
        if self.context.accommodation_type:
            summary_parts.append(f"**Accommodation:** {self.context.accommodation_type}")
        
        if self.context.dietary_restrictions:
            summary_parts.append(f"**Dietary Restrictions:** {', '.join(self.context.dietary_restrictions)}")
        
        summary = "\n".join(summary_parts)
        
        completion = self.get_completion_percentage()
        summary += f"\n\n*Trip planning information: {completion:.0f}% complete*"
        
        return summary
    
    def validate_for_planner_service(self) -> tuple[bool, List[str]]:
        """
        Validate if context is complete enough for planner service.
        
        Returns:
            Tuple of (is_valid, list of validation errors)
        """
        errors = []
        
        # Check required fields
        missing_required = self.get_missing_required_fields()
        if missing_required:
            errors.append(f"Missing required information: {', '.join(missing_required)}")
        
        # Validate date range
        if self.context.start_date and self.context.end_date:
            if self.context.end_date <= self.context.start_date:
                errors.append("End date must be after start date")
            
            # Check if dates are in the past
            if self.context.start_date < date.today():
                errors.append("Start date cannot be in the past")
            
            # Check if trip is too long (e.g., > 30 days might need special handling)
            duration = (self.context.end_date - self.context.start_date).days
            if duration > 30:
                errors.append("Trip duration exceeds 30 days - please contact us for custom planning")
        
        # Validate budget if provided
        if self.context.budget is not None and self.context.budget <= 0:
            errors.append("Budget must be a positive number")
        
        # Validate number of travelers
        if self.context.num_travelers is not None and self.context.num_travelers <= 0:
            errors.append("Number of travelers must be at least 1")
        
        is_valid = len(errors) == 0
        return is_valid, errors
    
    def to_planner_request(self) -> Dict[str, Any]:
        """
        Convert trip context to planner service request format.
        
        Returns:
            Dictionary formatted for travel-planner-service API
        """
        request = {
            "destination": self.context.destination,
            "start_date": self.context.start_date.isoformat() if self.context.start_date else None,
            "end_date": self.context.end_date.isoformat() if self.context.end_date else None,
            "num_travelers": self.context.num_travelers or 1,
        }
        
        # Add optional fields if present
        if self.context.budget:
            request["budget"] = {
                "amount": self.context.budget,
                "currency": self.context.budget_currency
            }
        
        if self.context.interests:
            request["interests"] = self.context.interests
        
        if self.context.accommodation_type:
            request["accommodation_type"] = self.context.accommodation_type
        
        if self.context.dietary_restrictions:
            request["dietary_restrictions"] = self.context.dietary_restrictions
        
        if self.context.activity_pace:
            request["activity_pace"] = self.context.activity_pace
        
        return request
    
    def reset(self):
        """Reset the trip context to start fresh"""
        self.context = TripPlanningContext()


# Example usage and testing
if __name__ == "__main__":
    # Example 1: Basic flow with missing information
    print("=== Example 1: Basic Flow ===")
    generator = FollowUpGenerator()
    
    # Simulate user message
    generator.update_context_from_message(
        "I want to visit Paris",
        extracted_entities={"destination": "Paris"}
    )
    
    print(f"Ready for planning: {generator.is_ready_for_planning()}")
    print(f"Completion: {generator.get_completion_percentage():.0f}%")
    print(f"Follow-up questions: {generator.generate_follow_up_questions()}")
    
    # Add more information
    generator.update_context_from_message(
        "I'll be there from June 1st to June 5th with 2 friends",
        extracted_entities={
            "start_date": date(2024, 6, 1),
            "end_date": date(2024, 6, 5),
            "num_travelers": 3
        }
    )
    
    print(f"\nAfter update - Ready: {generator.is_ready_for_planning()}")
    print(f"Completion: {generator.get_completion_percentage():.0f}%")
    print(f"Follow-up questions: {generator.generate_follow_up_questions()}")
    
    # Example 2: Validation
    print("\n=== Example 2: Validation ===")
    is_valid, errors = generator.validate_for_planner_service()
    print(f"Valid for planning: {is_valid}")
    if not is_valid:
        print(f"Errors: {errors}")
    
    # Example 3: Confirmation summary
    print("\n=== Example 3: Confirmation Summary ===")
    generator.context.budget = 1500.0
    generator.context.interests = ["culture", "food"]
    print(generator.generate_confirmation_summary())
    
    # Example 4: Planner request
    print("\n=== Example 4: Planner Request ===")
    print(generator.to_planner_request())
