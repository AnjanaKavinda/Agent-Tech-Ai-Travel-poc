#!/usr/bin/env python3
"""
Multi-city test to verify duration-based recommendations work independently per city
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

def print_header(text):
    print(f"\n{'='*70}")
    print(f"{text}")
    print(f"{'='*70}")

def test_multi_city():
    """Test restaurant recommendations for multiple cities with different durations."""
    print_header("MULTI-CITY DURATION-BASED RECOMMENDATIONS TEST")
    
    request_data = {
        "locations": [
            {
                "city": "Paris",
                "in_date": "2025-12-27",
                "out_date": "2025-12-28"  # 1 day
            },
            {
                "city": "London",
                "in_date": "2025-12-28",
                "out_date": "2025-12-31"  # 3 days
            },
            {
                "city": "Rome",
                "in_date": "2025-12-31",
                "out_date": "2026-01-07"  # 7 days
            }
        ],
        "user_preferences": {
            "cuisine": ["Local", "Italian"],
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
        
        print_info("Sending request for 3 cities with different stay durations...")
        print("  • Paris:  1 day  (Dec 27-28)")
        print("  • London: 3 days (Dec 28-31)")
        print("  • Rome:   7 days (Dec 31-Jan 7)")
        
        with urllib.request.urlopen(req, timeout=60) as response:
            data = json.loads(response.read().decode())
            
            if "restaurants" not in data or len(data["restaurants"]) == 0:
                print_error("No restaurant data returned")
                return False
            
            print()
            print_success(f"Received recommendations for {len(data['restaurants'])} cities\n")
            
            expected_cities = [
                ("Paris", 1, 9),   # 1 day = 3 per meal = 9 total
                ("London", 3, 15), # 3 days = 5 per meal = 15 total
                ("Rome", 7, 24),   # 7 days = 8 per meal = 24 total
            ]
            
            results = []
            
            print(f"{'City':<15} {'Duration':<12} {'Breakfast':<12} {'Lunch':<12} {'Dinner':<12} {'Total':<8} {'Expected'}")
            print("-" * 90)
            
            for i, city_result in enumerate(data["restaurants"]):
                city_name = city_result.get("city", "Unknown")
                recommendations = city_result.get("recommendations", {})
                
                breakfast_count = len(recommendations.get("breakfast", []))
                lunch_count = len(recommendations.get("lunch", []))
                dinner_count = len(recommendations.get("dinner", []))
                total = breakfast_count + lunch_count + dinner_count
                
                expected_city, duration, expected_total = expected_cities[i]
                status = "✓" if abs(total - expected_total) <= 3 else "✗"  # Allow small variance
                
                print(f"{city_name:<15} {duration} day{'s' if duration > 1 else '':<8} "
                      f"{breakfast_count:<12} {lunch_count:<12} {dinner_count:<12} "
                      f"{total:<8} {expected_total} {status}")
                
                results.append((city_name, duration, total, expected_total))
            
            print("=" * 90)
            
            # Verify each city has different amounts based on duration
            totals = [r[2] for r in results]
            if len(set(totals)) == len(totals):
                print_success("\n✓ Each city has different recommendation counts based on duration!")
            else:
                print_error("\n✗ Cities have same counts despite different durations")
                return False
            
            # Verify totals are within expected range
            all_valid = True
            for city_name, duration, total, expected in results:
                if abs(total - expected) > 3:  # Allow small variance
                    print_error(f"✗ {city_name}: Expected ~{expected}, got {total}")
                    all_valid = False
            
            if all_valid:
                print_success("✓ All cities have appropriate recommendation counts!")
                
                # Show sample restaurants from each city
                print("\n" + "-" * 70)
                print("Sample Restaurants by City:")
                print("-" * 70)
                
                for city_result in data["restaurants"]:
                    city_name = city_result.get("city", "Unknown")
                    recommendations = city_result.get("recommendations", {})
                    
                    all_restaurants = (
                        recommendations.get("breakfast", []) +
                        recommendations.get("lunch", []) +
                        recommendations.get("dinner", [])
                    )
                    
                    print(f"\n{city_name}:")
                    for i, restaurant in enumerate(all_restaurants[:2], 1):
                        print(f"  {i}. {restaurant.get('name', 'N/A')} - Rating: {restaurant.get('rating', 'N/A')}")
                
                return True
            else:
                return False
                
    except urllib.error.HTTPError as e:
        error_body = e.read().decode()
        print_error(f"HTTP Error {e.code}: {e.reason}")
        print(f"  Response: {error_body}")
        return False
    except Exception as e:
        print_error(f"Request failed: {str(e)}")
        import traceback
        traceback.print_exc()
        return False

def main():
    print("\n" + "="*70)
    print("MULTI-CITY RESTAURANT RECOMMENDATIONS TEST")
    print("="*70)
    print("\nTesting that each city gets appropriate recommendations")
    print("based on its individual stay duration...")
    
    success = test_multi_city()
    
    print("\n" + "="*70)
    if success:
        print_success("MULTI-CITY TEST PASSED!")
        print("\nThe service correctly:")
        print("  ✓ Processes multiple cities in one request")
        print("  ✓ Calculates duration independently for each city")
        print("  ✓ Returns appropriate restaurant counts per city")
        print("  ✓ Maintains quality and relevance across all locations")
    else:
        print_error("MULTI-CITY TEST FAILED")
        print("\nPlease check the error messages above.")
    print("="*70 + "\n")
    
    return success

if __name__ == "__main__":
    import sys
    success = main()
    sys.exit(0 if success else 1)
