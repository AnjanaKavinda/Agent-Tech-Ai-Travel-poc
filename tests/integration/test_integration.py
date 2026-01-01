#!/usr/bin/env python3
"""
Integration Test Script for Travel Planner Service
Tests the integration of travel-planner-service with dining, sightseeing, and transport services.
"""

import asyncio
import json
import sys
from datetime import date, timedelta
from typing import Dict, Any

import httpx

# ==============================================================================
# Configuration
# ==============================================================================
TRAVEL_PLANNER_URL = "http://localhost:8005"
DINING_URL = "http://localhost:8008"
SIGHTSEEING_URL = "http://localhost:8007"
TRANSPORT_URL = "http://localhost:8010"

SERVICE_TOKEN = "internal"
REQUEST_TIMEOUT = 60.0

# Test data
TEST_USER_ID = "test_user_integration_001"
ORIGIN = "New York, NY"
DESTINATION = "Paris, France"
DEPART_DATE = (date.today() + timedelta(days=30)).isoformat()
RETURN_DATE = (date.today() + timedelta(days=35)).isoformat()
PAX = 2
BUDGET = 5000.0

# Multi-city test data
MULTI_DESTINATIONS = ["Paris, France", "Rome, Italy", "Barcelona, Spain"]

# ==============================================================================
# Color output for terminal
# ==============================================================================
class Colors:
    GREEN = '\033[92m'
    RED = '\033[91m'
    YELLOW = '\033[93m'
    BLUE = '\033[94m'
    CYAN = '\033[96m'
    RESET = '\033[0m'
    BOLD = '\033[1m'

def print_header(text: str):
    print(f"\n{Colors.BOLD}{Colors.CYAN}{'=' * 80}{Colors.RESET}")
    print(f"{Colors.BOLD}{Colors.CYAN}{text.center(80)}{Colors.RESET}")
    print(f"{Colors.BOLD}{Colors.CYAN}{'=' * 80}{Colors.RESET}\n")

def print_success(text: str):
    print(f"{Colors.GREEN}✓ {text}{Colors.RESET}")

def print_error(text: str):
    print(f"{Colors.RED}✗ {text}{Colors.RESET}")

def print_warning(text: str):
    print(f"{Colors.YELLOW}⚠ {text}{Colors.RESET}")

def print_info(text: str):
    print(f"{Colors.BLUE}ℹ {text}{Colors.RESET}")

# ==============================================================================
# Health check functions
# ==============================================================================
async def check_service_health(service_name: str, url: str) -> bool:
    """Check if a service is healthy."""
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            response = await client.get(f"{url}/health")
            if response.status_code == 200:
                print_success(f"{service_name} is healthy")
                return True
            else:
                print_error(f"{service_name} returned status {response.status_code}")
                return False
    except httpx.ConnectError:
        print_error(f"{service_name} is not running (connection refused)")
        return False
    except Exception as e:
        print_error(f"{service_name} health check failed: {str(e)}")
        return False

async def check_all_services() -> bool:
    """Check health of all required services."""
    print_header("SERVICE HEALTH CHECKS")
    
    services = [
        ("Travel Planner Service", TRAVEL_PLANNER_URL),
        ("Dining Service", DINING_URL),
        ("Sightseeing Service", SIGHTSEEING_URL),
        ("Transport Service", TRANSPORT_URL),
    ]
    
    all_healthy = True
    for name, url in services:
        healthy = await check_service_health(name, url)
        if not healthy:
            all_healthy = False
    
    return all_healthy

# ==============================================================================
# Test individual services
# ==============================================================================
async def test_dining_service() -> bool:
    """Test dining service directly."""
    print_header("TESTING DINING SERVICE")
    
    payload = {
        "user_id": TEST_USER_ID,
        "city": "Paris",
        "meal_type": "lunch",
        "limit": 5
    }
    
    print_info(f"Requesting restaurants in Paris for lunch...")
    print_info(f"Payload: {json.dumps(payload, indent=2)}")
    
    try:
        async with httpx.AsyncClient(timeout=REQUEST_TIMEOUT) as client:
            response = await client.post(
                f"{DINING_URL}/dining",
                json=payload,
                headers={"x-service-token": SERVICE_TOKEN}
            )
            
            if response.status_code == 200:
                data = response.json()
                restaurants = data.get("restaurants", [])
                print_success(f"Dining service returned {len(restaurants)} restaurants")
                
                if restaurants:
                    print_info(f"Sample restaurant: {restaurants[0].get('name', 'N/A')}")
                    print_info(f"  Rating: {restaurants[0].get('rating', 'N/A')}")
                    print_info(f"  Address: {restaurants[0].get('address', 'N/A')}")
                return True
            else:
                print_error(f"Dining service returned status {response.status_code}")
                print_error(f"Response: {response.text}")
                return False
                
    except Exception as e:
        print_error(f"Dining service test failed: {str(e)}")
        return False

async def test_sightseeing_service() -> bool:
    """Test sightseeing service directly."""
    print_header("TESTING SIGHTSEEING SERVICE")
    
    payload = {
        "user_id": TEST_USER_ID,
        "city": "Paris",
        "interests": ["history", "art", "culture"],
        "limit": 5
    }
    
    print_info(f"Requesting sightseeing experiences in Paris...")
    print_info(f"Payload: {json.dumps(payload, indent=2)}")
    
    try:
        async with httpx.AsyncClient(timeout=REQUEST_TIMEOUT) as client:
            response = await client.post(
                f"{SIGHTSEEING_URL}/sightseeing",
                json=payload,
                headers={"x-service-token": SERVICE_TOKEN}
            )
            
            if response.status_code == 200:
                data = response.json()
                experiences = data.get("experiences", [])
                print_success(f"Sightseeing service returned {len(experiences)} experiences")
                
                if experiences:
                    print_info(f"Sample experience: {experiences[0].get('name', 'N/A')}")
                    print_info(f"  Rating: {experiences[0].get('rating', 'N/A')}")
                    print_info(f"  Tags: {', '.join(experiences[0].get('tags', []))}")
                return True
            else:
                print_error(f"Sightseeing service returned status {response.status_code}")
                print_error(f"Response: {response.text}")
                return False
                
    except Exception as e:
        print_error(f"Sightseeing service test failed: {str(e)}")
        return False

async def test_transport_service() -> bool:
    """Test transport service directly."""
    print_header("TESTING TRANSPORT SERVICE")
    
    # Create sample candidates for transport optimization
    payload = {
        "user_id": TEST_USER_ID,
        "origin": "Paris",
        "day_candidates": {
            "1": [
                {
                    "name": "Eiffel Tower",
                    "address": "Champ de Mars, 5 Avenue Anatole France, 75007 Paris, France",
                    "tags": ["landmark", "sightseeing"]
                },
                {
                    "name": "Louvre Museum",
                    "address": "Rue de Rivoli, 75001 Paris, France",
                    "tags": ["museum", "art"]
                },
                {
                    "name": "Le Jules Verne",
                    "address": "Eiffel Tower, Avenue Gustave Eiffel, 75007 Paris, France",
                    "tags": ["restaurant", "fine_dining"]
                }
            ]
        }
    }
    
    print_info(f"Requesting route optimization for Paris itinerary...")
    print_info(f"Payload: {json.dumps(payload, indent=2)}")
    
    try:
        async with httpx.AsyncClient(timeout=REQUEST_TIMEOUT) as client:
            response = await client.post(
                f"{TRANSPORT_URL}/optimize",
                json=payload,
                headers={"x-service-token": SERVICE_TOKEN}
            )
            
            if response.status_code == 200:
                data = response.json()
                itinerary = data.get("itinerary", [])
                print_success(f"Transport service returned {len(itinerary)} optimized items")
                
                if itinerary:
                    print_info(f"Sample item: {itinerary[0].get('title', 'N/A')}")
                    print_info(f"  Time: {itinerary[0].get('start_time', 'N/A')} - {itinerary[0].get('end_time', 'N/A')}")
                return True
            else:
                print_error(f"Transport service returned status {response.status_code}")
                print_error(f"Response: {response.text}")
                return False
                
    except Exception as e:
        print_error(f"Transport service test failed: {str(e)}")
        return False

# ==============================================================================
# Test travel planner service
# ==============================================================================
async def test_single_city_planning() -> bool:
    """Test single-city trip planning through travel planner."""
    print_header("TESTING SINGLE-CITY TRIP PLANNING")
    
    payload = {
        "user_id": TEST_USER_ID,
        "origin": ORIGIN,
        "destination": DESTINATION,
        "depart_date": DEPART_DATE,
        "return_date": RETURN_DATE,
        "pax": PAX,
        "budget": BUDGET,
        "prefs": {
            "interests": ["history", "art", "food"],
            "meal_types": ["breakfast", "lunch", "dinner"]
        }
    }
    
    print_info(f"Planning trip from {ORIGIN} to {DESTINATION}")
    print_info(f"Dates: {DEPART_DATE} to {RETURN_DATE}")
    print_info(f"Passengers: {PAX}, Budget: ${BUDGET}")
    print_info(f"Payload: {json.dumps(payload, indent=2)}")
    
    try:
        async with httpx.AsyncClient(timeout=REQUEST_TIMEOUT) as client:
            response = await client.post(
                f"{TRAVEL_PLANNER_URL}/plan_experience",
                json=payload,
                headers={"x-service-token": SERVICE_TOKEN}
            )
            
            if response.status_code == 200:
                data = response.json()
                itinerary = data.get("itinerary", [])
                errors = data.get("errors", {})
                
                print_success(f"Travel planner returned {len(itinerary)} itinerary items")
                
                if errors:
                    print_warning(f"Errors encountered: {json.dumps(errors, indent=2)}")
                
                if itinerary:
                    # Group by day
                    days = {}
                    for item in itinerary:
                        day = item.get("day", 0)
                        if day not in days:
                            days[day] = []
                        days[day].append(item)
                    
                    print_info(f"\nItinerary Summary ({len(days)} days):")
                    for day_num in sorted(days.keys()):
                        items = days[day_num]
                        print_info(f"\n  Day {day_num}: {len(items)} activities")
                        for item in items[:3]:  # Show first 3 items per day
                            print_info(f"    - {item.get('start_time', 'N/A')}: {item.get('title', 'N/A')}")
                        if len(items) > 3:
                            print_info(f"    ... and {len(items) - 3} more")
                    
                    # Save full response to file
                    output_file = "test_single_city_response.json"
                    with open(output_file, "w") as f:
                        json.dump(data, f, indent=2)
                    print_success(f"Full response saved to {output_file}")
                    
                return True
            else:
                print_error(f"Travel planner returned status {response.status_code}")
                print_error(f"Response: {response.text}")
                return False
                
    except Exception as e:
        print_error(f"Single-city planning test failed: {str(e)}")
        return False

async def test_multi_city_planning() -> bool:
    """Test multi-city trip planning through travel planner."""
    print_header("TESTING MULTI-CITY TRIP PLANNING")
    
    payload = {
        "user_id": TEST_USER_ID,
        "origin": ORIGIN,
        "destination": MULTI_DESTINATIONS,
        "depart_date": DEPART_DATE,
        "return_date": RETURN_DATE,
        "pax": PAX,
        "budget": BUDGET,
        "prefs": {
            "interests": ["history", "art", "food", "culture"],
            "meal_types": ["lunch", "dinner"]
        }
    }
    
    print_info(f"Planning multi-city trip from {ORIGIN}")
    print_info(f"Destinations: {', '.join(MULTI_DESTINATIONS)}")
    print_info(f"Dates: {DEPART_DATE} to {RETURN_DATE}")
    print_info(f"Passengers: {PAX}, Budget: ${BUDGET}")
    
    try:
        async with httpx.AsyncClient(timeout=REQUEST_TIMEOUT) as client:
            response = await client.post(
                f"{TRAVEL_PLANNER_URL}/plan_experience",
                json=payload,
                headers={"x-service-token": SERVICE_TOKEN}
            )
            
            if response.status_code == 200:
                data = response.json()
                itinerary = data.get("itinerary", [])
                errors = data.get("errors", {})
                
                print_success(f"Travel planner returned {len(itinerary)} itinerary items for multi-city trip")
                
                if errors:
                    print_warning(f"Errors encountered: {json.dumps(errors, indent=2)}")
                
                if itinerary:
                    # Group by day and city
                    days = {}
                    for item in itinerary:
                        day = item.get("day", 0)
                        if day not in days:
                            days[day] = []
                        days[day].append(item)
                    
                    print_info(f"\nMulti-City Itinerary Summary ({len(days)} days):")
                    for day_num in sorted(days.keys()):
                        items = days[day_num]
                        # Try to determine city from location
                        cities = set(item.get("location", "").split(",")[-1].strip() for item in items if item.get("location"))
                        print_info(f"\n  Day {day_num}: {len(items)} activities (Cities: {', '.join(cities) if cities else 'N/A'})")
                        for item in items[:2]:  # Show first 2 items per day
                            print_info(f"    - {item.get('start_time', 'N/A')}: {item.get('title', 'N/A')}")
                        if len(items) > 2:
                            print_info(f"    ... and {len(items) - 2} more")
                    
                    # Save full response to file
                    output_file = "test_multi_city_response.json"
                    with open(output_file, "w") as f:
                        json.dump(data, f, indent=2)
                    print_success(f"Full response saved to {output_file}")
                    
                return True
            else:
                print_error(f"Travel planner returned status {response.status_code}")
                print_error(f"Response: {response.text}")
                return False
                
    except Exception as e:
        print_error(f"Multi-city planning test failed: {str(e)}")
        return False

# ==============================================================================
# Main test runner
# ==============================================================================
async def run_all_tests():
    """Run all integration tests."""
    print_header("TRAVEL PLANNER INTEGRATION TEST SUITE")
    print_info(f"Test User ID: {TEST_USER_ID}")
    print_info(f"Test Date Range: {DEPART_DATE} to {RETURN_DATE}")
    
    results = {}
    
    # 1. Check all services are running
    print_info("\n[1/6] Checking service health...")
    results["health_check"] = await check_all_services()
    
    if not results["health_check"]:
        print_error("\n❌ Some services are not healthy. Please start all services and try again.")
        print_info("\nTo start services, run:")
        print_info("  docker-compose up -d")
        return False
    
    # 2. Test individual services
    print_info("\n[2/6] Testing dining service...")
    results["dining"] = await test_dining_service()
    
    print_info("\n[3/6] Testing sightseeing service...")
    results["sightseeing"] = await test_sightseeing_service()
    
    print_info("\n[4/6] Testing transport service...")
    results["transport"] = await test_transport_service()
    
    # 3. Test travel planner integration
    print_info("\n[5/6] Testing single-city planning...")
    results["single_city"] = await test_single_city_planning()
    
    print_info("\n[6/6] Testing multi-city planning...")
    results["multi_city"] = await test_multi_city_planning()
    
    # Print summary
    print_header("TEST RESULTS SUMMARY")
    
    all_passed = True
    for test_name, passed in results.items():
        if passed:
            print_success(f"{test_name.replace('_', ' ').title()}: PASSED")
        else:
            print_error(f"{test_name.replace('_', ' ').title()}: FAILED")
            all_passed = False
    
    print()
    if all_passed:
        print_success(f"{Colors.BOLD}🎉 ALL TESTS PASSED!{Colors.RESET}")
        return True
    else:
        print_error(f"{Colors.BOLD}❌ SOME TESTS FAILED{Colors.RESET}")
        return False

# ==============================================================================
# Entry point
# ==============================================================================
if __name__ == "__main__":
    try:
        success = asyncio.run(run_all_tests())
        sys.exit(0 if success else 1)
    except KeyboardInterrupt:
        print_warning("\n\nTest interrupted by user")
        sys.exit(130)
    except Exception as e:
        print_error(f"\nUnexpected error: {str(e)}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
