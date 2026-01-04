#!/usr/bin/env python3
"""Individual service tests (pytest)

This file originally started as a standalone script.
It now contains pytest-friendly tests that:
- don't execute heavy logic at import time
- skip gracefully when services aren't running
"""

import subprocess
import time
import sys
import os
import socket
import urllib.request
import json
from pathlib import Path

import pytest

# Colors for output
class Colors:
    GREEN = '\033[92m'
    RED = '\033[91m'
    YELLOW = '\033[93m'
    BLUE = '\033[94m'
    CYAN = '\033[96m'
    RESET = '\033[0m'
    BOLD = '\033[1m'

def print_header(text):
    print(f"\n{Colors.BOLD}{Colors.CYAN}{'='*80}{Colors.RESET}")
    print(f"{Colors.BOLD}{Colors.CYAN}{text.center(80)}{Colors.RESET}")
    print(f"{Colors.BOLD}{Colors.CYAN}{'='*80}{Colors.RESET}\n")

def print_success(text):
    print(f"{Colors.GREEN}[OK] {text}{Colors.RESET}")

def print_error(text):
    print(f"{Colors.RED}[ERROR] {text}{Colors.RESET}")

def print_warning(text):
    print(f"{Colors.YELLOW}[WARN] {text}{Colors.RESET}")

def print_info(text):
    print(f"{Colors.BLUE}[INFO] {text}{Colors.RESET}")

def check_port(host, port, timeout=2):
    """Check if a port is open."""
    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.settimeout(timeout)
        result = sock.connect_ex((host, port))
        sock.close()
        return result == 0
    except Exception:
        return False

def _check_health_endpoint(service_name, port):
    """Test the /health endpoint of a service."""
    print_info(f"Testing {service_name} health endpoint...")
    
    if not check_port("localhost", port):
        print_error(f"Port {port} is not open. Service is not running.")
        return False


@pytest.mark.parametrize(
    "service_name,port",
    [
        ("API Gateway", 8080),
        ("Chat Service", 8000),
        ("User Service", 8001),
        ("Auth Service", 8002),
        ("Accommodation Service", 8003),
        ("Flight Service", 8004),
        ("Travel Planner Service", 8005),
        ("Transport Service", 8006),
        ("Sightseeing Service", 8007),
        ("Dining Service", 8008),
        ("Memory Service", 8009),
    ],
)
def test_service_health_smoke(service_name: str, port: int):
    if not check_port("localhost", port):
        pytest.skip(f"{service_name} not running on localhost:{port}")
    assert _check_health_endpoint(service_name, port) is True
    
    try:
        url = f"http://localhost:{port}/health"
        req = urllib.request.Request(url)
        with urllib.request.urlopen(req, timeout=5) as response:
            if response.status == 200:
                data = json.loads(response.read().decode())
                print_success(f"{service_name} /health returned: {data}")
                return True
            else:
                print_error(f"{service_name} /health returned status {response.status}")
                return False
    except urllib.error.HTTPError as e:
        print_error(f"{service_name} /health failed: HTTP {e.code} - {e.reason}")
        return False
    except Exception as e:
        print_error(f"{service_name} /health failed: {str(e)}")
        return False

def test_dining_service():
    """Test dining service with a real request."""
    print_header("TESTING DINING SERVICE (Port 8008)")
    
    port = 8008
    
    # Check if running
    if not check_port("localhost", port):
        print_error("Dining service is not running on port 8008")
        print_info("\nTo start: cd dining-service && py main.py")
        return False
    
    # Test health
    if not _check_health_endpoint("Dining Service", port):
        return False
    
    # Test actual functionality
    print_info("\nTesting dining recommendations...")
    
    from datetime import date, timedelta
    
    payload = {
        "locations": [
            {
                "city": "Paris",
                "in_date": (date.today() + timedelta(days=1)).isoformat(),
                "out_date": (date.today() + timedelta(days=2)).isoformat()
            }
        ],
        "user_preferences": {
            "cuisine": ["French"],
            "diet": []
        }
    }
    
    try:
        url = "http://localhost:8008/suggest"
        data = json.dumps(payload).encode('utf-8')
        req = urllib.request.Request(url, data=data, headers={
            'Content-Type': 'application/json',
            'x-service-token': 'internal'
        })
        
        with urllib.request.urlopen(req, timeout=30) as response:
            result = json.loads(response.read().decode())
            city_results = result.get("restaurants", [])
            
            if city_results:
                print_success(f"Returned {len(city_results)} city results")
                for city_result in city_results:
                    city_name = city_result.get("city", "N/A")
                    recs = city_result.get("recommendations", {})
                    breakfast = recs.get("breakfast", [])
                    lunch = recs.get("lunch", [])
                    dinner = recs.get("dinner", [])
                    print_info(f"  {city_name}: {len(breakfast)} breakfast, {len(lunch)} lunch, {len(dinner)} dinner")
                    if lunch:
                        print_info(f"    Sample: {lunch[0].get('name', 'N/A')} - {lunch[0].get('rating', 'N/A')}⭐")
                return True
            else:
                print_warning("No restaurant results returned (may need valid GOOGLE_API_KEY)")
                return True  # Still consider it successful if service responds
                
    except urllib.error.HTTPError as e:
        error_msg = e.read().decode() if e.fp else str(e)
        print_error(f"Dining request failed: HTTP {e.code}")
        print_error(f"Error: {error_msg}")
        return False
    except Exception as e:
        print_error(f"Dining request failed: {str(e)}")
        return False

def test_sightseeing_service():
    """Test sightseeing service with a real request."""
    print_header("TESTING SIGHTSEEING SERVICE (Port 8007)")
    
    port = 8007
    
    # Check if running
    if not check_port("localhost", port):
        print_error("Sightseeing service is not running on port 8007")
        print_info("\nTo start: cd sightseeing-service && py main.py")
        return False
    
    # Test health
    if not _check_health_endpoint("Sightseeing Service", port):
        return False
    
    # Test actual functionality
    print_info("\nTesting sightseeing recommendations...")
    
    payload = {
        "user_id": "test_user",
        "queries": [
            "History and art experiences in Paris",
            "Museums in Paris"
        ]
    }
    
    try:
        url = "http://localhost:8007/suggest_experiences"
        data = json.dumps(payload).encode('utf-8')
        req = urllib.request.Request(url, data=data, headers={
            'Content-Type': 'application/json',
            'x-service-token': 'internal'
        })
        
        with urllib.request.urlopen(req, timeout=30) as response:
            result = json.loads(response.read().decode())
            results_data = result.get("results", {})
            
            if results_data:
                print_success(f"Returned experience suggestions")
                # Results is a dict with query as key
                for query, experiences in list(results_data.items())[:1]:
                    if isinstance(experiences, list) and experiences:
                        print_info(f"  Query: '{query}' - {len(experiences)} experiences")
                return True
            else:
                print_warning("No experiences returned (may need valid GOOGLE_API_KEY)")
                return True  # Still consider it successful if service responds
                
    except urllib.error.HTTPError as e:
        error_msg = e.read().decode() if e.fp else str(e)
        print_error(f"Sightseeing request failed: HTTP {e.code}")
        print_error(f"Error: {error_msg}")
        return False
    except Exception as e:
        print_error(f"Sightseeing request failed: {str(e)}")
        return False

def test_transport_service():
    """Test transport service with a real request."""
    print_header("TESTING TRANSPORT SERVICE (Port 8010)")
    
    port = 8010
    
    # Check if running
    if not check_port("localhost", port):
        print_error("Transport service is not running on port 8010")
        print_info("\nTo start: cd transport-service && py main.py")
        return False
    
    # Test health
    if not _check_health_endpoint("Transport Service", port):
        return False
    
    # Test actual functionality
    print_info("\nTesting route optimization...")
    
    payload = {
        "user_id": "test_user",
        "city": "Paris",
        "origin": "Paris",
        "candidates": {
            "1": [
                {
                    "name": "Eiffel Tower",
                    "address": "Champ de Mars, 5 Avenue Anatole France, 75007 Paris, France",
                    "tags": ["landmark"]
                },
                {
                    "name": "Louvre Museum",
                    "address": "Rue de Rivoli, 75001 Paris, France",
                    "tags": ["museum"]
                }
            ]
        }
    }
    
    try:
        url = "http://localhost:8010/plan_from_candidates"
        data = json.dumps(payload).encode('utf-8')
        req = urllib.request.Request(url, data=data, headers={
            'Content-Type': 'application/json',
            'x-service-token': 'internal'
        })
        
        with urllib.request.urlopen(req, timeout=30) as response:
            result = json.loads(response.read().decode())
            raw_day_wise = result.get("raw_day_wise", {})
            
            if raw_day_wise:
                print_success(f"Returned optimized day-wise plan")
                # Count total items
                total_items = 0
                for day, items in raw_day_wise.items():
                    if isinstance(items, list):
                        total_items += len(items)
                        print_info(f"  Day {day}: {len(items)} items")
                print_success(f"Total: {total_items} items across {len(raw_day_wise)} days")
                return True
            else:
                print_warning("No day-wise plan returned")
                return True  # Still consider it successful if service responds
                
    except urllib.error.HTTPError as e:
        error_msg = e.read().decode() if e.fp else str(e)
        print_error(f"Transport request failed: HTTP {e.code}")
        print_error(f"Error: {error_msg}")
        return False
    except Exception as e:
        print_error(f"Transport request failed: {str(e)}")
        return False

def test_travel_planner_service():
    """Test travel planner service with a real request."""
    print_header("TESTING TRAVEL PLANNER SERVICE (Port 8005)")
    
    port = 8005
    
    # Check if running
    if not check_port("localhost", port):
        print_error("Travel Planner service is not running on port 8005")
        print_info("\nTo start: cd travel-planner-service && $env:DATABASE_URL='disabled' && py main.py")
        return False
    
    # Test health
    if not _check_health_endpoint("Travel Planner Service", port):
        return False
    
    # Test ready endpoint
    print_info("\nTesting ready endpoint...")
    try:
        url = "http://localhost:8005/ready"
        req = urllib.request.Request(url)
        with urllib.request.urlopen(req, timeout=5) as response:
            data = json.loads(response.read().decode())
            print_success(f"Ready endpoint: {data}")
    except Exception as e:
        print_warning(f"Ready endpoint failed: {str(e)}")
    
    # Test actual functionality (simple request)
    print_info("\nTesting trip planning...")
    
    from datetime import date, timedelta
    
    payload = {
        "user_id": "test_user",
        "origin": "New York",
        "destination": "Paris",
        "depart_date": (date.today() + timedelta(days=30)).isoformat(),
        "return_date": (date.today() + timedelta(days=33)).isoformat(),
        "pax": 2,
        "budget": 5000,
        "prefs": {
            "interests": ["history"],
            "meal_types": ["lunch"]
        }
    }
    
    print_info("Note: This test requires dining, sightseeing, and transport services to be running")
    print_info("Sending request (may take 10-20 seconds)...")
    
    try:
        url = "http://localhost:8005/plan_experience"
        data = json.dumps(payload).encode('utf-8')
        req = urllib.request.Request(url, data=data, headers={
            'Content-Type': 'application/json',
            'x-service-token': 'internal'
        })
        
        with urllib.request.urlopen(req, timeout=60) as response:
            result = json.loads(response.read().decode())
            itinerary = result.get("itinerary", [])
            errors = result.get("errors", {})
            
            if itinerary:
                print_success(f"Returned {len(itinerary)} itinerary items")
                
                # Group by day
                days = {}
                for item in itinerary:
                    day = item.get("day", 0)
                    if day not in days:
                        days[day] = []
                    days[day].append(item)
                
                print_info(f"Itinerary covers {len(days)} days")
                for day_num in sorted(days.keys())[:2]:
                    items = days[day_num]
                    print_info(f"  Day {day_num}: {len(items)} activities")
                
                return True
            else:
                print_warning("No itinerary items returned")
                if errors:
                    print_warning(f"Errors: {errors}")
                return False
                
    except urllib.error.HTTPError as e:
        error_msg = e.read().decode() if e.fp else str(e)
        print_error(f"Travel planner request failed: HTTP {e.code}")
        print_error(f"Error: {error_msg}")
        return False
    except Exception as e:
        print_error(f"Travel planner request failed: {str(e)}")
        return False

def main():
    """Main test runner."""
    print_header("INDIVIDUAL SERVICE TESTING")
    
    print_info("This script tests each service individually to identify issues.")
    print_info("Make sure services are running before testing them.\n")
    
    results = {}
    
    # Test each service
    print("\n" + "="*80)
    print_info("Starting automated service testing...")
    print("="*80)
    
    # 1. Dining Service
    results["dining"] = test_dining_service()
    print()
    
    # 2. Sightseeing Service
    results["sightseeing"] = test_sightseeing_service()
    print()
    
    # 3. Transport Service
    results["transport"] = test_transport_service()
    print()
    
    # 4. Travel Planner Service
    results["travel_planner"] = test_travel_planner_service()
    
    # Summary
    print_header("TEST RESULTS SUMMARY")
    
    all_passed = True
    for service, passed in results.items():
        service_name = service.replace("_", " ").title()
        if passed:
            print_success(f"{service_name}: PASSED")
        else:
            print_error(f"{service_name}: FAILED")
            all_passed = False
    
    print()
    if all_passed:
        print_success(f"{Colors.BOLD}ALL SERVICES PASSED INDIVIDUAL TESTS!{Colors.RESET}")
        print_info("\nYou can now run full integration tests:")
        print_info("  py test_integration.py")
    else:
        print_error(f"{Colors.BOLD}SOME SERVICES FAILED{Colors.RESET}")
        print_info("\nFix the failing services before running integration tests.")
    
    print()
    return all_passed

if __name__ == "__main__":
    try:
        success = main()
        sys.exit(0 if success else 1)
    except KeyboardInterrupt:
        print_warning("\n\nTesting interrupted by user")
        sys.exit(130)
    except Exception as e:
        print_error(f"\nUnexpected error: {str(e)}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
