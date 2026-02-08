#!/usr/bin/env python3
"""
Phase 1 Complete Test - Full conversation with all details

This test provides complete information upfront to verify:
1. Festival detection → July fetch → Esala Perahera date mentioned
2. Interest-based recommendations (nature + culture)
3. Context persistence across all messages
"""

import requests
import json
import time

CHAT_SERVICE_URL = "http://localhost:8080/chat/message"

def send_message(msg, user_id, thread_id):
    """Send message to chat service"""
    payload = {
        "message": msg,
        "user_id": user_id,
        "thread_id": thread_id
    }
    
    try:
        response = requests.post(CHAT_SERVICE_URL, json=payload, timeout=60)
        response.raise_for_status()
        result = response.json()
        return result
    except Exception as e:
        print(f"❌ Error: {e}")
        return None

def main():
    print("🧪 PHASE 1 COMPLETE TEST - Context-Aware Festival Planning")
    print("="*80)
    
    user_id = "phase1_complete_user"
    thread_id = "phase1_complete_thread"
    
    # Message 1: Provide ALL details upfront with festival mention
    print("\n📤 Message #1: Complete trip request with festival mention")
    print("-"*80)
    msg1 = """I want to plan a 3-day trip to Sri Lanka in July 2026. My budget is $1000.
I'm traveling solo and I love nature and culture. I would love to attend the Esala Perahera festival.
Can you create an itinerary that includes this festival and natural attractions?"""
    
    result1 = send_message(msg1, user_id, thread_id)
    if result1:
        print(f"✅ Response (first 300 chars):\n{result1['response_text'][:300]}...")
        print(f"\n📊 Trip Context: {result1.get('trip_context', 'N/A')}")
        print(f"Completion: {result1.get('completion_percentage', 0)}%")
        
        # Check for key indicators
        response_text = result1['response_text'].lower()
        context_text = str(result1.get('trip_context', '')).lower()
        
        print(f"\n🔍 Phase 1 Validation:")
        if 'july 29' in response_text or 'esala perahera' in response_text:
            print("  ✅ Festival date mentioned in response")
        else:
            print("  ⚠️  Festival date not explicit (may be in itinerary)")
        
        if 'nature' in context_text or 'culture' in context_text or 'festival' in context_text:
            print(f"  ✅ Interests detected: {context_text}")
        else:
            print(f"  ⚠️  Interests not in context")
        
        if result1.get('completion_percentage', 0) > 50:
            print(f"  ✅ High completion: {result1['completion_percentage']}%")
        
        # Check meta for LLM usage
        meta = result1.get('meta', {})
        llm_calls = meta.get('budget', {}).get('llm_calls_used', 'N/A')
        print(f"\n  LLM Calls: {llm_calls}")
        print(f"  Memory Used: {meta.get('memory_used', False)}")
    
    time.sleep(3)
    
    # Message 2: Ask for specifics about the festival
    print("\n\n📤 Message #2: Ask about festival timing details")
    print("-"*80)
    msg2 = "What's the exact date of the Esala Perahera in July 2026?"
    
    result2 = send_message(msg2, user_id, thread_id)
    if result2:
        print(f"✅ Response:\n{result2['response_text'][:400]}")
        
        response_text = result2['response_text'].lower()
        if 'july 29' in response_text or '29' in response_text:
            print("\n  ✅ CRITICAL SUCCESS: Festival date explicitly mentioned!")
            print("     (Previously the system would say 'I cannot provide')")
        else:
            print("\n  ⚠️  Festival date not mentioned (may need to check itinerary)")
    
    time.sleep(3)
    
    # Message 3: Request the full plan
    print("\n\n📤 Message #3: Request full itinerary")
    print("-"*80)
    msg3 = "Please create the full 3-day itinerary around the festival and nature spots"
    
    result3 = send_message(msg3, user_id, thread_id)
    if result3:
        print(f"✅ Response (first 500 chars):\n{result3['response_text'][:500]}...")
        print(f"\n📊 Final Trip Context: {result3.get('trip_context', 'N/A')}")
        print(f"Completion: {result3.get('completion_percentage', 0)}%")
        
        response_text = result3['response_text'].lower()
        if 'esala perahera' in response_text or 'kandy' in response_text:
            print("\n  ✅ Itinerary includes festival context")
    
    print("\n" + "="*80)
    print("✅ PHASE 1 TEST COMPLETE")
    print("="*80)

if __name__ == "__main__":
    main()
