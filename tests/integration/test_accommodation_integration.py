"""
Test Script: End-to-End Accommodation Integration Test

This script tests the complete flow:
1. Chat Service receives user request
2. Chat Service formats trip context
3. Chat Service calls Travel Planner Service with accommodation flag
4. Travel Planner Service generates itinerary
5. Travel Planner Service calls Accommodation Service
6. Response includes accommodations suggestions

Prerequisites:
- Start accommodation-service on port 8003
- Start travel-planner-service on port 8000
- Ensure .env files are configured
"""

import asyncio
import sys
import os
from pathlib import Path

# Add chat-service to path
chat_service_path = Path(__file__).parent / "chat-service"
sys.path.insert(0, str(chat_service_path))

from trip_context import TripContext, BudgetInfo, TravelerInfo, AccommodationPreferences, AccommodationType
from utility_funcs import call_plan_experience
from datetime import date


async def test_accommodation_integration():
    """Test the complete accommodation integration flow"""
    
    print("🧪 Starting End-to-End Accommodation Integration Test\n")
    print("=" * 70)
    
    # Step 1: Create a realistic trip context
    print("\n📋 Step 1: Creating trip context...")
    trip_context = TripContext(
        destination="Sri Lanka",
        origin="New York",
        start_date=date(2026, 3, 1),
        end_date=date(2026, 3, 5),
        budget=BudgetInfo(
            total=2000.0,
            currency="USD",
            accommodation_percent=40,
            food_percent=25,
            activities_percent=20,
            transport_percent=15
        ),
        travelers=TravelerInfo(
            adults=2,
            children=0
        ),
        interests=["beaches", "temples", "local culture"],
        accommodation_preferences=AccommodationPreferences(
            types=[AccommodationType.HOTEL, AccommodationType.BOUTIQUE_HOTEL],
            must_have=["wifi", "breakfast"]
        )
    )
    
    print(f"✓ Destination: {trip_context.destination}")
    print(f"✓ Dates: {trip_context.start_date} to {trip_context.end_date} ({(trip_context.end_date - trip_context.start_date).days + 1} days)")
    print(f"✓ Budget: ${trip_context.budget.total} (40% for accommodation = ${trip_context.budget.total * 0.4})")
    print(f"✓ Travelers: {trip_context.travelers.adults} adults")
    print(f"✓ Accommodation types: {[t.value for t in trip_context.accommodation_preferences.types]}")
    
    # Step 2: Convert to planner format
    print("\n🔄 Step 2: Converting to planner format...")
    planner_request = trip_context.to_planner_format()
    planner_request['user_id'] = 'test_user_123'
    
    print(f"✓ include_accommodations: {planner_request.get('include_accommodations')}")
    print(f"✓ trip_context.budget.total: ${planner_request['trip_context']['budget']['total']}")
    print(f"✓ trip_context.duration_days: {planner_request['trip_context']['duration_days']}")
    print(f"✓ trip_context.accommodation_preference.type: {planner_request['trip_context']['accommodation_preference']['type']}")
    
    # Step 3: Call plan_experience with accommodations
    print("\n📞 Step 3: Calling travel-planner-service...")
    print("Request payload:")
    print(f"  - user_id: test_user_123")
    print(f"  - add_countries: ['Sri Lanka']")
    print(f"  - include_accommodations: True")
    print(f"  - trip_context: (budget: $2000, 5 days, 2 adults)")
    
    try:
        response = await call_plan_experience(
            user_id='test_user_123',
            user_preferences=["beaches", "temples", "local culture"],
            considerations=["comfortable accommodation", "good wifi"],
            add_experiences=[],
            remove_experiences_ids=[],
            add_countries=["Sri Lanka"],
            remove_countries_ids=[],
            add_regions=[],
            remove_regions_ids=[],
            add_cities=[],
            remove_cities_ids=[],
            include_accommodations=True,
            trip_context=planner_request.get('trip_context')
        )
        
        print("\n✅ Response received successfully!")
        print("=" * 70)
        
        # Step 4: Analyze response
        print("\n📊 Step 4: Analyzing response...")
        
        # Check if itinerary exists
        if 'summarized_experience_response' in response:
            print("\n✓ Itinerary Summary:")
            print(response['summarized_experience_response'][:200] + "...")
        
        # Check if accommodations exist
        if 'accommodations' in response and response['accommodations']:
            print("\n🏨 Accommodation Suggestions:")
            accommodations = response['accommodations']
            for city_key, hotels in accommodations.items():
                print(f"\n  📍 {city_key}:")
                for i, hotel in enumerate(hotels, 1):
                    print(f"    {i}. {hotel.get('name', 'N/A')}")
                    print(f"       ⭐ Rating: {hotel.get('rating', 0):.1f}")
                    print(f"       💵 Price: ${hotel.get('price', 0):.2f}/night × {hotel.get('nights', 0)} nights = ${hotel.get('total_price', 0):.2f}")
                    print(f"       🛏️  Amenities: {', '.join(hotel.get('amenities', [])[:3])}")
                    if hotel.get('reason'):
                        print(f"       💡 {hotel['reason']}")
        else:
            print("\n⚠️  No accommodation suggestions in response")
        
        # Check accommodation summary
        if 'accommodation_summary' in response and response['accommodation_summary']:
            print("\n📈 Accommodation Summary:")
            summary = response['accommodation_summary']
            print(f"  • Total cities: {summary.get('total_cities', 0)}")
            print(f"  • Total nights: {summary.get('total_nights', 0)}")
            print(f"  • Estimated cost: ${summary.get('estimated_accommodation_cost', 0):.2f}")
            print(f"  • Accommodation budget: ${summary.get('accommodation_budget', 0):.2f}")
            print(f"  • Within budget: {'Yes ✓' if summary.get('within_budget') else 'No ✗'}")
            print(f"  • Min rating filter: {summary.get('min_rating_filter', 0):.1f}")
            print(f"  • Budget per night: ${summary.get('budget_per_night', 0):.2f}")
        else:
            print("\n⚠️  No accommodation summary in response")
        
        # Final validation
        print("\n" + "=" * 70)
        print("\n✅ TEST RESULTS:")
        
        has_itinerary = 'summarized_experience_response' in response
        has_accommodations = 'accommodations' in response and bool(response['accommodations'])
        has_summary = 'accommodation_summary' in response and bool(response['accommodation_summary'])
        
        print(f"  ✓ Itinerary generated: {has_itinerary}")
        print(f"  {'✓' if has_accommodations else '✗'} Accommodations included: {has_accommodations}")
        print(f"  {'✓' if has_summary else '✗'} Summary provided: {has_summary}")
        
        if has_itinerary and has_accommodations and has_summary:
            print("\n🎉 ALL TESTS PASSED! Integration successful!")
            return True
        else:
            print("\n⚠️  PARTIAL SUCCESS: Some features missing")
            return False
            
    except Exception as e:
        print(f"\n❌ ERROR: {str(e)}")
        print(f"Error type: {type(e).__name__}")
        import traceback
        print("\nFull traceback:")
        traceback.print_exc()
        return False


async def test_without_accommodations():
    """Test that the service still works without accommodations (backward compatibility)"""
    
    print("\n\n" + "=" * 70)
    print("🧪 Testing Backward Compatibility (without accommodations)")
    print("=" * 70)
    
    try:
        response = await call_plan_experience(
            user_id='test_user_456',
            user_preferences=["hiking", "nature"],
            considerations=[],
            add_experiences=[],
            remove_experiences_ids=[],
            add_countries=["Nepal"],
            remove_countries_ids=[],
            add_regions=[],
            remove_regions_ids=[],
            add_cities=[],
            remove_cities_ids=[],
            include_accommodations=False,  # Explicitly disabled
            trip_context=None
        )
        
        has_itinerary = 'summarized_experience_response' in response
        has_accommodations = 'accommodations' in response and bool(response['accommodations'])
        
        print(f"\n✓ Itinerary generated: {has_itinerary}")
        print(f"✓ Accommodations excluded: {not has_accommodations}")
        
        if has_itinerary and not has_accommodations:
            print("\n✅ BACKWARD COMPATIBILITY TEST PASSED!")
            return True
        else:
            print("\n⚠️  Unexpected behavior")
            return False
            
    except Exception as e:
        print(f"\n❌ ERROR: {str(e)}")
        return False


async def main():
    """Run all tests"""
    
    print("\n" + "🏨" * 35)
    print(" " * 10 + "ACCOMMODATION INTEGRATION TEST SUITE")
    print("🏨" * 35)
    
    # Test 1: With accommodations
    test1_passed = await test_accommodation_integration()
    
    # Test 2: Without accommodations (backward compatibility)
    test2_passed = await test_without_accommodations()
    
    # Final summary
    print("\n\n" + "=" * 70)
    print("📊 FINAL TEST SUMMARY")
    print("=" * 70)
    print(f"Test 1 (With Accommodations): {'✅ PASSED' if test1_passed else '❌ FAILED'}")
    print(f"Test 2 (Without Accommodations): {'✅ PASSED' if test2_passed else '❌ FAILED'}")
    
    if test1_passed and test2_passed:
        print("\n🎉 ALL TESTS PASSED! Feature is production ready!")
    else:
        print("\n⚠️  Some tests failed. Check logs above for details.")
    
    print("=" * 70)


if __name__ == "__main__":
    print("\n⚙️  Prerequisites:")
    print("  1. Start accommodation-service: docker-compose up accommodation-service")
    print("  2. Start travel-planner-service: docker-compose up travel-planner-service")
    print("  3. Configure .env files in both services")
    print("\nStarting tests in 2 seconds...\n")
    
    import time
    time.sleep(2)
    
    asyncio.run(main())
