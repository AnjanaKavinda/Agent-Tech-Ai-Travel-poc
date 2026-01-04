"""
Test script to verify enhanced follow-up questions with more comprehensive options.
"""
import requests
import json
from time import sleep

BASE_URL = "http://localhost:8006"
USER_ID = "test_user_enhanced_options"

def print_separator(title=""):
    print("\n" + "="*80)
    if title:
        print(f"  {title}")
        print("="*80)

def send_message(message: str, session_id: str = "test_session"):
    """Send a message to the chat service and print the response."""
    print_separator(f"📤 SENDING MESSAGE: '{message}'")
    
    payload = {
        "userId": USER_ID,
        "sessionId": session_id,
        "message": message
    }
    
    try:
        response = requests.post(f"{BASE_URL}/message", json=payload, timeout=60)
        response.raise_for_status()
        data = response.json()
        
        # Print response details
        print(f"\n✅ Response received:")
        print(f"   Reply: {data.get('reply', 'N/A')[:200]}...")
        
        # Print follow-up questions if present
        if data.get('follow_up_questions'):
            print(f"\n📋 FOLLOW-UP QUESTIONS ({len(data['follow_up_questions'])} questions):")
            for i, question in enumerate(data['follow_up_questions'], 1):
                print(f"\n   Question {i}:")
                # Split by newlines to show options clearly
                lines = question.split('\n')
                for line in lines:
                    if line.strip():
                        print(f"      {line}")
        
        # Print completion status
        if 'completion_percentage' in data:
            print(f"\n📊 Trip Context Completion: {data['completion_percentage']:.1f}%")
            print(f"   Ready for planning: {data.get('trip_context_complete', False)}")
        
        # Print trip context summary if available
        if data.get('trip_context'):
            context = data['trip_context']
            print(f"\n📝 Collected Information:")
            if context.get('destination'):
                print(f"   - Destination: {context['destination']}")
            if context.get('travel_dates'):
                print(f"   - Dates: {context['travel_dates']}")
            if context.get('interests'):
                print(f"   - Interests: {', '.join(context['interests'])}")
            if context.get('budget_range'):
                print(f"   - Budget: {context['budget_range']}")
        
        return data
    
    except requests.exceptions.RequestException as e:
        print(f"\n❌ Error: {e}")
        return None

def test_progressive_disclosure():
    """Test the progressive disclosure flow with enhanced options."""
    print_separator("🧪 TESTING ENHANCED FOLLOW-UP QUESTIONS")
    
    print("\n🎯 This test will verify that follow-up questions now include:")
    print("   ✓ 15+ interest options (vs previous 6)")
    print("   ✓ 7 accommodation types (vs previous 3)")
    print("   ✓ 8+ dietary options (vs previous 5)")
    print("   ✓ Enhanced special occasions")
    
    input("\n👉 Press Enter to start the test...")
    
    # Test 1: Initial message with minimal info
    print_separator("TEST 1: Initial Message (Minimal Info)")
    send_message("I want to plan a trip to Japan in March")
    
    input("\n👉 Press Enter to continue...")
    
    # Test 2: Add more details to trigger different questions
    print_separator("TEST 2: Adding Budget and Duration")
    send_message("My budget is $3000 and I want to stay for 10 days")
    
    input("\n👉 Press Enter to continue...")
    
    # Test 3: Express multiple interests to see how system handles them
    print_separator("TEST 3: Expressing Multiple Interests")
    send_message("I love food, photography, and experiencing local culture. I also enjoy nature and hiking.")
    
    input("\n👉 Press Enter to continue...")
    
    # Test 4: Add travel style and comfort preferences
    print_separator("TEST 4: Adding Travel Style Preferences")
    send_message("I prefer mid-range accommodations and I'm traveling with my partner for our anniversary")
    
    input("\n👉 Press Enter to continue...")
    
    # Test 5: Add dietary preferences
    print_separator("TEST 5: Dietary Preferences")
    send_message("I'm vegetarian and my partner is gluten-free")
    
    input("\n👉 Press Enter to see final context...")
    
    # Test 6: Check current status
    print_separator("TEST 6: Final Status Check")
    result = send_message("What information do you still need?")
    
    print_separator("✅ TEST COMPLETE")
    print("\n📊 Verify that follow-up questions showed:")
    print("   • 15 interest options with emojis")
    print("   • 7 accommodation types with descriptions")
    print("   • 8+ dietary options")
    print("   • Enhanced keyword detection working")
    
    return result

if __name__ == "__main__":
    print("""
╔════════════════════════════════════════════════════════════════════════════╗
║                                                                            ║
║          🧪 Enhanced Follow-Up Questions Test Suite                       ║
║                                                                            ║
║  This test verifies that the system now provides MORE comprehensive       ║
║  options in follow-up questions for better user preference collection.    ║
║                                                                            ║
╚════════════════════════════════════════════════════════════════════════════╝
    """)
    
    # Check if service is running
    try:
        response = requests.get(f"{BASE_URL}/health", timeout=5)
        print("✅ Chat service is running\n")
    except:
        print("❌ Chat service is not running. Please start it first.")
        print("   Run: cd chat-service && python main.py")
        exit(1)
    
    test_progressive_disclosure()
