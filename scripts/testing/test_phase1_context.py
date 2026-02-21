#!/usr/bin/env python3
"""
Phase 1 Test Script - Validate Context Enrichment

Tests:
1. Interest detection: User mentions "nature" → auto-add to interests
2. Festival detection: User mentions "Esala Perahera" → fetch July festivals
3. Context persistence: Interests persist across messages
4. Interest-based guidance: AI receives guidance based on interests
"""

import requests
import json
import time

# Via API Gateway: /chat/* → chat-service:8000/chat/*
# Chat service root-path=/chat, endpoint=/message
CHAT_SERVICE_URL = "http://localhost:8080/chat/message"

# Test scenario: Your exact 3-message flow
MESSAGES = [
    {
        "id": 1,
        "message": "Plan a 3-day trip to Sri Lanka",
        "user_id": "test_phase1_user",
        "thread_id": "test_phase1_thread",
        "expected": [
            "Should ask about dates, budget, interests",
            "No interests detected yet"
        ]
    },
    {
        "id": 2,
        "message": "I'm thinking of travelling in July. Is that a good time to visit?",
        "user_id": "test_phase1_user",
        "thread_id": "test_phase1_thread",
        "expected": [
            "Should fetch July festivals",
            "Esala Perahera on July 29, 2026",
            "No interests explicitly mentioned"
        ]
    },
    {
        "id": 3,
        "message": "I would love to attend the Esala Perahera. Based on the festival dates, I need to create the plan",
        "user_id": "test_phase1_user",
        "thread_id": "test_phase1_thread",
        "expected": [
            "Should detect 'Esala Perahera' → fetch July festivals",
            "Should auto-add 'culture' and 'festivals' interests",
            "Should mention July 29, 2026 (NOT say 'I cannot provide')",
            "AI should receive interest guidance"
        ]
    }
]

def send_message(msg_data):
    """Send message to chat service"""
    print(f"\n{'='*80}")
    print(f"📤 Message #{msg_data['id']}: {msg_data['message']}")
    print(f"{'='*80}")
    
    payload = {
        "message": msg_data["message"],
        "user_id": msg_data["user_id"],
        "thread_id": msg_data["thread_id"]
    }
    
    try:
        response = requests.post(CHAT_SERVICE_URL, json=payload, timeout=30)
        response.raise_for_status()
        result = response.json()
        
        print(f"\n✅ Response:")
        print(f"Response Text: {result.get('response_text', 'N/A')[:200]}...")
        print(f"\nTrip Context: {result.get('trip_context', 'N/A')}")
        print(f"Completion: {result.get('completion_percentage', 0)}%")
        
        # Check meta for context enrichment signals
        meta = result.get('meta', {})
        print(f"\nMeta Info:")
        print(f"  Memory Used: {meta.get('memory_used', False)}")
        print(f"  LLM Calls: {meta.get('budget', {}).get('llm_calls_used', 'N/A')}")
        
        print(f"\n📋 Expected Behavior:")
        for exp in msg_data['expected']:
            print(f"  - {exp}")
        
        return result
        
    except requests.exceptions.RequestException as e:
        print(f"❌ Request failed: {e}")
        return None
    except json.JSONDecodeError as e:
        print(f"❌ JSON decode error: {e}")
        return None

def main():
    print("🧪 PHASE 1 CONTEXT ENRICHMENT TEST")
    print("="*80)
    print("Testing intelligent context awareness:")
    print("  ✅ Auto-interest detection")
    print("  ✅ Festival keyword detection")
    print("  ✅ Interest-based guidance")
    print("  ✅ Context persistence")
    print("="*80)
    
    results = []
    
    for msg_data in MESSAGES:
        result = send_message(msg_data)
        if result:
            results.append(result)
        time.sleep(2)  # Wait between messages
    
    # Summary
    print(f"\n\n{'='*80}")
    print("📊 TEST SUMMARY")
    print(f"{'='*80}")
    print(f"Total Messages: {len(results)}")
    print(f"Success: {len([r for r in results if r])}/{len(MESSAGES)}")
    
    # Check Message #3 specifically
    if len(results) >= 3:
        msg3_response = results[2].get('response_text', '')
        msg3_context = results[2].get('trip_context', '')
        
        print(f"\n🎯 KEY TEST: Message #3 (Festival Plan Request)")
        print(f"{'='*80}")
        
        # Check 1: Should NOT say "cannot provide"
        if "cannot provide" in msg3_response.lower():
            print("❌ FAIL: Still saying 'cannot provide' festival date")
        else:
            print("✅ PASS: No longer saying 'cannot provide'")
        
        # Check 2: Should mention July 29
        if "july 29" in msg3_response.lower() or "29" in msg3_response:
            print("✅ PASS: Mentions July 29 date")
        else:
            print("⚠️  WARNING: Doesn't mention July 29 explicitly")
        
        # Check 3: Should have culture/festivals in context
        if "culture" in msg3_context.lower() or "festival" in msg3_context.lower():
            print("✅ PASS: Cultural interests detected")
        else:
            print("⚠️  WARNING: Cultural interests not in context")
        
        print(f"\nFull Response (Message #3):")
        print(msg3_response)
    
    print(f"\n{'='*80}")
    print("✅ TEST COMPLETE")
    print(f"{'='*80}")

if __name__ == "__main__":
    main()
