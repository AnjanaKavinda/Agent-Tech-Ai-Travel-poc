"""
Conversational Flow Manager for Progressive Disclosure Travel Planning

Manages the conversation flow to collect trip information incrementally:
- Phase 1: Essential info (destination, dates, budget)
- Phase 2: Core preferences (interests, style, accommodation)
- Phase 3: Refinement (must-visit, dietary, special occasions)

Generates contextual, friendly follow-up questions and determines when
to proceed with trip planning.
"""

from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional, Tuple

from trip_context import (
    ComprehensiveTripContext,
    TravelStyle,
    ActivityLevel,
    AccommodationType,
    TransportComfortLevel,
)

logger = logging.getLogger("chat-service.conversational_flow")


class ConversationalFlowManager:
    """
    Manages progressive disclosure conversation flow for trip planning.
    
    Responsibilities:
    - Track what questions have been asked
    - Generate next best questions based on context
    - Determine when enough info is collected
    - Provide friendly, contextual prompts
    """
    
    def __init__(self, trip_context: Optional[ComprehensiveTripContext] = None):
        """
        Initialize flow manager with optional existing context.
        
        Args:
            trip_context: Existing trip context or None for new conversation
        """
        self.context = trip_context or ComprehensiveTripContext()
        
        # Emojis for friendly UI
        self.emojis = {
            "destination": "🌍",
            "dates": "📅",
            "budget": "💰",
            "interests": "✨",
            "accommodation": "🏨",
            "food": "🍽️",
            "activities": "🎯",
            "transport": "🚗",
            "celebration": "🎉",
            "check": "✅",
            "question": "❓",
            "thinking": "💭"
        }
    
    def process_user_message(
        self,
        message: str,
        extracted_entities: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """
        Process user message and update context.
        
        Args:
            message: User's message text
            extracted_entities: Optional pre-extracted entities from LLM
            
        Returns:
            Dict with:
            - updated_fields: List of fields that were updated
            - context: Updated trip context
            - completion: Current completion percentage
        """
        updated_fields = []
        
        if extracted_entities:
            updated_fields = self.context.update_from_entities(extracted_entities)
        
        # Simple keyword detection as fallback - enhanced with more interests
        message_lower = message.lower()
        
        # Interest detection with comprehensive keywords
        interest_keywords = {
            'relaxation': ['relax', 'peaceful', 'calm', 'tranquil', 'spa', 'wellness', 'zen'],
            'adventure': ['adventure', 'hiking', 'trek', 'climb', 'outdoor', 'extreme', 'adrenaline'],
            'culture': ['culture', 'history', 'museum', 'heritage', 'art', 'temple', 'monument', 'historical'],
            'food': ['food', 'cuisine', 'restaurant', 'dining', 'culinary', 'eat', 'foodie', 'gastronomic'],
            'nightlife': ['nightlife', 'bar', 'club', 'party', 'evening', 'night out'],
            'nature': ['nature', 'wildlife', 'animals', 'forest', 'jungle', 'park', 'scenery', 'landscape'],
            'photography': ['photo', 'photography', 'camera', 'picture', 'instagram', 'scenic'],
            'shopping': ['shop', 'shopping', 'market', 'boutique', 'mall', 'souvenir'],
            'beach': ['beach', 'ocean', 'sea', 'coast', 'swimming', 'snorkel', 'dive'],
            'family': ['family', 'kids', 'children', 'kid-friendly'],
            'sports': ['sport', 'fitness', 'gym', 'run', 'bike', 'cycle', 'yoga'],
            'entertainment': ['entertainment', 'show', 'performance', 'theater', 'concert']
        }
        
        for interest, keywords in interest_keywords.items():
            if any(kw in message_lower for kw in keywords):
                if interest not in self.context.interests:
                    self.context.interests.append(interest)
                    updated_fields.append('interests')
        
        # Recalculate completion
        completion = self.context.calculate_completion()
        
        return {
            "updated_fields": list(set(updated_fields)),
            "context": self.context,
            "completion": completion,
            "phase": self.context.phase_completed
        }
    
    def get_next_question(self) -> Optional[str]:
        """
        Get the next most important question to ask the user.
        
        Returns:
            Question string or None if no more questions needed
        """
        # Phase 1: Essential fields
        missing_essential = self.context.get_missing_essential_fields()
        if missing_essential:
            next_field = missing_essential[0]
            # Track that we're asking this question
            if next_field['question'] not in self.context.questions_asked:
                self.context.questions_asked.append(next_field['question'])
            return next_field['question']
        
        # Phase 2: Core preferences
        missing_core = self.context.get_missing_core_fields()
        if missing_core and self.context.phase_completed >= 1:
            next_field = missing_core[0]
            if next_field['question'] not in self.context.questions_asked:
                self.context.questions_asked.append(next_field['question'])
            return next_field['question']
        
        # Phase 3: Optional refinement (only if core is complete)
        if self.context.phase_completed >= 2:
            missing_refinement = self.context.get_missing_refinement_fields()
            if missing_refinement:
                next_field = missing_refinement[0]
                if next_field['question'] not in self.context.questions_asked:
                    self.context.questions_asked.append(next_field['question'])
                return next_field['question']
        
        return None
    
    def generate_follow_up_questions(
        self,
        max_questions: int = 2,
        include_optional: bool = False
    ) -> List[str]:
        """
        Generate a list of prioritized follow-up questions.
        
        Args:
            max_questions: Maximum number of questions to return
            include_optional: Whether to include Phase 3 optional questions
            
        Returns:
            List of question strings
        """
        questions = []
        
        # Priority 1: Essential (Phase 1)
        missing_essential = self.context.get_missing_essential_fields()
        for item in missing_essential[:max_questions]:
            questions.append(item['question'])
        
        # Priority 2: Core (Phase 2)
        if len(questions) < max_questions:
            missing_core = self.context.get_missing_core_fields()
            remaining = max_questions - len(questions)
            for item in missing_core[:remaining]:
                questions.append(item['question'])
        
        # Priority 3: Optional (Phase 3) - only if requested
        if include_optional and len(questions) < max_questions:
            missing_refinement = self.context.get_missing_refinement_fields()
            remaining = max_questions - len(questions)
            for item in missing_refinement[:remaining]:
                questions.append(item['question'])
        
        # Track asked questions
        for q in questions:
            if q not in self.context.questions_asked:
                self.context.questions_asked.append(q)
        
        return questions
    
    def get_conversation_status_message(self) -> str:
        """
        Generate a friendly status message about the trip planning progress.
        
        Returns:
            Friendly status message string
        """
        completion = self.context.completion_percentage
        phase = self.context.phase_completed
        
        if completion == 0:
            return (
                f"{self.emojis['thinking']} Let's plan your perfect trip! "
                "I just need a few details to get started."
            )
        elif completion < 50:
            return (
                f"{self.emojis['check']} Great start! I'm {completion:.0f}% ready to create your plan. "
                "Just a few more questions..."
            )
        elif completion < 75:
            return (
                f"{self.emojis['check']} Excellent! I'm {completion:.0f}% ready. "
                "We have the essentials. A couple more preferences would help me personalize your trip."
            )
        elif completion < 100:
            return (
                f"{self.emojis['check']} Almost there! I'm {completion:.0f}% ready. "
                "I can start planning now, or you can answer a few optional questions to refine further."
            )
        else:
            return (
                f"{self.emojis['check']} Perfect! I have everything I need to create your customized travel plan!"
            )
    
    def should_trigger_planning(self) -> Tuple[bool, str]:
        """
        Determine if we should trigger the travel planner.
        
        Returns:
            Tuple of (should_plan: bool, reason: str)
        """
        if not self.context.is_ready_for_planning():
            missing = self.context.get_missing_essential_fields()
            missing_fields = ", ".join([m['field'] for m in missing])
            return False, f"Missing essential info: {missing_fields}"
        
        # Ready for basic planning
        if self.context.phase_completed >= 1:
            return True, "Essential information collected"
        
        return False, "Collecting essential information"
    
    def generate_contextual_prompt(
        self,
        agent_response: str,
        include_status: bool = True
    ) -> str:
        """
        Generate a complete response including agent reply, status, and follow-up.
        
        Args:
            agent_response: The agent's response to the user
            include_status: Whether to include completion status
            
        Returns:
            Complete response string with follow-ups
        """
        parts = [agent_response]
        
        # Add status if requested and not complete
        if include_status and self.context.completion_percentage < 100:
            status_msg = self.get_conversation_status_message()
            parts.append(f"\n\n{status_msg}")
        
        # Add next question if available and planning not ready
        can_plan, _ = self.should_trigger_planning()
        if not can_plan or self.context.completion_percentage < 75:
            next_q = self.get_next_question()
            if next_q:
                parts.append(f"\n\n{next_q}")
        
        return "\n".join(parts)
    
    def get_trip_summary(self) -> Dict[str, Any]:
        """
        Generate a summary of collected trip information.
        
        Returns:
            Dict with trip summary
        """
        # Helper function to safely format dates
        def format_date(d):
            if d is None:
                return None
            if isinstance(d, str):
                return d
            return d.isoformat()
        
        summary = {
            "destination": self.context.destination,
            "duration": self.context.duration_days,
            "dates": {
                "start": format_date(self.context.start_date),
                "end": format_date(self.context.end_date)
            },
            "budget": {
                "total": self.context.budget.total,
                "currency": self.context.budget.currency
            },
            "travelers": self.context.travelers.total_travelers,
            "interests": self.context.interests,
            "style": (self.context.travel_style.value if hasattr(self.context.travel_style, 'value') else self.context.travel_style) if self.context.travel_style else None,
            "completion": self.context.completion_percentage,
            "phase": self.context.phase_completed
        }
        
        return summary
    
    def suggest_improvements(self) -> List[str]:
        """
        Suggest what additional info would improve the travel plan.
        
        Returns:
            List of improvement suggestions
        """
        suggestions = []
        
        # Check Phase 2 completeness
        missing_core = self.context.get_missing_core_fields()
        if missing_core and self.context.phase_completed >= 1:
            suggestions.append(
                f"Adding your {missing_core[0]['field']} preference would help me personalize your itinerary"
            )
        
        # Check if interests are specific enough
        if len(self.context.interests) < 2:
            suggestions.append(
                "Sharing 2-3 specific interests would help me find the perfect activities for you"
            )
        
        # Check if must-visit places specified
        if not self.context.must_visit_places and self.context.phase_completed >= 2:
            suggestions.append(
                "Let me know if there are any must-visit places you have in mind"
            )
        
        # Check dietary preferences
        if (not self.context.dining_preferences.dietary and 
            not self.context.dining_preferences.allergies and
            self.context.phase_completed >= 2):
            suggestions.append(
                "Mentioning any dietary preferences would help me recommend better restaurants"
            )
        
        return suggestions[:2]  # Return top 2 suggestions
    
    def format_trip_context_for_display(self) -> str:
        """
        Format the collected trip context in a user-friendly way.
        
        Returns:
            Formatted string displaying trip details
        """
        lines = []
        
        if self.context.destination:
            duration_text = f"{self.context.duration_days} days" if self.context.duration_days else "TBD"
            lines.append(f"{self.emojis['destination']} **Destination:** {self.context.destination} ({duration_text})")
        
        if self.context.start_date:
            # Handle both date objects and strings
            if isinstance(self.context.start_date, str):
                start_date_str = self.context.start_date
            else:
                start_date_str = self.context.start_date.strftime('%b %d, %Y')
            
            lines.append(f"{self.emojis['dates']} **Dates:** {start_date_str}")
            
            if self.context.end_date:
                if isinstance(self.context.end_date, str):
                    end_date_str = self.context.end_date
                else:
                    end_date_str = self.context.end_date.strftime('%b %d, %Y')
                lines[-1] += f" to {end_date_str}"
        
        if self.context.budget.total:
            lines.append(
                f"{self.emojis['budget']} **Budget:** "
                f"{self.context.budget.currency} {self.context.budget.total:,.0f}"
            )
        
        if self.context.travelers.total_travelers > 1:
            lines.append(
                f"👥 **Travelers:** {self.context.travelers.total_travelers} "
                f"({self.context.travelers.adults} adults"
            )
            if self.context.travelers.children > 0:
                lines[-1] += f", {self.context.travelers.children} children"
            lines[-1] += ")"
        
        if self.context.interests:
            interests_str = ", ".join(self.context.interests[:5])
            lines.append(f"{self.emojis['interests']} **Interests:** {interests_str}")
        
        if self.context.travel_style:
            # Handle both enum and string values
            style_value = self.context.travel_style.value if hasattr(self.context.travel_style, 'value') else self.context.travel_style
            lines.append(f"✈️ **Travel Style:** {style_value.title() if isinstance(style_value, str) else style_value}")
        
        if self.context.must_visit_places:
            places_str = ", ".join(self.context.must_visit_places[:3])
            lines.append(f"{self.emojis['check']} **Must Visit:** {places_str}")
        
        if not lines:
            return "No trip details collected yet."
        
        return "\n".join(lines)
    
    def reset_context(self):
        """Reset the trip context for a new planning session."""
        self.context = ComprehensiveTripContext()
        logger.info("Trip context reset for new planning session")
    
    def export_context(self) -> Dict[str, Any]:
        """
        Export trip context as dictionary for storage/transmission.
        
        Returns:
            Dict representation of trip context
        """
        return self.context.model_dump()
    
    def import_context(self, context_dict: Dict[str, Any]):
        """
        Import trip context from dictionary.
        
        Args:
            context_dict: Dictionary representation of trip context
        """
        try:
            self.context = ComprehensiveTripContext(**context_dict)
            logger.info(f"Trip context imported (completion: {self.context.completion_percentage}%)")
        except Exception as e:
            logger.error(f"Failed to import trip context: {e}")
            self.context = ComprehensiveTripContext()


# Utility function for quick status check
def get_quick_status(context: ComprehensiveTripContext) -> str:
    """
    Get a quick one-line status of trip planning progress.
    
    Args:
        context: Trip context to check
        
    Returns:
        One-line status string
    """
    completion = context.completion_percentage
    
    if completion < 25:
        return "Just getting started..."
    elif completion < 50:
        return "Collecting essential details..."
    elif completion < 75:
        return "Building your personalized plan..."
    else:
        return "Ready to create your perfect itinerary!"
