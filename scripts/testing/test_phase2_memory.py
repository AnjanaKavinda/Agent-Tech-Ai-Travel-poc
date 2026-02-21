#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Phase 2 Validation Test - Conversation Highlights Extraction

Tests that the system remembers:
1. Dates mentioned in previous messages
2. Budget changes across conversation
3. Locations discussed
4. Activities of interest
5. Group information (solo, couple, family)
6. Preferences (pace, dietary, etc.)
"""

import sys
import io
import requests
import json
import time

# Fix Windows console encoding
if sys.platform == "win32":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

CHAT_SERVICE_URL = "http://localhost:8080/chat/message"

def send_message(msg, user_id, thread_id):
    """Send message and return response"""
    payload = {"message": msg, "user_id": user_id, "thread_id": thread_id}
    
    try:
        response = requests.post(CHAT_SERVICE_URL, json=payload, timeout=60)
        response.raise_for_status()
        return response.json()
    except Exception as e:
        print(f"   ❌ Error: {e}")
        return None

def test_conversation_memory():
    """Test multi-turn conversation with context"""
    print("="*80)
    print("PHASE 2 TEST: Conversation Highlights & Memory")
    print("="*80)
    print("Testing that AI remembers facts across multiple messages:")
    print("  • Dates mentioned")
    print("  • Budget stated")
    print("  • Locations discussed")
    print("  • Activities of interest")
    print("  • Group size/type")
    print("="*80)
    
    user_id = "phase2_test_user"
    thread_id = "phase2_test_thread"
    
    # Message 1: Initial request with dates and budget
    print("\n[Message 1] Initial request with dates + budget")
    print("-"*80)
    msg1 = "I want to visit Sri Lanka for 5 days in July 2026. My budget is $1500."
    print(f"User: {msg1}")
    
    result1 = send_message(msg1, user_id, thread_id)
    if result1:
        response = result1.get('response_text', '')
        print(f"AI: {response[:200]}...")
        print(f"Context: {result1.get('trip_context', 'N/A')[:150]}")
        print(f"Completion: {result1.get('completion_percentage', 0)}%")
    
    time.sleep(3)
    
    # Message 2: Add locations + activities
    print("\n\n[Message 2] Mention specific locations and activities")
    print("-"*80)
    msg2 = "I'm interested in visiting Ella, Kandy, and Yala National Park. I love hiking and wildlife."
    print(f"User: {msg2}")
    
    result2 = send_message(msg2, user_id, thread_id)
    if result2:
        response = result2.get('response_text', '')
        print(f"AI: {response[:200]}...")
        
        # Check if AI remembers July and budget
        response_lower = response.lower()
        if 'july' in response_lower or '$1500' in response or '1500' in response:
            print("\n   ✅ SUCCESS: AI remembers July or budget from Message 1!")
        else:
            print("\n   ⚠️  Note: July/budget not explicitly mentioned in response")
        
        print(f"Context: {result2.get('trip_context', 'N/A')[:150]}")
    
    time.sleep(3)
    
    # Message 3: Add group info + preferences
    print("\n\n[Message 3] Add traveler info and preferences")
    print("-"*80)
    msg3 = "I'm traveling solo and I prefer a relaxed pace. I'm also vegetarian."
    print(f"User: {msg3}")
    
    result3 = send_message(msg3, user_id, thread_id)
    if result3:
        response = result3.get('response_text', '')
        print(f"AI: {response[:250]}...")
        
        # Check if AI remembers previous facts
        response_lower = response.lower()
        memory_check = []
        
        if any(place in response_lower for place in ['ella', 'kandy', 'yala']):
            memory_check.append("✅ Remembers locations (Ella/Kandy/Yala)")
        else:
            memory_check.append("⚠️  Locations not mentioned")
        
        if 'wildlife' in response_lower or 'hiking' in response_lower:
            memory_check.append("✅ Remembers activities (wildlife/hiking)")
        else:
            memory_check.append("⚠️  Activities not mentioned")
        
        if 'july' in response_lower or 'budget' in response_lower or '1500' in response:
            memory_check.append("✅ Remembers July or budget")
        else:
            memory_check.append("⚠️  July/budget not mentioned")
        
        print("\n   Memory Check:")
        for check in memory_check:
            print(f"      {check}")
        
        print(f"\n   Context: {result3.get('trip_context', 'N/A')[:150]}")
    
    time.sleep(3)
    
    # Message 4: Ask about itinerary (should synthesize ALL previous info)
    print("\n\n[Message 4] Request final itinerary (test full context)")
    print("-"*80)
    msg4 = "Great! Can you create the full itinerary now?"
    print(f"User: {msg4}")
    
    result4 = send_message(msg4, user_id, thread_id)
    if result4:
        response = result4.get('response_text', '')
        print(f"AI: {response[:400]}...")
        
        # Comprehensive memory check
        response_lower = response.lower()
        
        print("\n   📊 COMPREHENSIVE MEMORY VALIDATION:")
        print(f"      {'July mentioned:':<25} {'✅ YES' if 'july' in response_lower else '❌ NO'}")
        print(f"      {'Budget ($1500):':<25} {'✅ YES' if '1500' in response else '❌ NO'}")
        print(f"      {'Ella mentioned:':<25} {'✅ YES' if 'ella' in response_lower else '❌ NO'}")
        print(f"      {'Kandy mentioned:':<25} {'✅ YES' if 'kandy' in response_lower else '❌ NO'}")
        print(f"      {'Yala mentioned:':<25} {'✅ YES' if 'yala' in response_lower else '❌ NO'}")
        print(f"      {'Wildlife/hiking:':<25} {'✅ YES' if ('wildlife' in response_lower or 'hiking' in response_lower) else '❌ NO'}")
        print(f"      {'Solo traveler:':<25} {'✅ YES' if 'solo' in response_lower else '❌ NO'}")
        print(f"      {'Vegetarian:':<25} {'✅ YES' if 'vegetarian' in response_lower else '❌ NO'}")
        
        # Calculate memory score
        checks = [
            'july' in response_lower,
            '1500' in response,
            'ella' in response_lower,
            'kandy' in response_lower,
            'yala' in response_lower,
            'wildlife' in response_lower or 'hiking' in response_lower,
            'solo' in response_lower,
            'vegetarian' in response_lower
        ]
        score = sum(checks) / len(checks) * 100
        
        print(f"\n   Memory Score: {score:.0f}% ({sum(checks)}/{len(checks)} facts remembered)")
        
        if score >= 70:
            print("   🎉 EXCELLENT: Phase 2 is working great!")
        elif score >= 50:
            print("   ✅ GOOD: Phase 2 is working, some optimization possible")
        else:
            print("   ⚠️  NEEDS REVIEW: Memory retention needs improvement")
        
        print(f"\n   Completion: {result4.get('completion_percentage', 0)}%")
    
    print("\n" + "="*80)
    print("TEST COMPLETE")
    print("="*80)

def main():
    test_conversation_memory()

if __name__ == "__main__":
    main()
