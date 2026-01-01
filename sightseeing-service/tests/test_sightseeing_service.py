#!/usr/bin/env python3
"""
Comprehensive test suite for the sightseeing service
Tests all major endpoints: search, suggest_experiences, and plan_experiences
"""

import json
import urllib.request
import urllib.error
from urllib.parse import urljoin

BASE_URL = "http://localhost:8007"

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

def test_search():
    """Test the search endpoint for tourist attractions."""
    print_header("TEST 1: Search Endpoint")
    print_info("Testing search for tourist attractions in Paris...")
    
    request_data = {
        "city": "Paris",
        "prefs": {
            "interests": ["historical sites", "museums", "art"]
        },
        "limit": 10
    }
    
    try:
        url = urljoin(BASE_URL, "/search")
        req = urllib.request.Request(
            url,
            data=json.dumps(request_data).encode('utf-8'),
            headers={'Content-Type': 'application/json'},
            method='POST'
        )
        
        with urllib.request.urlopen(req, timeout=30) as response:
            data = json.loads(response.read().decode())
            
            if "items" in data:
                items = data["items"]
                print_success(f"Search endpoint working - found {len(items)} attractions")
                
                if len(items) > 0:
                    print("\n  Sample attractions:")
                    for i, item in enumerate(items[:5], 1):
                        name = item.get('name', 'N/A')
                        rating = item.get('rating', 'N/A')
                        print(f"    {i}. {name} - Rating: {rating}")
                    return True
                else:
                    print_error("No attractions returned")
                    return False
            else:
                print_error("Invalid response format")
                print(f"Response: {json.dumps(data, indent=2)[:500]}")
                return False
                
    except urllib.error.HTTPError as e:
        error_body = e.read().decode()
        print_error(f"HTTP Error {e.code}: {e.reason}")
        print(f"  Response: {error_body[:500]}")
        return False
    except Exception as e:
        print_error(f"Request failed: {str(e)}")
        return False

def test_suggest_experiences():
    """Test the suggest_experiences endpoint."""
    print_header("TEST 2: Suggest Experiences Endpoint")
    print_info("Testing experience suggestions using Gemini AI...")
    
    request_data = {
        "user_id": "test_user_123",
        "queries": [
            "romantic evening activities in Paris",
            "family-friendly attractions in Tokyo",
            "adventure activities in New Zealand"
        ]
    }
    
    try:
        url = urljoin(BASE_URL, "/suggest_experiences")
        req = urllib.request.Request(
            url,
            data=json.dumps(request_data).encode('utf-8'),
            headers={'Content-Type': 'application/json'},
            method='POST'
        )
        
        with urllib.request.urlopen(req, timeout=60) as response:
            data = json.loads(response.read().decode())
            
            if "results" in data and data.get("user_id") == "test_user_123":
                print_success("Suggest experiences endpoint working")
                results = data["results"]
                print(f"\n  Generated suggestions for {len(request_data['queries'])} queries")
                
                # Show sample results
                if isinstance(results, dict) and len(results) > 0:
                    print("\n  Sample suggestions:")
                    for key, value in list(results.items())[:2]:
                        print(f"    Query: {key}")
                        if isinstance(value, list) and len(value) > 0:
                            print(f"      → {len(value)} suggestions")
                        elif isinstance(value, str):
                            print(f"      → {value[:100]}...")
                
                return True
            else:
                print_error("Invalid response format")
                print(f"Response: {json.dumps(data, indent=2)[:500]}")
                return False
                
    except urllib.error.HTTPError as e:
        error_body = e.read().decode()
        print_error(f"HTTP Error {e.code}: {e.reason}")
        print(f"  Response: {error_body[:500]}")
        
        # Check if it's an API key issue
        if "gemini" in error_body.lower() or "key" in error_body.lower():
            print_error("⚠ This might be a Gemini API key issue")
        return False
    except Exception as e:
        print_error(f"Request failed: {str(e)}")
        return False

def test_plan_experiences():
    """Test the plan_experiences endpoint."""
    print_header("TEST 3: Plan Experiences Endpoint")
    print_info("Testing detailed experience planning with Gemini AI...")
    
    request_data = {
        "user_id": "test_user_456",
        "user_preferences": [
            "historical sites",
            "local cuisine",
            "cultural experiences",
            "photography"
        ],
        "add_cities": ["Paris", "Rome"],
        "considerations": ["3-day trip", "moderate budget"]
    }
    
    try:
        url = urljoin(BASE_URL, "/plan_experiences")
        req = urllib.request.Request(
            url,
            data=json.dumps(request_data).encode('utf-8'),
            headers={'Content-Type': 'application/json'},
            method='POST'
        )
        
        with urllib.request.urlopen(req, timeout=90) as response:
            data = json.loads(response.read().decode())
            
            if "user_id" in data and data.get("user_id") == "test_user_456":
                print_success("Plan experiences endpoint working")
                
                # Check response structure
                has_raw = "raw_response" in data
                has_summarized = "summarized_response" in data
                has_updates = "updates" in data
                
                print(f"\n  Response includes:")
                print(f"    - Raw response: {'✓' if has_raw else '✗'}")
                print(f"    - Summarized response: {'✓' if has_summarized else '✗'}")
                print(f"    - Updates: {'✓' if has_updates else '✗'}")
                
                if has_raw and has_summarized:
                    print_success("All response components present")
                    return True
                else:
                    print_error("Missing response components")
                    return False
            else:
                print_error("Invalid response format")
                print(f"Response: {json.dumps(data, indent=2)[:500]}")
                return False
                
    except urllib.error.HTTPError as e:
        error_body = e.read().decode()
        print_error(f"HTTP Error {e.code}: {e.reason}")
        print(f"  Response: {error_body[:500]}")
        
        # Check if it's an API key issue
        if "gemini" in error_body.lower() or "key" in error_body.lower():
            print_error("⚠ This might be a Gemini API key issue")
        return False
    except Exception as e:
        print_error(f"Request failed: {str(e)}")
        return False

def main():
    print("\n" + "="*70)
    print("SIGHTSEEING SERVICE COMPREHENSIVE TEST SUITE")
    print("="*70)
    print("\nThis test suite validates:")
    print("  1. Health check")
    print("  2. Search endpoint (Google Places API)")
    print("  3. Suggest experiences endpoint (Gemini AI)")
    print("  4. Plan experiences endpoint (Gemini AI)")
    print("="*70)
    
    # Test health first
    if not test_health():
        print_error("\n❌ Service is not running. Please start the sightseeing service first.")
        print_info("Run: cd sightseeing-service && python main.py")
        return False
    
    print()
    
    # Run all tests
    results = {
        "Search": test_search(),
        "Suggest Experiences": test_suggest_experiences(),
        "Plan Experiences": test_plan_experiences()
    }
    
    # Summary
    print("\n" + "="*70)
    print("TEST SUMMARY")
    print("="*70)
    
    passed = sum(results.values())
    total = len(results)
    
    for test_name, result in results.items():
        status = "✓ PASS" if result else "✗ FAIL"
        print(f"{status} - {test_name}")
    
    print("="*70)
    
    if passed == total:
        print_success(f"\n✅ ALL {total} TESTS PASSED!")
        print("\nThe sightseeing service is working correctly:")
        print("  ✓ Google Places API integration")
        print("  ✓ Gemini AI experience suggestions")
        print("  ✓ Detailed experience planning")
    else:
        print_error(f"\n❌ {total - passed} of {total} tests failed")
        print("\nTroubleshooting:")
        print("  1. Verify GOOGLE_MAPS_API_KEY is set in sightseeing-service/.env")
        print("  2. Verify GEMINI_GENERATE_KEY is set in sightseeing-service/.env")
        print("  3. Verify GEMINI_SUGGEST_KEY is set in sightseeing-service/.env")
        print("  4. Ensure all APIs are enabled in Google Cloud Console")
        print("  5. Check service logs for detailed error messages")
    
    print("="*70 + "\n")
    
    return passed == total

if __name__ == "__main__":
    import sys
    success = main()
    sys.exit(0 if success else 1)
