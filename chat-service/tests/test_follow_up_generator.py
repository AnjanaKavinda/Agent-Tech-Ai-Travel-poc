"""
Comprehensive tests for follow-up question generator

Run with: pytest test_follow_up_generator.py -v
"""

import pytest
from datetime import date, timedelta
from follow_up_generator import FollowUpGenerator, TripPlanningContext


class TestTripPlanningContext:
    """Test the TripPlanningContext model"""
    
    def test_empty_context(self):
        """Test creating empty context"""
        context = TripPlanningContext()
        assert context.destination is None
        assert context.start_date is None
        assert context.num_travelers is None
        assert context.interests == []
    
    def test_context_with_values(self):
        """Test context with initial values"""
        context = TripPlanningContext(
            destination="Paris",
            num_travelers=2,
            interests=["culture", "food"]
        )
        assert context.destination == "Paris"
        assert context.num_travelers == 2
        assert len(context.interests) == 2


class TestFollowUpGenerator:
    """Test the FollowUpGenerator class"""
    
    def test_initialization(self):
        """Test generator initialization"""
        generator = FollowUpGenerator()
        assert generator.context is not None
        assert generator.context.destination is None
    
    def test_update_from_entities(self):
        """Test updating context from extracted entities"""
        generator = FollowUpGenerator()
        
        entities = {
            "destination": "Tokyo",
            "num_travelers": 2,
            "budget": 3000.0
        }
        
        generator.update_context_from_message("I want to visit Tokyo", entities)
        
        assert generator.context.destination == "Tokyo"
        assert generator.context.num_travelers == 2
        assert generator.context.budget == 3000.0
    
    def test_keyword_detection(self):
        """Test automatic interest detection from keywords"""
        generator = FollowUpGenerator()
        
        message = "I love museums and want to try local cuisine"
        generator.update_context_from_message(message)
        
        # Should detect culture and food interests
        assert "culture" in generator.context.interests or "food" in generator.context.interests


class TestMissingFields:
    """Test detection of missing required and recommended fields"""
    
    def test_all_missing(self):
        """Test when all fields are missing"""
        generator = FollowUpGenerator()
        
        missing_required = generator.get_missing_required_fields()
        missing_recommended = generator.get_missing_recommended_fields()
        
        assert "destination" in missing_required
        assert "start_date" in missing_required
        assert "end_date" in missing_required
        assert "num_travelers" in missing_required
        
        assert "budget" in missing_recommended
        assert "interests" in missing_recommended
    
    def test_partial_missing(self):
        """Test when some fields are filled"""
        generator = FollowUpGenerator()
        generator.context.destination = "Paris"
        generator.context.num_travelers = 2
        
        missing_required = generator.get_missing_required_fields()
        
        assert "destination" not in missing_required
        assert "num_travelers" not in missing_required
        assert "start_date" in missing_required
        assert "end_date" in missing_required
    
    def test_all_required_filled(self):
        """Test when all required fields are filled"""
        generator = FollowUpGenerator()
        generator.context.destination = "London"
        generator.context.start_date = date(2024, 6, 1)
        generator.context.end_date = date(2024, 6, 5)
        generator.context.num_travelers = 1
        
        missing_required = generator.get_missing_required_fields()
        assert len(missing_required) == 0


class TestReadinessCheck:
    """Test if context is ready for trip planning"""
    
    def test_not_ready_empty(self):
        """Test not ready with empty context"""
        generator = FollowUpGenerator()
        assert generator.is_ready_for_planning() is False
    
    def test_not_ready_partial(self):
        """Test not ready with partial information"""
        generator = FollowUpGenerator()
        generator.context.destination = "Paris"
        generator.context.num_travelers = 2
        
        assert generator.is_ready_for_planning() is False
    
    def test_ready_with_required(self):
        """Test ready when all required fields are filled"""
        generator = FollowUpGenerator()
        generator.context.destination = "Rome"
        generator.context.start_date = date(2024, 7, 1)
        generator.context.end_date = date(2024, 7, 7)
        generator.context.num_travelers = 3
        
        assert generator.is_ready_for_planning() is True


class TestCompletionPercentage:
    """Test completion percentage calculation"""
    
    def test_zero_completion(self):
        """Test 0% completion with empty context"""
        generator = FollowUpGenerator()
        completion = generator.get_completion_percentage()
        assert completion == 0.0
    
    def test_partial_completion(self):
        """Test partial completion"""
        generator = FollowUpGenerator()
        generator.context.destination = "Barcelona"
        generator.context.num_travelers = 2
        
        completion = generator.get_completion_percentage()
        assert 0 < completion < 100
    
    def test_full_completion(self):
        """Test 100% completion"""
        generator = FollowUpGenerator()
        
        # Fill all required fields
        generator.context.destination = "Amsterdam"
        generator.context.start_date = date(2024, 8, 1)
        generator.context.end_date = date(2024, 8, 5)
        generator.context.num_travelers = 2
        
        # Fill all recommended fields
        generator.context.budget = 2000.0
        generator.context.interests = ["culture"]
        generator.context.accommodation_type = "hotel"
        generator.context.activity_pace = "moderate"
        generator.context.dietary_restrictions = ["none"]  # At least one item for list
        
        completion = generator.get_completion_percentage()
        assert completion == 100.0


class TestFollowUpQuestionGeneration:
    """Test follow-up question generation"""
    
    def test_empty_context_questions(self):
        """Test questions for empty context"""
        generator = FollowUpGenerator()
        
        questions = generator.generate_follow_up_questions(max_questions=2)
        
        assert len(questions) <= 2
        assert any("destination" in q.lower() or "travel" in q.lower() for q in questions)
    
    def test_partial_context_questions(self):
        """Test questions prioritize missing required fields"""
        generator = FollowUpGenerator()
        generator.context.destination = "Vienna"
        
        questions = generator.generate_follow_up_questions(max_questions=2)
        
        # Should ask about start_date, end_date, or num_travelers (required)
        assert len(questions) <= 2
        assert any(
            "when" in q.lower() or "date" in q.lower() or "people" in q.lower() or "travelers" in q.lower()
            for q in questions
        )
    
    def test_complete_required_asks_recommended(self):
        """Test that recommended questions come after required"""
        generator = FollowUpGenerator()
        
        # Fill all required
        generator.context.destination = "Berlin"
        generator.context.start_date = date(2024, 9, 1)
        generator.context.end_date = date(2024, 9, 7)
        generator.context.num_travelers = 2
        
        questions = generator.generate_follow_up_questions(max_questions=2)
        
        # Should now ask about budget, interests, etc.
        assert len(questions) <= 2
        assert any(
            "budget" in q.lower() or "interest" in q.lower() or "accommodation" in q.lower()
            for q in questions
        )
    
    def test_contextual_questions(self):
        """Test contextual questions for complete basic info"""
        generator = FollowUpGenerator()
        
        # Fill required + recommended
        generator.context.destination = "Prague"
        generator.context.start_date = date(2024, 10, 1)
        generator.context.end_date = date(2024, 10, 5)  # 4 days - triggers multi-city question
        generator.context.num_travelers = 2
        generator.context.budget = 1500.0
        generator.context.interests = ["culture"]
        
        questions = generator.generate_follow_up_questions(max_questions=2)
        
        # Should ask contextual questions (multi-city, budget clarification, etc.)
        assert len(questions) <= 2


class TestConfirmationSummary:
    """Test confirmation summary generation"""
    
    def test_empty_summary(self):
        """Test summary with empty context"""
        generator = FollowUpGenerator()
        summary = generator.generate_confirmation_summary()
        
        assert "0% complete" in summary.lower() or "0%" in summary
    
    def test_partial_summary(self):
        """Test summary with partial information"""
        generator = FollowUpGenerator()
        generator.context.destination = "Copenhagen"
        generator.context.num_travelers = 2
        
        summary = generator.generate_confirmation_summary()
        
        assert "Copenhagen" in summary
        assert "2" in summary
    
    def test_complete_summary(self):
        """Test summary with complete information"""
        generator = FollowUpGenerator()
        
        generator.context.destination = "Stockholm"
        generator.context.start_date = date(2024, 11, 1)
        generator.context.end_date = date(2024, 11, 7)
        generator.context.num_travelers = 3
        generator.context.budget = 3000.0
        generator.context.interests = ["culture", "food"]
        
        summary = generator.generate_confirmation_summary()
        
        assert "Stockholm" in summary
        assert "November" in summary
        assert "3" in summary
        assert "3000" in summary or "3,000" in summary
        assert "culture" in summary.lower()
        assert "food" in summary.lower()


class TestValidation:
    """Test validation logic"""
    
    def test_validation_missing_required(self):
        """Test validation fails with missing required fields"""
        generator = FollowUpGenerator()
        generator.context.destination = "Oslo"
        
        is_valid, errors = generator.validate_for_planner_service()
        
        assert is_valid is False
        assert len(errors) > 0
        assert any("missing" in err.lower() for err in errors)
    
    def test_validation_invalid_dates(self):
        """Test validation fails with invalid date range"""
        generator = FollowUpGenerator()
        
        generator.context.destination = "Helsinki"
        generator.context.start_date = date(2024, 12, 10)
        generator.context.end_date = date(2024, 12, 5)  # End before start!
        generator.context.num_travelers = 2
        
        is_valid, errors = generator.validate_for_planner_service()
        
        assert is_valid is False
        assert any("date" in err.lower() for err in errors)
    
    def test_validation_past_dates(self):
        """Test validation fails with past dates"""
        generator = FollowUpGenerator()
        
        generator.context.destination = "Reykjavik"
        generator.context.start_date = date(2020, 1, 1)  # Past date
        generator.context.end_date = date(2020, 1, 5)
        generator.context.num_travelers = 1
        
        is_valid, errors = generator.validate_for_planner_service()
        
        assert is_valid is False
        assert any("past" in err.lower() for err in errors)
    
    def test_validation_negative_budget(self):
        """Test validation fails with negative budget"""
        generator = FollowUpGenerator()
        
        generator.context.destination = "Dublin"
        generator.context.start_date = date(2025, 1, 1)
        generator.context.end_date = date(2025, 1, 5)
        generator.context.num_travelers = 2
        generator.context.budget = -500.0  # Negative!
        
        is_valid, errors = generator.validate_for_planner_service()
        
        assert is_valid is False
        assert any("budget" in err.lower() for err in errors)
    
    def test_validation_valid_context(self):
        """Test validation passes with valid context"""
        generator = FollowUpGenerator()
        
        future_date = date.today() + timedelta(days=30)
        
        generator.context.destination = "Edinburgh"
        generator.context.start_date = future_date
        generator.context.end_date = future_date + timedelta(days=4)
        generator.context.num_travelers = 2
        
        is_valid, errors = generator.validate_for_planner_service()
        
        assert is_valid is True
        assert len(errors) == 0


class TestPlannerRequest:
    """Test conversion to planner service request format"""
    
    def test_basic_request(self):
        """Test basic planner request with required fields only"""
        generator = FollowUpGenerator()
        
        future_date = date.today() + timedelta(days=60)
        
        generator.context.destination = "Brussels"
        generator.context.start_date = future_date
        generator.context.end_date = future_date + timedelta(days=3)
        generator.context.num_travelers = 1
        
        request = generator.to_planner_request()
        
        assert request["destination"] == "Brussels"
        assert request["start_date"] == future_date.isoformat()
        assert request["end_date"] == (future_date + timedelta(days=3)).isoformat()
        assert request["num_travelers"] == 1
    
    def test_complete_request(self):
        """Test complete planner request with all fields"""
        generator = FollowUpGenerator()
        
        future_date = date.today() + timedelta(days=90)
        
        generator.context.destination = "Lisbon"
        generator.context.start_date = future_date
        generator.context.end_date = future_date + timedelta(days=5)
        generator.context.num_travelers = 2
        generator.context.budget = 2500.0
        generator.context.budget_currency = "EUR"
        generator.context.interests = ["culture", "food", "nightlife"]
        generator.context.accommodation_type = "boutique hotel"
        generator.context.dietary_restrictions = ["vegetarian"]
        generator.context.activity_pace = "moderate"
        
        request = generator.to_planner_request()
        
        assert request["destination"] == "Lisbon"
        assert request["num_travelers"] == 2
        assert request["budget"]["amount"] == 2500.0
        assert request["budget"]["currency"] == "EUR"
        assert len(request["interests"]) == 3
        assert request["accommodation_type"] == "boutique hotel"
        assert request["dietary_restrictions"] == ["vegetarian"]
        assert request["activity_pace"] == "moderate"


class TestReset:
    """Test context reset functionality"""
    
    def test_reset_clears_context(self):
        """Test that reset clears all context"""
        generator = FollowUpGenerator()
        
        # Fill context
        generator.context.destination = "Madrid"
        generator.context.num_travelers = 2
        generator.context.interests = ["food", "culture"]
        
        # Reset
        generator.reset()
        
        # Verify cleared
        assert generator.context.destination is None
        assert generator.context.num_travelers is None
        assert len(generator.context.interests) == 0


class TestConversationFlow:
    """Test realistic conversation flows"""
    
    def test_multi_turn_conversation(self):
        """Test multi-turn conversation building context"""
        generator = FollowUpGenerator()
        
        # Turn 1: User mentions destination
        generator.update_context_from_message(
            "I want to visit Barcelona",
            {"destination": "Barcelona"}
        )
        
        assert generator.context.destination == "Barcelona"
        assert not generator.is_ready_for_planning()
        
        questions = generator.generate_follow_up_questions(max_questions=2)
        assert len(questions) > 0
        
        # Turn 2: User provides dates
        future_date = date.today() + timedelta(days=120)
        generator.update_context_from_message(
            f"From {future_date.isoformat()} for 5 days",
            {
                "start_date": future_date,
                "end_date": future_date + timedelta(days=5)
            }
        )
        
        assert generator.context.start_date == future_date
        assert not generator.is_ready_for_planning()  # Still missing num_travelers
        
        # Turn 3: User provides travelers
        generator.update_context_from_message(
            "Just me, solo trip",
            {"num_travelers": 1}
        )
        
        assert generator.context.num_travelers == 1
        assert generator.is_ready_for_planning()  # Now ready!
        
        # Validate
        is_valid, errors = generator.validate_for_planner_service()
        assert is_valid is True
        
        # Generate request
        request = generator.to_planner_request()
        assert request["destination"] == "Barcelona"
        assert request["num_travelers"] == 1
    
    def test_incomplete_then_complete(self):
        """Test conversation that goes from incomplete to complete"""
        generator = FollowUpGenerator()
        
        # Start incomplete
        completion_start = generator.get_completion_percentage()
        assert completion_start == 0
        
        # Add destination
        generator.context.destination = "Athens"
        completion_1 = generator.get_completion_percentage()
        assert completion_1 > completion_start
        
        # Add dates
        future_date = date.today() + timedelta(days=150)
        generator.context.start_date = future_date
        generator.context.end_date = future_date + timedelta(days=4)
        completion_2 = generator.get_completion_percentage()
        assert completion_2 > completion_1
        
        # Add travelers (now ready for planning)
        generator.context.num_travelers = 2
        completion_3 = generator.get_completion_percentage()
        assert completion_3 > completion_2
        assert generator.is_ready_for_planning()
        
        # Add optional fields
        generator.context.budget = 2000.0
        generator.context.interests = ["history", "food"]
        completion_final = generator.get_completion_percentage()
        assert completion_final > completion_3


# Run tests
if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])
