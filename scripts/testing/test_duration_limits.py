"""
Test Trip Duration Limits
Tests the validation of trip duration limits
"""

import requests
import json

BASE_URL = "http://localhost:8080"

def test_duration_limit(scenario_name: str, message: str, expected_behavior: str):
    """Test a specific duration scenario"""
    print(f"\n{'='*80}")
    print(f"🧪 TEST: {scenario_name}")
    print(f"{'='*80}")
    print(f"📨 Message: {message}")
    print(f"🎯 Expected: {expected_behavior}")
    print(f"{'-'*80}")
    
    try:
        response = requests.post(
            f"{BASE_URL}/chat/message",
            json={
                "message": message,
                "user_id": f"duration_test_{scenario_name.lower().replace(' ', '_')}",
                "thread_id": f"duration_test_{scenario_name.lower().replace(' ', '_')}_thread"
            },
            timeout=30
        )
        
        result = response.json()
        ai_response = result.get('response_text', '')
        
        print(f"\n🤖 AI Response:")
        print(f"{ai_response[:500]}...")
        
        return result
        
    except Exception as e:
        print(f"\n❌ Error: {e}")
        return None

def main():
    print("\n" + "🚀" * 40)
    print("TRIP DURATION LIMITS TEST SUITE")
    print("🚀" * 40)
    
    # Test 1: Normal duration (within limits)
    test_duration_limit(
        "Normal Duration (5 days)",
        "I want a 5-day trip to Sri Lanka with a budget of $1500.",
        "Should proceed normally without warnings"
    )
    
    # Test 2: Approaching warning threshold (10 days)
    test_duration_limit(
        "Warning Threshold (10 days)",
        "I want a 10-day trip to Sri Lanka with a budget of $2500.",
        "Should proceed with soft warning about approaching limit"
    )
    
    # Test 3: Near maximum (13 days)
    test_duration_limit(
        "Near Maximum (13 days)",
        "I want a 13-day trip to Sri Lanka with a budget of $3000.",
        "Should proceed with warning about being close to limit"
    )
    
    # Test 4: At maximum (14 days)
    test_duration_limit(
        "At Maximum (14 days)",
        "I want a 14-day trip to Sri Lanka with a budget of $3500.",
        "Should proceed but may warn about beta limit"
    )
    
    # Test 5: Exceeding maximum (20 days)
    test_duration_limit(
        "Exceeding Maximum (20 days)",
        "I want a 20-day trip to Sri Lanka with a budget of $5000.",
        "Should politely refuse and suggest alternatives"
    )
    
    # Test 6: Way over limit (30 days)
    test_duration_limit(
        "Way Over Limit (30 days)",
        "I want a 30-day trip to Sri Lanka to see everything. My budget is $8000.",
        "Should refuse and suggest splitting into multiple trips"
    )
    
    print("\n" + "="*80)
    print("📊 TEST SUMMARY")
    print("="*80)
    print("✅ All tests completed")
    print("📝 Check AI responses above to verify duration limit handling")
    print("\nExpected behaviors:")
    print("  • 1-9 days: Normal operation, no warnings")
    print("  • 10 days: Soft warning about approaching limit")
    print("  • 11-14 days: Warning about being at beta limit")
    print("  • 15+ days: Polite refusal with alternatives suggested")

if __name__ == "__main__":
    main()
