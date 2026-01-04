"""
Tests for Progressive Disclosure Travel Planning System

Tests ComprehensiveTripContext and ConversationalFlowManager functionality.
"""

import sys
from pathlib import Path

# Add parent directory to path so we can import chat-service modules
sys.path.insert(0, str(Path(__file__).parent.parent))

import pytest
from datetime import date

from trip_context import (
    ComprehensiveTripContext,
    TravelStyle,
    ActivityLevel,
    BudgetInfo,
    TravelerInfo,
)
from conversational_flow import ConversationalFlowManager


class TestComprehensiveTripContext:
    """Test the ComprehensiveTripContext model"""
    
    def test_empty_context_defaults(self):
        """Test that empty context has sensible defaults"""
        context = ComprehensiveTripContext()
        
        assert context.destination is None
        assert context.travel_style == TravelStyle.MODERATE
        assert context.activity_level == ActivityLevel.MODERATE
        assert context.activities_per_day == 2
        assert context.phase_completed == 0
        assert context.completion_percentage == 0.0
    
    def test_calculate_completion_essential_only(self):
        """Test completion calculation with only essential fields"""
        context = ComprehensiveTripContext(
            destination="Sri Lanka",
            duration_days=5,
            start_date=date(2026, 1, 15),
        )
        context.budget.total = 2000
        
        completion = context.calculate_completion()
        
        assert completion >= 50.0  # Should have all Phase 1 fields
        assert context.phase_completed >= 1
    
    def test_calculate_completion_with_preferences(self):
        """Test completion with core preferences added"""
        context = ComprehensiveTripContext(
            destination="Sri Lanka",
            duration_days=5,
            start_date=date(2026, 1, 15),
            interests=["nature", "relaxation"],
            travel_style=TravelStyle.RELAXED,
        )
        context.budget.total = 2000
        context.accommodation_preferences.types = ["hotel"]
        
        completion = context.calculate_completion()
        
        assert completion > 75.0  # Should have Phase 1 + most Phase 2
        assert context.phase_completed >= 2
    
    def test_get_missing_essential_fields(self):
        """Test detection of missing essential fields"""
        context = ComprehensiveTripContext()
        
        missing = context.get_missing_essential_fields()
        
        assert len(missing) == 4  # destination, duration, start_date, budget
        assert any(m['field'] == 'destination' for m in missing)
        assert any(m['field'] == 'budget' for m in missing)
    
    def test_is_ready_for_planning(self):
        """Test planning readiness check"""
        context = ComprehensiveTripContext()
        
        assert not context.is_ready_for_planning()
        
        # Add essential fields
        context.destination = "Sri Lanka"
        context.duration_days = 5
        context.start_date = date(2026, 1, 15)
        context.budget.total = 2000
        
        assert context.is_ready_for_planning()
    
    def test_update_from_entities(self):
        """Test updating context from extracted entities"""
        context = ComprehensiveTripContext()
        
        entities = {
            "destination": "Sri Lanka",
            "duration_days": 5,
            "budget": 2000,
            "interests": ["nature", "culture"],
            "accommodation_type": ["hotel", "boutique"]
        }
        
        updated = context.update_from_entities(entities)
        
        assert "destination" in updated
        assert context.destination == "Sri Lanka"
        assert context.duration_days == 5
        assert "nature" in context.interests
    
    def test_to_planner_format(self):
        """Test conversion to planner service format"""
        context = ComprehensiveTripContext(
            destination="Sri Lanka",
            origin="New York",
            duration_days=5,
            start_date=date(2026, 1, 15),
            end_date=date(2026, 1, 20),
            interests=["nature", "culture"]
        )
        context.budget.total = 2000
        context.travelers.adults = 2
        
        planner_data = context.to_planner_format()
        
        assert planner_data['destination'] == "Sri Lanka"
        assert planner_data['origin'] == "New York"
        assert planner_data['pax'] == 2
        assert planner_data['budget'] == 2000
        assert "nature" in planner_data['prefs']['interests']


class TestConversationalFlowManager:
    """Test the ConversationalFlowManager"""
    
    def test_initialization(self):
        """Test flow manager initialization"""
        flow = ConversationalFlowManager()
        
        assert flow.context is not None
        assert isinstance(flow.context, ComprehensiveTripContext)
    
    def test_process_user_message_with_entities(self):
        """Test processing a message with extracted entities"""
        flow = ConversationalFlowManager()
        
        entities = {
            "destination": "Sri Lanka",
            "duration_days": 5,
            "budget": 2000
        }
        
        result = flow.process_user_message(
            "I want to visit Sri Lanka for 5 days with $2000",
            entities
        )
        
        assert "destination" in result['updated_fields']
        assert result['completion'] > 0
        assert result['context'].destination == "Sri Lanka"
    
    def test_get_next_question_essential_phase(self):
        """Test getting next question in Phase 1"""
        flow = ConversationalFlowManager()
        
        question = flow.get_next_question()
        
        assert question is not None
        assert any(keyword in question.lower() for keyword in ['where', 'destination', 'go'])
    
    def test_generate_follow_up_questions(self):
        """Test generating multiple follow-up questions"""
        flow = ConversationalFlowManager()
        
        questions = flow.generate_follow_up_questions(max_questions=2)
        
        assert len(questions) <= 2
        assert all(isinstance(q, str) for q in questions)
    
    def test_should_trigger_planning(self):
        """Test planning trigger logic"""
        flow = ConversationalFlowManager()
        
        can_plan, reason = flow.should_trigger_planning()
        assert not can_plan
        
        # Add essential fields
        flow.context.destination = "Sri Lanka"
        flow.context.duration_days = 5
        flow.context.start_date = date(2026, 1, 15)
        flow.context.budget.total = 2000
        
        can_plan, reason = flow.should_trigger_planning()
        assert can_plan
        assert "essential" in reason.lower()
    
    def test_get_conversation_status_message(self):
        """Test status message generation"""
        flow = ConversationalFlowManager()
        
        status = flow.get_conversation_status_message()
        
        assert isinstance(status, str)
        assert len(status) > 0
        
        # Add some context
        flow.context.destination = "Sri Lanka"
        flow.context.calculate_completion()
        
        status = flow.get_conversation_status_message()
        assert "%" in status or "ready" in status.lower()
    
    def test_format_trip_context_for_display(self):
        """Test trip context formatting"""
        flow = ConversationalFlowManager()
        flow.context.destination = "Sri Lanka"
        flow.context.duration_days = 5
        flow.context.start_date = date(2026, 1, 15)
        flow.context.budget.total = 2000
        
        formatted = flow.format_trip_context_for_display()
        
        assert "Sri Lanka" in formatted
        assert "5 days" in formatted or "5" in formatted
        assert "2000" in formatted or "2,000" in formatted
    
    def test_suggest_improvements(self):
        """Test improvement suggestions"""
        flow = ConversationalFlowManager()
        flow.context.destination = "Sri Lanka"
        flow.context.duration_days = 5
        flow.context.start_date = date(2026, 1, 15)
        flow.context.budget.total = 2000
        flow.context.phase_completed = 1
        
        suggestions = flow.suggest_improvements()
        
        assert isinstance(suggestions, list)
        assert len(suggestions) <= 2
    
    def test_export_import_context(self):
        """Test context export and import"""
        flow = ConversationalFlowManager()
        flow.context.destination = "Sri Lanka"
        flow.context.duration_days = 5
        
        exported = flow.export_context()
        
        assert isinstance(exported, dict)
        assert exported['destination'] == "Sri Lanka"
        
        # Create new flow and import
        new_flow = ConversationalFlowManager()
        new_flow.import_context(exported)
        
        assert new_flow.context.destination == "Sri Lanka"
        assert new_flow.context.duration_days == 5


class TestProgressiveDisclosureFlow:
    """Integration tests for the full progressive disclosure flow"""
    
    def test_complete_conversation_flow(self):
        """Test a complete conversation from start to planning"""
        flow = ConversationalFlowManager()
        
        # Turn 1: Destination
        result1 = flow.process_user_message(
            "I want to visit Sri Lanka",
            {"destination": "Sri Lanka"}
        )
        assert result1['completion'] < 50
        assert not flow.should_trigger_planning()[0]
        
        # Turn 2: Duration and dates
        result2 = flow.process_user_message(
            "5 days starting January 15",
            {"duration_days": 5, "start_date": date(2026, 1, 15)}
        )
        assert result2['completion'] < 50
        
        # Turn 3: Budget
        result3 = flow.process_user_message(
            "$2000 budget",
            {"budget": 2000, "budget_currency": "USD"}
        )
        assert result3['completion'] >= 50
        assert flow.should_trigger_planning()[0]  # Now ready!
        
        # Turn 4: Interests (optional but improves plan)
        result4 = flow.process_user_message(
            "I like nature and relaxation",
            {"interests": ["nature", "relaxation"]}
        )
        assert result4['completion'] > 70
        
        # Verify final state
        assert flow.context.destination == "Sri Lanka"
        assert flow.context.duration_days == 5
        assert flow.context.budget.total == 2000
        assert "nature" in flow.context.interests
    
    def test_out_of_order_information(self):
        """Test that system handles info provided in any order"""
        flow = ConversationalFlowManager()
        
        # Start with budget (not typical)
        flow.process_user_message(
            "$2000 budget",
            {"budget": 2000}
        )
        
        # Then interests
        flow.process_user_message(
            "I like adventure",
            {"interests": ["adventure"]}
        )
        
        # Then destination
        flow.process_user_message(
            "Going to Nepal",
            {"destination": "Nepal"}
        )
        
        # Finally duration
        flow.process_user_message(
            "10 days",
            {"duration_days": 10}
        )
        
        # Should still work and be ready
        assert flow.context.destination == "Nepal"
        assert flow.context.budget.total == 2000
        assert "adventure" in flow.context.interests
        assert flow.should_trigger_planning()[0]


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
