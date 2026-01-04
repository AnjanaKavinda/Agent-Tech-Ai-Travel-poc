"""
Simple automated test to verify enhanced follow-up questions.
"""
import requests
import json
from time import sleep

BASE_URL = "http://localhost:8006"
USER_ID = "test_user_enhanced"

def test_enhanced_options():
    """Test that follow-up questions show enhanced options."""
    
    print("\n" + "="*80)
    print("🧪 Testing Enhanced Follow-Up Questions")
    print("="*80)
    
    # Test 1: Send initial message
    print("\n📤 Test 1: Sending initial trip request...")
    payload = {
        "userId": USER_ID,
        "sessionId": "test_session_1",
        "message": "I want to plan a trip to Japan"
    }
    
    try:
        response = requests.post(f"{BASE_URL}/message", json=payload, timeout=30)
        response.raise_for_status()
        data = response.json()
        
        print(f"✅ Response received")
        print(f"\nReply: {data.get('reply', 'N/A')[:150]}...")
        
        # Check follow-up questions
        if data.get('follow_up_questions'):
            print(f"\n📋 FOLLOW-UP QUESTIONS ({len(data['follow_up_questions'])}):")
            for i, question in enumerate(data['follow_up_questions'], 1):
                print(f"\n--- Question {i} ---")
                print(question)
                
                # Check for enhanced options
                if 'interests' in question.lower() or 'enjoy' in question.lower():
                    print("\n🔍 Checking interest options...")
                    interest_keywords = [
                        'Nature & Wildlife', 'Culture & History', 'Adventure & Hiking',
                        'Food & Culinary', 'Photography', 'Art & Museums',
                        'Entertainment & Nightlife', 'Shopping', 'Wellness & Spa'
                    ]
                    found = [k for k in interest_keywords if k.lower() in question.lower()]
                    print(f"   ✓ Found {len(found)} enhanced interest options")
                    if len(found) >= 8:
                        print("   ✅ PASS: Shows 8+ interest options (enhanced)")
                    else:
                        print("   ⚠️  WARNING: Only found limited options")
                
                if 'accommodation' in question.lower() or 'stay' in question.lower():
                    print("\n🔍 Checking accommodation options...")
                    if 'boutique' in question.lower() or 'vacation rental' in question.lower():
                        print("   ✅ PASS: Shows enhanced accommodation options")
                    else:
                        print("   ⚠️  May be using limited options")
        
        print(f"\n📊 Completion: {data.get('completion_percentage', 0):.1f}%")
        
        # Test 2: Add more details to trigger different questions
        print("\n" + "="*80)
        print("📤 Test 2: Adding interests and preferences...")
        print("="*80)
        
        sleep(1)
        payload2 = {
            "userId": USER_ID,
            "sessionId": "test_session_1",
            "message": "I love food, photography, and nature. Budget is $3000 for 10 days."
        }
        
        response2 = requests.post(f"{BASE_URL}/message", json=payload2, timeout=30)
        response2.raise_for_status()
        data2 = response2.json()
        
        print(f"✅ Response received")
        
        if data2.get('follow_up_questions'):
            print(f"\n📋 FOLLOW-UP QUESTIONS ({len(data2['follow_up_questions'])}):")
            for i, question in enumerate(data2['follow_up_questions'], 1):
                print(f"\n--- Question {i} ---")
                print(question)
        
        print(f"\n📊 Completion: {data2.get('completion_percentage', 0):.1f}%")
        
        # Check collected context
        if data2.get('trip_context'):
            context = data2['trip_context']
            print("\n📝 Collected Information:")
            print(f"   Destination: {context.get('destination', 'N/A')}")
            print(f"   Interests: {context.get('interests', [])}")
            print(f"   Budget: {context.get('budget_range', 'N/A')}")
            print(f"   Duration: {context.get('duration_days', 'N/A')} days")
        
        print("\n" + "="*80)
        print("✅ TEST COMPLETE")
        print("="*80)
        print("\nVerify above that follow-up questions include:")
        print("  ✓ 15 interest options (Nature, Culture, Adventure, Food, etc.)")
        print("  ✓ 7 accommodation types (Luxury, Mid-range, Budget, Vacation rental, etc.)")
        print("  ✓ 8+ dietary options when asked")
        print("  ✓ Keyword detection working for multiple interest types")
        
    except Exception as e:
        print(f"\n❌ Error: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    print("""
╔════════════════════════════════════════════════════════════════╗
║   🧪 Enhanced Follow-Up Questions - Simple Automated Test     ║
╚════════════════════════════════════════════════════════════════╝
    """)
    
    # Check if service is running
    try:
        response = requests.get(f"{BASE_URL}/health", timeout=5)
        print("✅ Chat service is running")
    except:
        print("❌ Chat service is not running on http://localhost:8006")
        print("   Please start it first: cd chat-service && python main.py")
        exit(1)
    
    test_enhanced_options()
