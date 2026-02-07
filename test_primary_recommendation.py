"""
Test script to verify the "Primary recommendation" date hallucination fix
"""
import requests
import json
import time

BASE_URL = "http://localhost:8080/chat"
USER_ID = "test_user_primary_fix"
THREAD_ID = "test_thread_primary_001"

def send_message(message, step_name):
    """Send a message and return the response"""
    print(f"\n{'='*80}")
    print(f"STEP: {step_name}")
    print(f"{'='*80}")
    print(f"📤 USER: {message}")
    
    payload = {
        "message": message,
        "user_id": USER_ID,
        "thread_id": THREAD_ID
    }
    
    try:
        response = requests.post(f"{BASE_URL}/message", json=payload, timeout=60)
        response.raise_for_status()
        data = response.json()
        
        print(f"\n📥 ASSISTANT: {data.get('response_text', 'No response')[:500]}")
        print(f"\n📊 Trip Context: {data.get('trip_context', 'None')}")
        
        # Check for critical info
        if 'error' in data and data['error']:
            print(f"❌ ERROR: {data['error']}")
            return None
            
        return data
        
    except requests.exceptions.RequestException as e:
        print(f"❌ Request failed: {e}")
        return None
    except Exception as e:
        print(f"❌ Unexpected error: {e}")
        return None


def main():
    """Run the test conversation flow"""
    print("\n" + "="*80)
    print("🧪 TESTING: Primary Recommendation Date Hallucination Fix")
    print("="*80)
    
    # Step 1: Initial request
    response1 = send_message(
        "Plan a 3-day trip to Sri Lanka",
        "Step 1: Initial Planning Request"
    )
    if not response1:
        print("❌ Test failed at step 1")
        return
    time.sleep(2)
    
    # Step 2: Ask about May
    response2 = send_message(
        "I'm thinking of travelling in May. Is that a good time to visit?",
        "Step 2: Ask About May"
    )
    if not response2:
        print("❌ Test failed at step 2")
        return
    time.sleep(2)
    
    # Step 3: Ask about festivals
    response3 = send_message(
        "Are there any festivals or public holidays in Sri Lanka in May that I should be aware of?",
        "Step 3: Ask About Festivals"
    )
    if not response3:
        print("❌ Test failed at step 3")
        return
    time.sleep(2)
    
    # Step 4: Ask for recommendations
    response4 = send_message(
        "I'm flexible with the dates in May. When would you recommend going?",
        "Step 4: Request Date Recommendations"
    )
    if not response4:
        print("❌ Test failed at step 4")
        return
    
    # Extract the primary recommendation from response
    response_text = response4.get('response_text', '')
    print("\n" + "="*80)
    print("🔍 ANALYZING RESPONSE 4 FOR PRIMARY RECOMMENDATION")
    print("="*80)
    
    import re
    primary_pattern = r'(?:🌟\s*)?(?:\*\*)?Primary\s+recommendation:\s*(?:\*\*)?\s*([A-Za-z]+\s+\d{1,2}-\d{1,2},?\s+\d{4})'
    match = re.search(primary_pattern, response_text, re.IGNORECASE)
    
    if match:
        primary_dates = match.group(1)
        print(f"✅ FOUND Primary Recommendation: {primary_dates}")
    else:
        print("⚠️ Could not extract primary recommendation from response")
        print(f"Response text: {response_text[:300]}")
    
    time.sleep(2)
    
    # Step 5: CRITICAL TEST - Accept primary recommendation
    print("\n" + "="*80)
    print("🚨 CRITICAL TEST: Accepting Primary Recommendation")
    print("="*80)
    
    response5 = send_message(
        "I'll go with your Primary recommendation",
        "Step 5: Accept Primary Recommendation"
    )
    if not response5:
        print("❌ Test failed at step 5")
        return
    
    # VERIFY: Check if AI response contains the SAME dates as primary recommendation
    print("\n" + "="*80)
    print("🔍 VERIFICATION: Checking for Date Consistency")
    print("="*80)
    
    response5_text = response5.get('response_text', '')
    trip_context = response5.get('trip_context', '')
    
    # Check if response mentions dates
    date_pattern = r'([A-Za-z]+\s+\d{1,2}-\d{1,2},?\s+\d{4})|([A-Za-z]+\s+\d{1,2},?\s+\d{4})'
    dates_in_response = re.findall(date_pattern, response5_text)
    
    print(f"📅 Dates found in response 5: {dates_in_response}")
    print(f"📊 Trip context: {trip_context}")
    
    # Check for the hallucination bug
    if "April 15-18" in response5_text or "Apr 15" in response5_text:
        print("❌ ❌ ❌ HALLUCINATION DETECTED! AI said April 15-18 instead of primary recommendation!")
        print("🚨 BUG STILL EXISTS!")
    elif match and primary_dates.split()[0].lower() in response5_text.lower():
        print("✅ ✅ ✅ SUCCESS! AI used dates from primary recommendation!")
        print("🎉 Bug appears to be FIXED!")
    else:
        print("⚠️ Unable to determine if bug is fixed - manual review needed")
        print(f"Primary was: {primary_dates if match else 'unknown'}")
        print(f"Response 5: {response5_text[:300]}")
    
    print("\n" + "="*80)
    print("🧪 TEST COMPLETE")
    print("="*80)


if __name__ == "__main__":
    main()
