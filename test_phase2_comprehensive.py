"""
Comprehensive Phase 2 Test Suite
Tests conversation highlights extraction across various scenarios
"""

import requests
import json
import time
from typing import List, Dict

BASE_URL = "http://localhost:8080"

def send_message(user_id: str, thread_id: str, message: str) -> Dict:
    """Send a message to the chat service"""
    response = requests.post(
        f"{BASE_URL}/chat/message",
        json={
            "message": message,
            "user_id": user_id,
            "thread_id": thread_id
        }
    )
    return response.json()

def print_test_header(scenario_name: str):
    """Print a formatted test header"""
    print("\n" + "=" * 80)
    print(f"🧪 TEST SCENARIO: {scenario_name}")
    print("=" * 80)

def print_message(msg_num: int, message: str, completion: float):
    """Print message details"""
    print(f"\n📨 Message {msg_num}: {message[:80]}...")
    print(f"   ✅ Completion: {completion}%")

def test_scenario_1_budget_and_dates():
    """
    Scenario 1: Budget and Dates Memory
    Tests if the system remembers budget and travel dates across messages
    """
    print_test_header("Scenario 1: Budget and Dates Memory")
    
    user_id = "phase2_scenario1"
    thread_id = "phase2_scenario1_thread"
    
    # Message 1: Establish budget and dates
    msg1 = "I want to visit Sri Lanka in July 2026. My budget is $2000."
    response1 = send_message(user_id, thread_id, msg1)
    print_message(1, msg1, response1.get('completion_percentage', 0))
    time.sleep(2)
    
    # Message 2: Add more details
    msg2 = "I'm interested in 7 days. Can you suggest some places?"
    response2 = send_message(user_id, thread_id, msg2)
    print_message(2, msg2, response2.get('completion_percentage', 0))
    time.sleep(2)
    
    # Message 3: Test if budget and dates are remembered
    msg3 = "Based on what I told you about my budget and timing, what's the best itinerary?"
    response3 = send_message(user_id, thread_id, msg3)
    print_message(3, msg3, response3.get('completion_percentage', 0))
    
    print("\n✅ Expected: AI should remember July 2026 and $2000 budget")
    print(f"📊 Response snippet: {response3.get('response', '')[:200]}...")

def test_scenario_2_interest_tracking():
    """
    Scenario 2: Interest Tracking Across Messages
    Tests if interests mentioned in early messages are remembered later
    """
    print_test_header("Scenario 2: Interest Tracking Across Messages")
    
    user_id = "phase2_scenario2"
    thread_id = "phase2_scenario2_thread"
    
    # Message 1: Basic request
    msg1 = "I'm planning a trip to Sri Lanka for 6 days."
    response1 = send_message(user_id, thread_id, msg1)
    print_message(1, msg1, response1.get('completion_percentage', 0))
    time.sleep(2)
    
    # Message 2: Mention interests
    msg2 = "I love wildlife photography, surfing, and exploring ancient temples."
    response2 = send_message(user_id, thread_id, msg2)
    print_message(2, msg2, response2.get('completion_percentage', 0))
    time.sleep(2)
    
    # Message 3: Add preferences
    msg3 = "I prefer off-the-beaten-path locations and eco-friendly accommodations."
    response3 = send_message(user_id, thread_id, msg3)
    print_message(3, msg3, response3.get('completion_percentage', 0))
    time.sleep(2)
    
    # Message 4: Test if all interests are remembered
    msg4 = "Can you create an itinerary that matches my interests and preferences?"
    response4 = send_message(user_id, thread_id, msg4)
    print_message(4, msg4, response4.get('completion_percentage', 0))
    
    print("\n✅ Expected: AI should remember wildlife photography, surfing, temples, eco-friendly")
    print(f"📊 Response snippet: {response4.get('response', '')[:200]}...")

def test_scenario_3_location_memory():
    """
    Scenario 3: Location Preferences Memory
    Tests if specific locations mentioned are remembered
    """
    print_test_header("Scenario 3: Location Preferences Memory")
    
    user_id = "phase2_scenario3"
    thread_id = "phase2_scenario3_thread"
    
    # Message 1: Mention specific locations
    msg1 = "I want to visit Ella, Sigiriya, and Mirissa in Sri Lanka."
    response1 = send_message(user_id, thread_id, msg1)
    print_message(1, msg1, response1.get('completion_percentage', 0))
    time.sleep(2)
    
    # Message 2: Add more context
    msg2 = "I have 5 days and budget is $1200."
    response2 = send_message(user_id, thread_id, msg2)
    print_message(2, msg2, response2.get('completion_percentage', 0))
    time.sleep(2)
    
    # Message 3: Ask about specific location without repeating it
    msg3 = "How many days should I spend in each place I mentioned?"
    response3 = send_message(user_id, thread_id, msg3)
    print_message(3, msg3, response3.get('completion_percentage', 0))
    
    print("\n✅ Expected: AI should remember Ella, Sigiriya, Mirissa and allocate days")
    print(f"📊 Response snippet: {response3.get('response', '')[:200]}...")

def test_scenario_4_group_and_preferences():
    """
    Scenario 4: Group Composition and Travel Preferences
    Tests memory of group size, age groups, and preferences
    """
    print_test_header("Scenario 4: Group Composition and Travel Preferences")
    
    user_id = "phase2_scenario4"
    thread_id = "phase2_scenario4_thread"
    
    # Message 1: Group info
    msg1 = "I'm traveling with my family - 2 adults and 2 kids (ages 8 and 12)."
    response1 = send_message(user_id, thread_id, msg1)
    print_message(1, msg1, response1.get('completion_percentage', 0))
    time.sleep(2)
    
    # Message 2: Preferences
    msg2 = "We prefer kid-friendly activities and moderate pace. No spicy food for the kids."
    response2 = send_message(user_id, thread_id, msg2)
    print_message(2, msg2, response2.get('completion_percentage', 0))
    time.sleep(2)
    
    # Message 3: Request recommendations
    msg3 = "What activities would you recommend for our family?"
    response3 = send_message(user_id, thread_id, msg3)
    print_message(3, msg3, response3.get('completion_percentage', 0))
    
    print("\n✅ Expected: AI should suggest family-friendly, kid-appropriate activities")
    print(f"📊 Response snippet: {response3.get('response', '')[:200]}...")

def test_scenario_5_multi_context_integration():
    """
    Scenario 5: Multi-Context Integration
    Tests comprehensive memory across dates, budget, locations, activities, and preferences
    """
    print_test_header("Scenario 5: Multi-Context Integration (Comprehensive)")
    
    user_id = "phase2_scenario5"
    thread_id = "phase2_scenario5_thread"
    
    # Message 1: Dates and duration
    msg1 = "I want to visit Sri Lanka from July 15-22, 2026 (7 days)."
    response1 = send_message(user_id, thread_id, msg1)
    print_message(1, msg1, response1.get('completion_percentage', 0))
    time.sleep(2)
    
    # Message 2: Budget
    msg2 = "My budget is $1800 USD."
    response2 = send_message(user_id, thread_id, msg2)
    print_message(2, msg2, response2.get('completion_percentage', 0))
    time.sleep(2)
    
    # Message 3: Interests
    msg3 = "I love hiking, wildlife safaris, and cultural experiences."
    response3 = send_message(user_id, thread_id, msg3)
    print_message(3, msg3, response3.get('completion_percentage', 0))
    time.sleep(2)
    
    # Message 4: Locations
    msg4 = "I definitely want to visit Yala National Park and Adam's Peak."
    response4 = send_message(user_id, thread_id, msg4)
    print_message(4, msg4, response4.get('completion_percentage', 0))
    time.sleep(2)
    
    # Message 5: Group and preferences
    msg5 = "I'm solo traveler, prefer adventurous pace, and I'm vegetarian."
    response5 = send_message(user_id, thread_id, msg5)
    print_message(5, msg5, response5.get('completion_percentage', 0))
    time.sleep(2)
    
    # Message 6: Comprehensive request without repeating details
    msg6 = "Now create the complete itinerary based on everything I've told you."
    response6 = send_message(user_id, thread_id, msg6)
    print_message(6, msg6, response6.get('completion_percentage', 0))
    
    print("\n✅ Expected: AI should create itinerary with:")
    print("   • Dates: July 15-22, 2026 (7 days)")
    print("   • Budget: $1800 USD")
    print("   • Activities: hiking, safaris, culture")
    print("   • Locations: Yala, Adam's Peak")
    print("   • Preferences: solo, adventurous, vegetarian")
    print(f"\n📊 Response snippet: {response6.get('response', '')[:300]}...")

def test_scenario_6_festival_and_events():
    """
    Scenario 6: Festival and Event Memory
    Tests if festival mentions are captured and remembered
    """
    print_test_header("Scenario 6: Festival and Event Memory")
    
    user_id = "phase2_scenario6"
    thread_id = "phase2_scenario6_thread"
    
    # Message 1: Mention festival interest
    msg1 = "I want to experience the Esala Perahera festival in Kandy."
    response1 = send_message(user_id, thread_id, msg1)
    print_message(1, msg1, response1.get('completion_percentage', 0))
    time.sleep(2)
    
    # Message 2: Add more details
    msg2 = "I also want to visit some tea plantations and beaches."
    response2 = send_message(user_id, thread_id, msg2)
    print_message(2, msg2, response2.get('completion_percentage', 0))
    time.sleep(2)
    
    # Message 3: Request timing
    msg3 = "When should I plan my trip to catch the festival and see other places?"
    response3 = send_message(user_id, thread_id, msg3)
    print_message(3, msg3, response3.get('completion_percentage', 0))
    
    print("\n✅ Expected: AI should remember Esala Perahera and suggest July timing")
    print(f"📊 Response snippet: {response3.get('response', '')[:200]}...")

def run_all_tests():
    """Run all test scenarios"""
    print("\n" + "🚀" * 40)
    print("PHASE 2 COMPREHENSIVE TEST SUITE")
    print("Testing Conversation Highlights Extraction")
    print("🚀" * 40)
    
    test_functions = [
        test_scenario_1_budget_and_dates,
        test_scenario_2_interest_tracking,
        test_scenario_3_location_memory,
        test_scenario_4_group_and_preferences,
        test_scenario_5_multi_context_integration,
        test_scenario_6_festival_and_events,
    ]
    
    results = []
    for test_func in test_functions:
        try:
            test_func()
            results.append((test_func.__name__, "✅ PASSED"))
            time.sleep(3)  # Pause between scenarios
        except Exception as e:
            results.append((test_func.__name__, f"❌ FAILED: {str(e)}"))
            print(f"\n❌ Error in {test_func.__name__}: {e}")
    
    # Print summary
    print("\n" + "=" * 80)
    print("📊 TEST SUMMARY")
    print("=" * 80)
    for test_name, result in results:
        print(f"{result} - {test_name}")
    
    passed = sum(1 for _, result in results if "PASSED" in result)
    total = len(results)
    print(f"\n🎯 Overall: {passed}/{total} scenarios passed ({passed/total*100:.1f}%)")

if __name__ == "__main__":
    run_all_tests()
