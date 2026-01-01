#!/usr/bin/env python3
"""
Test script specifically for the dining service to verify the Google Places API fix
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

def test_health():
    """Test the health endpoint."""
    print_info("Testing health endpoint...")
    try:
        url = urljoin(BASE_URL, "/health")
        req = urllib.request.Request(url)
        with urllib.request.urlopen(req, timeout=5) as response:
            data = json.loads(response.read().decode())
            if data.get("status") == "ok":
                print_success("Health endpoint working")
                return True
            else:
                print_error(f"Health endpoint returned: {data}")
                return False
    except Exception as e:
        print_error(f"Health endpoint failed: {str(e)}")
        return False

def test_dining_suggest():
    """Test the dining suggestion endpoint with Google Places API."""
    print_info("Testing dining suggestion endpoint (Google Places API)...")
    
    # Test with a 2-day trip
    request_data = {
        "locations": [
            {
                "city": "New York",
                "in_date": "2025-12-27",
                "out_date": "2025-12-29"  # 2 days
            }
        ],
        "user_preferences": {
            "cuisine": ["Italian"],
            "diet": ["vegetarian"]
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
                print_success("Dining suggestion endpoint working!")
                city_result = data["restaurants"][0]
                print(f"\n  City: {city_result.get('city', 'N/A')}")
                
                recommendations = city_result.get("recommendations", {})
                total_count = (
                    len(recommendations.get("breakfast", [])) +
                    len(recommendations.get("lunch", [])) +
                    len(recommendations.get("dinner", []))
                )
                print(f"  Found {total_count} total restaurant recommendations (duration-based)")
                print(f"    - Breakfast: {len(recommendations.get('breakfast', []))} restaurants")
                print(f"    - Lunch: {len(recommendations.get('lunch', []))} restaurants")
                print(f"    - Dinner: {len(recommendations.get('dinner', []))} restaurants")
                
                print(f"\n  Note: For a 2-day stay, the system intelligently limits recommendations")
                print(f"        to avoid overwhelming with unnecessary options.")
                
                # Show sample restaurants
                all_restaurants = (
                    recommendations.get("breakfast", []) +
                    recommendations.get("lunch", []) +
                    recommendations.get("dinner", [])
                )
                
                if len(all_restaurants) > 0:
                    print("\n  Sample restaurants:")
                    for i, restaurant in enumerate(all_restaurants[:3], 1):
                        print(f"    {i}. {restaurant.get('name', 'N/A')} - Rating: {restaurant.get('rating', 'N/A')}")
                
                return True
            else:
                print_error("No restaurant data returned")
                print(f"Response: {json.dumps(data, indent=2)}")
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
    print("DINING SERVICE TEST - Google Places API Verification")
    print("="*70 + "\n")
    
    # Test health endpoint
    if not test_health():
        print_error("\nService is not running. Please start the dining service first.")
        print_info("Run: cd dining-service && python main.py")
        return False
    
    print()
    
    # Test dining suggestion
    success = test_dining_suggest()
    
    print("\n" + "="*70)
    if success:
        print("✓ ALL TESTS PASSED - Google Places API is working correctly!")
    else:
        print("✗ TESTS FAILED - Check the error messages above")
        print("\nTroubleshooting:")
        print("  1. Verify GOOGLE_PLACES_API_KEY is set in dining-service/.env")
        print("  2. Ensure 'Places API (New)' is enabled in Google Cloud Console")
        print("  3. Verify billing is enabled for your Google Cloud project")
        print("  4. Check API key restrictions in Google Cloud Console")
    print("="*70 + "\n")
    
    return success

if __name__ == "__main__":
    import sys
    success = main()
    sys.exit(0 if success else 1)
