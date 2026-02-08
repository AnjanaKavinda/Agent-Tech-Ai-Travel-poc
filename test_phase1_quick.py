#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Phase 1 Quick Validation - Test 3 Key Scenarios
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

SCENARIOS = [
    {
        "name": "Nature & Wildlife",
        "user_id": "nature_quick",
        "thread_id": "nature_quick_thread",
        "message": "I want to visit Sri Lanka for 4 days. I love wildlife, national parks, and bird watching.",
        "expected_interests": ["nature", "wildlife"],
    },
    {
        "name": "Beach & Relaxation",
        "user_id": "beach_quick",
        "thread_id": "beach_quick_thread",
        "message": "Planning a 3-day beach vacation in Sri Lanka. I want peaceful beaches and spa experiences by the ocean.",
        "expected_interests": ["beaches", "relaxation"],
    },
    {
        "name": "Festival & Culture (Esala Perahera)",
        "user_id": "festival_quick",
        "thread_id": "festival_quick_thread",
        "message": "I want to visit Sri Lanka in July to attend the Esala Perahera festival. My budget is $1200 for 4 days.",
        "expected_interests": ["festivals", "culture"],
    },
]

def test_scenario(scenario):
    """Test a single scenario"""
    print(f"\n{'='*80}")
    print(f"TEST: {scenario['name']}")
    print(f"{'='*80}")
    print(f"Message: {scenario['message']}")
    
    payload = {
        "message": scenario['message'],
        "user_id": scenario['user_id'],
        "thread_id": scenario['thread_id']
    }
    
    try:
        print("\nSending request...")
        response = requests.post(CHAT_SERVICE_URL, json=payload, timeout=60)
        response.raise_for_status()
        result = response.json()
        
        response_text = result.get('response_text', '')
        trip_context = result.get('trip_context', '')
        completion = result.get('completion_percentage', 0)
        
        print(f"\n✅ SUCCESS ({completion}% complete)")
        print(f"\nResponse (first 200 chars):")
        print(f"   {response_text[:200]}...")
        
        print(f"\nTrip Context:")
        print(f"   {trip_context}")
        
        # Validate interests
        context_lower = trip_context.lower()
        detected = []
        missing = []
        
        for interest in scenario['expected_interests']:
            if interest in context_lower:
                detected.append(interest)
                print(f"   ✅ {interest.capitalize()}: DETECTED")
            else:
                missing.append(interest)
                print(f"   ❌ {interest.capitalize()}: MISSING")
        
        # Overall result
        success_rate = len(detected) / len(scenario['expected_interests']) if scenario['expected_interests'] else 0
        print(f"\nResult: {len(detected)}/{len(scenario['expected_interests'])} interests detected ({success_rate*100:.0f}%)")
        
        if success_rate >= 0.5:
            print("✅ PASS")
        else:
            print("⚠️  NEEDS REVIEW")
        
        return {
            "name": scenario['name'],
            "detected": detected,
            "missing": missing,
            "success_rate": success_rate,
            "completion": completion
        }
        
    except Exception as e:
        print(f"\n❌ ERROR: {e}")
        return {
            "name": scenario['name'],
            "detected": [],
            "missing": scenario['expected_interests'],
            "success_rate": 0,
            "error": str(e)
        }

def main():
    print("="*80)
    print("PHASE 1 QUICK VALIDATION TEST")
    print("Testing 3 key interest categories:")
    print("  1. Nature & Wildlife")
    print("  2. Beaches & Relaxation")
    print("  3. Festivals & Culture")
    print("="*80)
    
    results = []
    for idx, scenario in enumerate(SCENARIOS, 1):
        print(f"\n[{idx}/{len(SCENARIOS)}]")
        result = test_scenario(scenario)
        results.append(result)
        
        if idx < len(SCENARIOS):
            print("\nWaiting 3 seconds before next test...")
            time.sleep(3)
    
    # Summary
    print(f"\n\n{'='*80}")
    print("FINAL SUMMARY")
    print(f"{'='*80}")
    
    total_passed = sum(1 for r in results if r['success_rate'] >= 0.5)
    total_tests = len(results)
    
    print(f"\nTests Passed: {total_passed}/{total_tests} ({total_passed/total_tests*100:.0f}%)")
    
    print(f"\n{'Scenario':<40} {'Detected':<15} {'Status':<10}")
    print("-"*80)
    
    for r in results:
        detected_str = f"{len(r['detected'])}/{len(r['detected']) + len(r['missing'])}"
        status = "✅ PASS" if r['success_rate'] >= 0.5 else "⚠️  REVIEW"
        print(f"{r['name']:<40} {detected_str:<15} {status:<10}")
    
    print("\n" + "="*80)
    if total_passed == total_tests:
        print("🎉 ALL TESTS PASSED! Phase 1 is working correctly.")
    elif total_passed >= total_tests * 0.7:
        print("✅ MOST TESTS PASSED! Phase 1 is working well.")
    else:
        print("⚠️  REVIEW NEEDED: Multiple tests failed.")
    print("="*80)

if __name__ == "__main__":
    main()
