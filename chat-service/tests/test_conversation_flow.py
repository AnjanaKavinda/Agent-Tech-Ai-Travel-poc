"""
Quick test script for follow-up generator with realistic conversation

Run with: python test_conversation_flow.py
"""

from datetime import date, timedelta
from follow_up_generator import FollowUpGenerator


def simulate_conversation():
    """Simulate a realistic multi-turn conversation"""
    
    print("=" * 70)
    print("REALISTIC CHAT SERVICE CONVERSATION SIMULATION")
    print("=" * 70)
    print()
    
    generator = FollowUpGenerator()
    
    # Turn 1: User mentions destination
    print("👤 USER: Hi! I want to plan a trip to Barcelona")
    print()
    
    generator.update_context_from_message(
        "Hi! I want to plan a trip to Barcelona",
        {"destination": "Barcelona"}
    )
    
    print(f"📊 Context: {generator.get_completion_percentage():.0f}% complete")
    print(f"✅ Ready for planning: {generator.is_ready_for_planning()}")
    
    questions = generator.generate_follow_up_questions(max_questions=2)
    print(f"🤖 AGENT: Great choice! Barcelona is wonderful.")
    for i, q in enumerate(questions, 1):
        print(f"        {i}. {q}")
    
    print("\n" + "-" * 70 + "\n")
    
    # Turn 2: User provides dates
    print("👤 USER: I'm planning to go from August 15 to August 22")
    print()
    
    future_date = date.today() + timedelta(days=200)
    end_date = future_date + timedelta(days=7)
    
    generator.update_context_from_message(
        "I'm planning to go from August 15 to August 22",
        {
            "start_date": future_date,
            "end_date": end_date
        }
    )
    
    print(f"📊 Context: {generator.get_completion_percentage():.0f}% complete")
    print(f"✅ Ready for planning: {generator.is_ready_for_planning()}")
    
    questions = generator.generate_follow_up_questions(max_questions=2)
    print(f"🤖 AGENT: Perfect! A week-long trip gives you plenty of time to explore.")
    for i, q in enumerate(questions, 1):
        print(f"        {i}. {q}")
    
    print("\n" + "-" * 70 + "\n")
    
    # Turn 3: User mentions group size
    print("👤 USER: It's me and my partner, so 2 people")
    print()
    
    generator.update_context_from_message(
        "It's me and my partner, so 2 people",
        {"num_travelers": 2}
    )
    
    print(f"📊 Context: {generator.get_completion_percentage():.0f}% complete")
    print(f"✅ Ready for planning: {generator.is_ready_for_planning()}")
    
    # Now we're ready! Show summary
    print("\n🎉 AGENT: Excellent! I have the basic information.")
    print("\n" + generator.generate_confirmation_summary())
    print()
    
    questions = generator.generate_follow_up_questions(max_questions=2)
    if questions:
        print("To provide better recommendations, I'd love to know:")
        for i, q in enumerate(questions, 1):
            print(f"        {i}. {q}")
    
    print("\n" + "-" * 70 + "\n")
    
    # Turn 4: User provides preferences
    print("👤 USER: Our budget is around $3000 for both of us. We love culture, food, and some nightlife")
    print()
    
    generator.update_context_from_message(
        "Our budget is around $3000 for both of us. We love culture, food, and some nightlife",
        {
            "budget": 3000.0,
            "interests": ["culture", "food", "nightlife"]
        }
    )
    
    print(f"📊 Context: {generator.get_completion_percentage():.0f}% complete")
    
    # Validate before planning
    is_valid, errors = generator.validate_for_planner_service()
    
    print("\n🔍 AGENT: Let me validate your trip details...")
    if is_valid:
        print("✅ All information validated successfully!")
    else:
        print("❌ Validation errors:")
        for error in errors:
            print(f"   - {error}")
    
    print("\n📋 Final Trip Summary:")
    print(generator.generate_confirmation_summary())
    
    print("\n" + "-" * 70 + "\n")
    
    # Turn 5: User confirms
    print("👤 USER: Yes, that looks perfect! Create the itinerary")
    print()
    
    print("🤖 AGENT: Excellent! Let me create your personalized Barcelona itinerary...")
    print()
    
    # Show what would be sent to planner service
    planner_request = generator.to_planner_request()
    
    print("📤 Planner Service Request:")
    import json
    print(json.dumps(planner_request, indent=2, default=str))
    
    print("\n✨ [At this point, the chat service would call travel-planner-service]")
    print("   POST http://localhost:8005/plan")
    print("   Body: (shown above)")
    print()
    print("🎯 Expected result: Complete 7-day Barcelona itinerary with:")
    print("   - Daily sightseeing recommendations (culture-focused)")
    print("   - Restaurant suggestions (food-focused)")
    print("   - Nightlife options (bars/clubs)")
    print("   - Transport between locations")
    print("   - All within $3000 budget")
    
    print("\n" + "=" * 70)
    print("SIMULATION COMPLETE ✅")
    print("=" * 70)


def test_validation_errors():
    """Test various validation scenarios"""
    
    print("\n\n" + "=" * 70)
    print("VALIDATION ERROR SCENARIOS")
    print("=" * 70)
    print()
    
    # Scenario 1: Dates in wrong order
    print("❌ SCENARIO 1: End date before start date")
    generator = FollowUpGenerator()
    generator.context.destination = "London"
    generator.context.start_date = date(2024, 10, 10)
    generator.context.end_date = date(2024, 10, 5)
    generator.context.num_travelers = 2
    
    is_valid, errors = generator.validate_for_planner_service()
    print(f"Valid: {is_valid}")
    print(f"Errors: {errors}")
    print()
    
    # Scenario 2: Past dates
    print("❌ SCENARIO 2: Trip in the past")
    generator = FollowUpGenerator()
    generator.context.destination = "Paris"
    generator.context.start_date = date(2020, 1, 1)
    generator.context.end_date = date(2020, 1, 5)
    generator.context.num_travelers = 1
    
    is_valid, errors = generator.validate_for_planner_service()
    print(f"Valid: {is_valid}")
    print(f"Errors: {errors}")
    print()
    
    # Scenario 3: Negative budget
    print("❌ SCENARIO 3: Negative budget")
    generator = FollowUpGenerator()
    future_date = date.today() + timedelta(days=60)
    generator.context.destination = "Rome"
    generator.context.start_date = future_date
    generator.context.end_date = future_date + timedelta(days=4)
    generator.context.num_travelers = 2
    generator.context.budget = -500.0
    
    is_valid, errors = generator.validate_for_planner_service()
    print(f"Valid: {is_valid}")
    print(f"Errors: {errors}")
    print()
    
    # Scenario 4: Missing required info
    print("❌ SCENARIO 4: Missing required information")
    generator = FollowUpGenerator()
    generator.context.destination = "Tokyo"
    generator.context.start_date = future_date
    # Missing end_date and num_travelers
    
    is_valid, errors = generator.validate_for_planner_service()
    print(f"Valid: {is_valid}")
    print(f"Errors: {errors}")
    print()
    
    # Scenario 5: All valid
    print("✅ SCENARIO 5: All valid")
    generator = FollowUpGenerator()
    generator.context.destination = "Amsterdam"
    generator.context.start_date = future_date
    generator.context.end_date = future_date + timedelta(days=3)
    generator.context.num_travelers = 2
    generator.context.budget = 2000.0
    
    is_valid, errors = generator.validate_for_planner_service()
    print(f"Valid: {is_valid}")
    print(f"Errors: {errors}")
    
    print("\n" + "=" * 70)


def test_edge_cases():
    """Test edge cases"""
    
    print("\n\n" + "=" * 70)
    print("EDGE CASE SCENARIOS")
    print("=" * 70)
    print()
    
    # Edge 1: Very long trip
    print("🔍 EDGE CASE 1: 45-day trip (exceeds 30-day limit)")
    generator = FollowUpGenerator()
    future_date = date.today() + timedelta(days=100)
    generator.context.destination = "Southeast Asia"
    generator.context.start_date = future_date
    generator.context.end_date = future_date + timedelta(days=45)
    generator.context.num_travelers = 1
    
    is_valid, errors = generator.validate_for_planner_service()
    print(f"Valid: {is_valid}")
    print(f"Errors: {errors}")
    print()
    
    # Edge 2: Solo traveler
    print("🔍 EDGE CASE 2: Solo traveler")
    generator = FollowUpGenerator()
    future_date = date.today() + timedelta(days=60)
    generator.context.destination = "Iceland"
    generator.context.start_date = future_date
    generator.context.end_date = future_date + timedelta(days=5)
    generator.context.num_travelers = 1  # Solo
    
    summary = generator.generate_confirmation_summary()
    print(summary)
    print(f"\nValid: {generator.validate_for_planner_service()[0]}")
    print()
    
    # Edge 3: Large group
    print("🔍 EDGE CASE 3: Large group (10 people)")
    generator = FollowUpGenerator()
    generator.context.destination = "Cancun"
    generator.context.start_date = future_date
    generator.context.end_date = future_date + timedelta(days=7)
    generator.context.num_travelers = 10  # Large group
    
    summary = generator.generate_confirmation_summary()
    print(summary)
    print(f"\nValid: {generator.validate_for_planner_service()[0]}")
    print()
    
    # Edge 4: Weekend trip (2 days)
    print("🔍 EDGE CASE 4: Weekend trip (2 days)")
    generator = FollowUpGenerator()
    future_date = date.today() + timedelta(days=14)
    generator.context.destination = "Prague"
    generator.context.start_date = future_date
    generator.context.end_date = future_date + timedelta(days=2)  # Very short
    generator.context.num_travelers = 2
    
    summary = generator.generate_confirmation_summary()
    print(summary)
    print(f"\nValid: {generator.validate_for_planner_service()[0]}")
    
    # Check if contextual questions ask about trip length
    questions = generator.generate_follow_up_questions(max_questions=2)
    print(f"Follow-up questions: {questions}")
    
    print("\n" + "=" * 70)


if __name__ == "__main__":
    # Run main conversation simulation
    simulate_conversation()
    
    # Test validation scenarios
    test_validation_errors()
    
    # Test edge cases
    test_edge_cases()
    
    print("\n\n" + "=" * 70)
    print("ALL SIMULATIONS COMPLETE ✅")
    print("=" * 70)
    print("\nThe follow-up generator is ready for integration into chat-service!")
    print("See FOLLOW_UP_GENERATOR_COMPLETE.md for integration instructions.")
