#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Phase 1 Multi-Scenario Testing - Validate All Interest Categories

Tests 6 different scenarios covering all 7 interest categories:
1. Nature & Wildlife (national parks, safari)
2. Beaches & Relaxation (ocean, peaceful)
3. Adventure & Hiking (trekking, climbing)
4. Culture & Heritage (temples, history)
5. Food & Dining (cuisine, restaurants)
6. Festivals & Events (Esala Perahera)
7. Mixed Interests (combination)
"""

import sys
import io
import requests
import json
import time
from typing import Dict, List

# Fix Windows console encoding
if sys.platform == "win32":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

CHAT_SERVICE_URL = "http://localhost:8080/chat/message"

SCENARIOS = [
    {
        "name": "Nature & Wildlife Enthusiast",
        "user_id": "nature_user",
        "thread_id": "nature_thread",
        "messages": [
            "I want to visit Sri Lanka for 4 days. I love wildlife and national parks.",
            "Can you recommend some nature spots with elephants and leopards?",
            "Perfect! I also enjoy bird watching. Include that in the plan."
        ],
        "expected_interests": ["nature", "wildlife"],
        "expected_keywords": ["yala", "wilpattu", "safari", "elephant", "national park"]
    },
    {
        "name": "Beach & Relaxation Seeker",
        "user_id": "beach_user",
        "thread_id": "beach_thread",
        "messages": [
            "Planning a 3-day beach vacation in Sri Lanka. Budget is $800.",
            "I want peaceful beaches with good surfing spots.",
            "Also looking for some spa and wellness experiences by the ocean."
        ],
        "expected_interests": ["beaches", "relaxation"],
        "expected_keywords": ["beach", "coast", "unawatuna", "mirissa", "spa", "peaceful"]
    },
    {
        "name": "Adventure & Hiking Lover",
        "user_id": "adventure_user",
        "thread_id": "adventure_thread",
        "messages": [
            "I'm an adventure traveler planning 5 days in Sri Lanka. I love hiking!",
            "What are the best trekking routes? I heard about Ella and Adam's Peak.",
            "I also want to try white water rafting and rock climbing if possible."
        ],
        "expected_interests": ["adventure", "nature"],
        "expected_keywords": ["hiking", "trekking", "ella", "adam's peak", "climbing", "adventure"]
    },
    {
        "name": "Culture & Heritage Explorer",
        "user_id": "culture_user",
        "thread_id": "culture_thread",
        "messages": [
            "I want to explore Sri Lanka's cultural heritage for 4 days.",
            "I'm interested in ancient temples, Buddhist sites, and historical places.",
            "Can you include Sigiriya Rock and some traditional craft villages?"
        ],
        "expected_interests": ["culture", "history"],
        "expected_keywords": ["temple", "sigiriya", "anuradhapura", "kandy", "heritage", "cultural"]
    },
    {
        "name": "Food & Culinary Tourist",
        "user_id": "foodie_user",
        "thread_id": "foodie_thread",
        "messages": [
            "I'm a foodie planning 3 days in Sri Lanka to explore local cuisine.",
            "I want to try authentic Sri Lankan dishes, street food, and spices.",
            "Are there any cooking classes or food tours available?"
        ],
        "expected_interests": ["food", "culture"],
        "expected_keywords": ["cuisine", "food", "restaurant", "cooking", "spices", "dining"]
    },
    {
        "name": "Festival & Cultural Events",
        "user_id": "festival_user",
        "thread_id": "festival_thread",
        "messages": [
            "I want to visit Sri Lanka during a major festival. What's happening in July?",
            "I heard about Esala Perahera in Kandy. When exactly is it in 2026?",
            "Great! Plan a 4-day trip around the Esala Perahera with cultural experiences."
        ],
        "expected_interests": ["festivals", "culture"],
        "expected_keywords": ["esala perahera", "july 29", "festival", "kandy", "cultural"]
    },
    {
        "name": "Mixed Interests - Complete Experience",
        "user_id": "mixed_user",
        "thread_id": "mixed_thread",
        "messages": [
            "Planning a 7-day comprehensive trip to Sri Lanka. I love nature, culture, and beaches!",
            "I want to see elephants, visit temples, and relax by the ocean.",
            "Also interested in trying local food and maybe catching a cultural festival if possible."
        ],
        "expected_interests": ["nature", "culture", "beaches", "food", "festivals"],
        "expected_keywords": ["yala", "sigiriya", "kandy", "beach", "cuisine", "temple"]
    }
]

def send_message(msg: str, user_id: str, thread_id: str) -> Dict:
    """Send message and return response"""
    payload = {"message": msg, "user_id": user_id, "thread_id": thread_id}
    
    try:
        response = requests.post(CHAT_SERVICE_URL, json=payload, timeout=60)
        response.raise_for_status()
        result = response.json()
        
        # Debug: Check if we got valid data
        if not result.get('response_text'):
            print(f"   ⚠️  Warning: Empty response_text. Keys: {list(result.keys())}")
        
        return result
    except Exception as e:
        print(f"   ❌ Exception: {e}")
        return {"error": str(e), "response_text": "", "trip_context": ""}

def validate_interests(trip_context: str, expected: List[str]) -> Dict:
    """Check if expected interests are detected"""
    context_lower = trip_context.lower()
    detected = [interest for interest in expected if interest in context_lower]
    missing = [interest for interest in expected if interest not in context_lower]
    
    return {
        "detected": detected,
        "missing": missing,
        "score": len(detected) / len(expected) if expected else 0
    }

def validate_keywords(response_text: str, keywords: List[str]) -> Dict:
    """Check if expected keywords appear in response"""
    response_lower = response_text.lower()
    found = [kw for kw in keywords if kw.lower() in response_lower]
    
    return {
        "found": found,
        "count": len(found),
        "total": len(keywords)
    }

def run_scenario(scenario: Dict) -> Dict:
    """Run a complete scenario and return results"""
    print(f"\n{'='*80}")
    print(f"🧪 SCENARIO: {scenario['name']}")
    print(f"{'='*80}")
    
    results = {
        "scenario": scenario['name'],
        "messages": [],
        "interests_detected": [],
        "keywords_found": [],
        "final_completion": 0,
        "success": False
    }
    
    for idx, msg in enumerate(scenario['messages'], 1):
        print(f"\n📤 Message #{idx}: {msg[:80]}{'...' if len(msg) > 80 else ''}")
        
        result = send_message(msg, scenario['user_id'], scenario['thread_id'])
        
        # Check for actual error (not None)
        if result.get("error") and result["error"] is not None:
            print(f"❌ Error: {result['error']}")
            results['messages'].append({"error": result['error']})
            continue
        
        response_text = result.get('response_text', '')
        trip_context = result.get('trip_context', '')
        completion = result.get('completion_percentage', 0)
        
        if not response_text:
            print(f"⚠️  Empty response (keys: {list(result.keys())})")
            continue
        
        print(f"✅ Response ({len(response_text)} chars)")
        print(f"   First 150 chars: {response_text[:150]}...")
        print(f"   Completion: {completion}%")
        
        # Extract interests from context
        if trip_context:
            print(f"   Context: {trip_context[:100]}...")
        
        results['messages'].append({
            "message": msg,
            "response_length": len(response_text),
            "completion": completion,
            "trip_context": trip_context
        })
        
        results['final_completion'] = completion
        
        time.sleep(2)  # Rate limiting
    
    # Final validation
    final_context = results['messages'][-1].get('trip_context', '') if results['messages'] else ''
    final_response = ""
    for msg in results['messages']:
        if 'error' not in msg:
            final_response += msg.get('trip_context', '') + " "
    
    # Validate interests
    interest_validation = validate_interests(final_context, scenario['expected_interests'])
    results['interests_detected'] = interest_validation['detected']
    results['interests_missing'] = interest_validation['missing']
    results['interest_score'] = interest_validation['score']
    
    # Validate keywords
    keyword_validation = validate_keywords(final_response, scenario['expected_keywords'])
    results['keywords_found'] = keyword_validation['found']
    results['keyword_count'] = keyword_validation['count']
    results['keyword_total'] = keyword_validation['total']
    
    # Success criteria: At least 50% interests + 30% keywords
    results['success'] = (
        results['interest_score'] >= 0.5 and 
        (results['keyword_count'] / results['keyword_total']) >= 0.3
    )
    
    # Print validation summary
    print(f"\n📊 VALIDATION RESULTS:")
    print(f"   Interests: {len(results['interests_detected'])}/{len(scenario['expected_interests'])} detected ({results['interest_score']*100:.0f}%)")
    if results['interests_detected']:
        print(f"      ✅ Detected: {', '.join(results['interests_detected'])}")
    if results['interests_missing']:
        print(f"      ⚠️  Missing: {', '.join(results['interests_missing'])}")
    
    print(f"   Keywords: {results['keyword_count']}/{results['keyword_total']} found")
    if results['keywords_found']:
        print(f"      ✅ Found: {', '.join(results['keywords_found'][:5])}")
    
    print(f"   Final Completion: {results['final_completion']}%")
    print(f"   Overall: {'✅ PASS' if results['success'] else '⚠️  NEEDS REVIEW'}")
    
    return results

def main():
    print("🧪 PHASE 1 MULTI-SCENARIO TESTING")
    print("="*80)
    print("Testing all 7 interest categories:")
    print("  1. Nature & Wildlife")
    print("  2. Beaches & Relaxation")
    print("  3. Adventure & Hiking")
    print("  4. Culture & Heritage")
    print("  5. Food & Culinary")
    print("  6. Festivals & Events")
    print("  7. Mixed Interests")
    print("="*80)
    
    all_results = []
    
    for scenario in SCENARIOS:
        result = run_scenario(scenario)
        all_results.append(result)
        time.sleep(3)  # Pause between scenarios
    
    # Final Summary
    print(f"\n\n{'='*80}")
    print("📊 OVERALL TEST SUMMARY")
    print(f"{'='*80}")
    
    total_scenarios = len(all_results)
    passed_scenarios = sum(1 for r in all_results if r['success'])
    
    print(f"\nScenarios Tested: {total_scenarios}")
    print(f"Passed: {passed_scenarios}/{total_scenarios} ({passed_scenarios/total_scenarios*100:.0f}%)")
    
    print(f"\n{'Scenario':<40} {'Interests':<15} {'Keywords':<15} {'Status':<10}")
    print("-"*80)
    
    for result in all_results:
        interest_str = f"{len(result['interests_detected'])}/{len(result['interests_detected']) + len(result.get('interests_missing', []))}"
        keyword_str = f"{result['keyword_count']}/{result['keyword_total']}"
        status = "✅ PASS" if result['success'] else "⚠️  REVIEW"
        
        print(f"{result['scenario']:<40} {interest_str:<15} {keyword_str:<15} {status:<10}")
    
    # Interest category coverage
    print(f"\n📊 Interest Category Coverage:")
    all_interests = set()
    for result in all_results:
        all_interests.update(result['interests_detected'])
    
    interest_categories = ['nature', 'beaches', 'adventure', 'culture', 'food', 'relaxation', 'festivals']
    for category in interest_categories:
        detected = "✅" if category in all_interests else "⚠️ "
        print(f"   {detected} {category.capitalize()}")
    
    print(f"\n{'='*80}")
    if passed_scenarios == total_scenarios:
        print("🎉 ALL SCENARIOS PASSED! Phase 1 is working perfectly across all interests.")
    elif passed_scenarios >= total_scenarios * 0.7:
        print("✅ MOST SCENARIOS PASSED! Phase 1 is working well with minor improvements needed.")
    else:
        print("⚠️  REVIEW NEEDED: Several scenarios need attention.")
    print(f"{'='*80}")

if __name__ == "__main__":
    main()
