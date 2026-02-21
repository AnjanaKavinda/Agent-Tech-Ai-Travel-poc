#!/usr/bin/env python3
"""
End-to-End Test for Conversation Flow
Tests the exact scenario provided by user to verify fixes
"""
import requests
import json
import time

BASE_URL = "http://localhost:8080/chat"
USER_ID = "test_user_flow"
THREAD_ID = "test_thread_flow_001"

def send_message(message, step_num):
    """Send a message and return the response"""
    print(f"\n{'='*60}")
    print(f"STEP {step_num}: User says: {message}")
    print('='*60)
    
    payload = {
        "message": message,
        "thread_id": THREAD_ID
    }
    
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {USER_ID}"
    }
    
    try:
        response = requests.post(f"{BASE_URL}/message", json=payload, headers=headers, timeout=30)
        response.raise_for_status()
        data = response.json()
        
        print(f"\nAI Response: {data.get('response_text', '')[:200]}...")
        print(f"Trip Context: {data.get('trip_context', 'None')}")
        print(f"Completion: {data.get('completion_percentage', 0):.1f}%")
        print(f"Complete: {data.get('trip_context_complete', False)}")
        
        if data.get('follow_up_questions'):
            print(f"Follow-up Questions: {data.get('follow_up_questions')}")
        
        return data
    except Exception as e:
        print(f"ERROR: {e}")
        return None

def main():
    print("\n" + "="*60)
    print("STARTING END-TO-END CONVERSATION FLOW TEST")
    print("="*60)
    
    # Step 1: Initial planning request
    send_message("Plan a 3-day trip to Sri Lanka", 1)
    time.sleep(2)
    
    # Step 2: Ask about June timing
    send_message("I'm thinking of travelling in June. Is that a good time to visit?", 2)
    time.sleep(2)
    
    # Step 3: Ask for date recommendations
    send_message("I'm flexible with the dates in June. When would you recommend going?", 3)
    time.sleep(2)
    
    # Step 4: Accept festival-aligned option (THIS IS THE CRITICAL TEST)
    result = send_message("I'll go with your Festival-aligned option", 4)
    time.sleep(2)
    
    # Verify dates were extracted
    if result:
        if "Jun 27" in result.get('trip_context', '') or "June 27" in result.get('trip_context', ''):
            print("\n✅ SUCCESS: Dates were extracted from conversation history!")
        else:
            print("\n❌ FAIL: Dates NOT extracted! trip_context:", result.get('trip_context'))
    
    # Step 5: Provide budget
    send_message("approximate budget is $3000", 5)
    time.sleep(2)
    
    # Step 6: Provide interests (THIS SHOULD NOT TRIGGER PLANNING OFFER)
    result = send_message("I'm mainly focusing on culture and nature", 6)
    time.sleep(2)
    
    # Verify AI doesn't offer planning without headcount
    if result:
        response_lower = result.get('response_text', '').lower()
        if "shall i create" in response_lower or "ready to create" in response_lower:
            print("\n❌ FAIL: AI offered planning without headcount!")
        else:
            print("\n✅ SUCCESS: AI correctly asked for missing info before offering to plan!")
    
    # Step 7: Provide headcount
    result = send_message("Just 2 of us traveling", 7)
    time.sleep(2)
    
    # Verify AI NOW offers to create plan
    if result:
        response_lower = result.get('response_text', '').lower()
        if "shall i create" in response_lower or "ready to create" in response_lower or "can i create" in response_lower:
            print("\n✅ SUCCESS: AI correctly offers to create plan when all info collected!")
        else:
            print("\n⚠️  UNEXPECTED: AI should offer planning now, but didn't")
    
    print("\n" + "="*60)
    print("TEST COMPLETED")
    print("="*60)

if __name__ == "__main__":
    main()
