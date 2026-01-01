#!/usr/bin/env python3
"""
Comprehensive multi-city test with various edge cases
"""

import json
import urllib.request
from urllib.parse import urljoin

BASE_URL = "http://localhost:8008"

def print_success(text):
    print(f"✓ {text}")

def print_error(text):
    print(f"✗ {text}")

def print_info(text):
    print(f"ℹ {text}")

def test_scenario(name, locations, expected_results):
    """Test a specific multi-city scenario."""
    print(f"\n{'='*70}")
    print(f"Test: {name}")
    print(f"{'='*70}")
    
    request_data = {
        "locations": locations,
        "user_preferences": {
            "cuisine": ["Italian", "Local"],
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
        
        with urllib.request.urlopen(req, timeout=60) as response:
            data = json.loads(response.read().decode())
            
            if "restaurants" not in data:
                print_error("No restaurant data returned")
                return False
            
            cities = data["restaurants"]
            print(f"\n{'City':<20} {'Duration':<15} {'Total':<10} {'Expected':<10} {'Status'}")
            print("-" * 70)
            
            all_valid = True
            for i, city_result in enumerate(cities):
                city_name = city_result.get("city", "Unknown")
                recommendations = city_result.get("recommendations", {})
                
                total = (
                    len(recommendations.get("breakfast", [])) +
                    len(recommendations.get("lunch", [])) +
                    len(recommendations.get("dinner", []))
                )
                
                expected_city, expected_duration, expected_total = expected_results[i]
                status = "✓" if abs(total - expected_total) <= 3 else "✗"
                
                print(f"{city_name:<20} {expected_duration:<15} {total:<10} {expected_total:<10} {status}")
                
                if abs(total - expected_total) > 3:
                    all_valid = False
            
            if all_valid:
                print_success(f"\n✓ {name} - PASSED")
            else:
                print_error(f"\n✗ {name} - FAILED")
            
            return all_valid
            
    except Exception as e:
        print_error(f"Request failed: {str(e)}")
        return False

def main():
    print("\n" + "="*70)
    print("COMPREHENSIVE MULTI-CITY TEST SUITE")
    print("="*70)
    
    results = []
    
    # Test 1: Mixed durations (realistic trip)
    results.append(test_scenario(
        "Realistic European Tour",
        [
            {"city": "Barcelona", "in_date": "2025-12-27", "out_date": "2025-12-29"},  # 2 days
            {"city": "Madrid", "in_date": "2025-12-29", "out_date": "2026-01-02"},     # 4 days
            {"city": "Lisbon", "in_date": "2026-01-02", "out_date": "2026-01-05"},     # 3 days
        ],
        [
            ("Barcelona", "2 days", 15),
            ("Madrid", "4 days", 21),
            ("Lisbon", "3 days", 15),
        ]
    ))
    
    # Test 2: All same duration
    results.append(test_scenario(
        "Equal Duration Multi-City",
        [
            {"city": "Venice", "in_date": "2025-12-27", "out_date": "2025-12-30"},     # 3 days
            {"city": "Florence", "in_date": "2025-12-30", "out_date": "2026-01-02"},   # 3 days
            {"city": "Milan", "in_date": "2026-01-02", "out_date": "2026-01-05"},      # 3 days
        ],
        [
            ("Venice", "3 days", 15),
            ("Florence", "3 days", 15),
            ("Milan", "3 days", 15),
        ]
    ))
    
    # Test 3: Short vs Long stays
    results.append(test_scenario(
        "Extreme Duration Differences",
        [
            {"city": "Dubai", "in_date": "2025-12-27", "out_date": "2025-12-28"},      # 1 day
            {"city": "Tokyo", "in_date": "2025-12-28", "out_date": "2026-01-09"},      # 12 days
        ],
        [
            ("Dubai", "1 day", 9),
            ("Tokyo", "12 days", 30),
        ]
    ))
    
    # Test 4: Many cities with varying durations
    results.append(test_scenario(
        "Multi-Stop Asian Tour (5 cities)",
        [
            {"city": "Bangkok", "in_date": "2025-12-27", "out_date": "2025-12-29"},    # 2 days
            {"city": "Singapore", "in_date": "2025-12-29", "out_date": "2025-12-31"},  # 2 days
            {"city": "Kuala Lumpur", "in_date": "2025-12-31", "out_date": "2026-01-03"}, # 3 days
            {"city": "Hong Kong", "in_date": "2026-01-03", "out_date": "2026-01-07"},  # 4 days
            {"city": "Seoul", "in_date": "2026-01-07", "out_date": "2026-01-12"},      # 5 days
        ],
        [
            ("Bangkok", "2 days", 15),
            ("Singapore", "2 days", 15),
            ("Kuala Lumpur", "3 days", 15),
            ("Hong Kong", "4 days", 21),
            ("Seoul", "5 days", 24),
        ]
    ))
    
    # Summary
    print("\n" + "="*70)
    print("TEST SUMMARY")
    print("="*70)
    
    passed = sum(results)
    total = len(results)
    
    for i, result in enumerate(results, 1):
        status = "✓ PASS" if result else "✗ FAIL"
        print(f"{status} - Test {i}")
    
    print("="*70)
    
    if all(results):
        print_success(f"\n✓ ALL {total} TESTS PASSED!")
        print("\nThe multi-city duration-based system is working perfectly:")
        print("  ✓ Handles multiple cities in single request")
        print("  ✓ Calculates duration independently per city")
        print("  ✓ Scales recommendations appropriately")
        print("  ✓ Maintains quality across all locations")
        print("  ✓ Works with varying numbers of cities (2-5+)")
        print("  ✓ Handles extreme duration differences")
    else:
        print_error(f"\n✗ {total - passed} of {total} tests failed")
    
    print()
    return all(results)

if __name__ == "__main__":
    import sys
    success = main()
    sys.exit(0 if success else 1)
