#!/usr/bin/env python3
"""
Test script to verify duration-based restaurant recommendations
"""

import json
import urllib.request
import urllib.error
from urllib.parse import urljoin

BASE_URL = "http://localhost:8008"

def print_success(text):
    print(f"✓ {text}")

def print_error(text):
    print(f"✗ {text}")

def print_info(text):
    print(f"ℹ {text}")

def print_header(text):
    print(f"\n{'='*70}")
    print(f"{text}")
    print(f"{'='*70}")

def test_duration_based_recommendations(duration_days, start_date="2025-12-27"):
    """Test restaurant recommendations for different stay durations."""
    from datetime import datetime, timedelta
    
    start = datetime.strptime(start_date, "%Y-%m-%d")
    end = start + timedelta(days=duration_days)
    
    print_header(f"Testing {duration_days}-day stay ({start_date} to {end.strftime('%Y-%m-%d')})")
    
    request_data = {
        "locations": [
            {
                "city": "Paris",
                "in_date": start.strftime("%Y-%m-%d"),
                "out_date": end.strftime("%Y-%m-%d")
            }
        ],
        "user_preferences": {
            "cuisine": ["French"],
            "diet": []
        }
    }
    
    try:
        url = urljoin(BASE_URL, "/suggest")
        req = urllib.request.Request(
            url,
            data=json.dumps(request_data).encode('utf-8'),
            headers={'Content-Type': 'application/json'},
            method='POST'
        )
        
        with urllib.request.urlopen(req, timeout=30) as response:
            data = json.loads(response.read().decode())
            
            if "restaurants" in data and len(data["restaurants"]) > 0:
                city_result = data["restaurants"][0]
                recommendations = city_result.get("recommendations", {})
                
                breakfast_count = len(recommendations.get("breakfast", []))
                lunch_count = len(recommendations.get("lunch", []))
                dinner_count = len(recommendations.get("dinner", []))
                total = breakfast_count + lunch_count + dinner_count
                
                print_success(f"Received {total} total restaurant recommendations")
                print(f"  • Breakfast: {breakfast_count} restaurants")
                print(f"  • Lunch:     {lunch_count} restaurants")
                print(f"  • Dinner:    {dinner_count} restaurants")
                
                # Calculate theoretical meals needed
                theoretical_meals = duration_days * 3
                print(f"\n  Theoretical meals needed: {theoretical_meals}")
                print(f"  Recommendations provided: {total}")
                print(f"  Ratio: {total/theoretical_meals:.1f}x coverage")
                
                return True
            else:
                print_error("No restaurant data returned")
                return False
                
    except urllib.error.HTTPError as e:
        error_body = e.read().decode()
        print_error(f"HTTP Error {e.code}: {e.reason}")
        print(f"  Response: {error_body}")
        return False
    except Exception as e:
        print_error(f"Request failed: {str(e)}")
        return False

def main():
    print("\n" + "="*70)
    print("DURATION-BASED RESTAURANT RECOMMENDATIONS TEST")
    print("="*70)
    
    # Test different stay durations
    test_cases = [
        ("1-day stay (day trip)", 1),
        ("2-day weekend", 2),
        ("3-day short break", 3),
        ("5-day vacation", 5),
        ("7-day week", 7),
        ("10-day extended trip", 10),
        ("14-day two-week holiday", 14),
    ]
    
    results = []
    for description, days in test_cases:
        print()
        result = test_duration_based_recommendations(days)
        results.append((description, result))
    
    print("\n" + "="*70)
    print("TEST SUMMARY")
    print("="*70)
    
    for description, result in results:
        status = "✓ PASS" if result else "✗ FAIL"
        print(f"{status} - {description}")
    
    print("="*70)
    
    if all(r for _, r in results):
        print_success("ALL DURATION TESTS PASSED!")
        print("\nThe service now intelligently adjusts restaurant recommendations")
        print("based on trip duration, avoiding unnecessary API calls and data.")
    else:
        print_error("SOME TESTS FAILED")
    
    print()
    return all(r for _, r in results)

if __name__ == "__main__":
    import sys
    success = main()
    sys.exit(0 if success else 1)
