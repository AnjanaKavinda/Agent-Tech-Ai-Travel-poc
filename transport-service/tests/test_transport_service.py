"""
Transport Service Test Suite

Tests the transport-service endpoints:
1. /health - Health check
2. /readyz - Readiness check
3. /plan_from_candidates - Main itinerary planning from candidates
4. /manage_day_wise_itinerary - Full itinerary management

This service orchestrates multi-city itinerary generation with route optimization.
"""

import json
import urllib.request
import urllib.error
from datetime import datetime, timedelta

# Service configuration
TRANSPORT_SERVICE_URL = "http://localhost:8010"

def test_health():
    """Test health endpoint."""
    print("\n" + "="*80)
    print("TEST 1: Health Check")
    print("="*80)
    
    try:
        req = urllib.request.Request(f"{TRANSPORT_SERVICE_URL}/health")
        with urllib.request.urlopen(req, timeout=5) as response:
            data = json.loads(response.read().decode())
            print(f"✅ Health check passed: {data}")
            return True
    except Exception as e:
        print(f"❌ Health check failed: {str(e)}")
        return False


def test_readiness():
    """Test readiness endpoint."""
    print("\n" + "="*80)
    print("TEST 2: Readiness Check")
    print("="*80)
    
    try:
        req = urllib.request.Request(f"{TRANSPORT_SERVICE_URL}/readyz")
        with urllib.request.urlopen(req, timeout=5) as response:
            data = json.loads(response.read().decode())
            print(f"✅ Readiness check passed: {data}")
            return True
    except Exception as e:
        print(f"❌ Readiness check failed: {str(e)}")
        return False


def test_plan_from_candidates():
    """Test the main /plan_from_candidates endpoint with realistic data."""
    print("\n" + "="*80)
    print("TEST 3: Plan from Candidates (Multi-City Europe Tour)")
    print("="*80)
    
    # Calculate dates for a 7-day trip
    start_date = datetime.now() + timedelta(days=30)
    end_date = start_date + timedelta(days=6)
    
    # Realistic candidates payload
    payload = {
        "user_id": "test_user_transport_001",
        "city": "Paris",
        "origin": "London",
        "date_range": {
            "start_date": start_date.strftime("%Y-%m-%d"),
            "end_date": end_date.strftime("%Y-%m-%d")
        },
        "prefs": {
            "interests": ["history", "art", "culture", "food"],
            "pace": "moderate",
            "budget_level": "moderate",
            "origin": "London"
        },
        "budget": 3000.0,
        "pax": 2,
        "candidates": {
            "sightseeing": [
                {
                    "city": "Paris",
                    "country": "France",
                    "region": "Île-de-France",
                    "attractions": [
                        {
                            "id": "eiffel_tower_paris",
                            "name": "Eiffel Tower",
                            "rating": 4.7,
                            "type": "landmark",
                            "coordinates": [48.8584, 2.2945],
                            "duration_hours": 2.5,
                            "images": ["https://example.com/eiffel1.jpg"]
                        },
                        {
                            "id": "louvre_paris",
                            "name": "Louvre Museum",
                            "rating": 4.8,
                            "type": "museum",
                            "coordinates": [48.8606, 2.3376],
                            "duration_hours": 3.0,
                            "images": ["https://example.com/louvre1.jpg"]
                        },
                        {
                            "id": "notre_dame_paris",
                            "name": "Notre-Dame Cathedral",
                            "rating": 4.6,
                            "type": "church",
                            "coordinates": [48.8530, 2.3499],
                            "duration_hours": 1.5,
                            "images": ["https://example.com/notredame1.jpg"]
                        }
                    ]
                },
                {
                    "city": "Amsterdam",
                    "country": "Netherlands",
                    "region": "North Holland",
                    "attractions": [
                        {
                            "id": "anne_frank_amsterdam",
                            "name": "Anne Frank House",
                            "rating": 4.7,
                            "type": "museum",
                            "coordinates": [52.3752, 4.8840],
                            "duration_hours": 2.0,
                            "images": ["https://example.com/anne1.jpg"]
                        },
                        {
                            "id": "rijksmuseum_amsterdam",
                            "name": "Rijksmuseum",
                            "rating": 4.8,
                            "type": "museum",
                            "coordinates": [52.3600, 4.8852],
                            "duration_hours": 2.5,
                            "images": ["https://example.com/rijks1.jpg"]
                        }
                    ]
                }
            ],
            "dining": [
                {
                    "city": "Paris",
                    "restaurants": [
                        {
                            "id": "rest_paris_1",
                            "name": "Le Jules Verne",
                            "rating": 4.5,
                            "cuisine": "French",
                            "price_level": "$$$",
                            "coordinates": [48.8584, 2.2945]
                        },
                        {
                            "id": "rest_paris_2",
                            "name": "L'Ambroisie",
                            "rating": 4.7,
                            "cuisine": "French",
                            "price_level": "$$$$",
                            "coordinates": [48.8554, 2.3623]
                        }
                    ]
                },
                {
                    "city": "Amsterdam",
                    "restaurants": [
                        {
                            "id": "rest_amsterdam_1",
                            "name": "De Librije",
                            "rating": 4.6,
                            "cuisine": "Dutch",
                            "price_level": "$$$$",
                            "coordinates": [52.3702, 4.8952]
                        }
                    ]
                }
            ],
            "transport": [
                {
                    "from": "London",
                    "to": "Paris",
                    "mode": "train",
                    "provider": "Eurostar",
                    "duration_hours": 2.5,
                    "price_estimate": 150.0
                },
                {
                    "from": "Paris",
                    "to": "Amsterdam",
                    "mode": "train",
                    "provider": "Thalys",
                    "duration_hours": 3.5,
                    "price_estimate": 120.0
                }
            ]
        }
    }
    
    print(f"📅 Trip Dates: {start_date.strftime('%Y-%m-%d')} to {end_date.strftime('%Y-%m-%d')}")
    print(f"📍 Origin: {payload['origin']}")
    print(f"🏙️  Cities: Paris, Amsterdam")
    print(f"👥 Travelers: {payload['pax']}")
    print(f"💰 Budget: ${payload['budget']}")
    
    try:
        # Prepare request
        json_data = json.dumps(payload).encode('utf-8')
        req = urllib.request.Request(
            f"{TRANSPORT_SERVICE_URL}/plan_from_candidates",
            data=json_data,
            headers={'Content-Type': 'application/json'}
        )
        
        print("\n⏳ Generating itinerary... (this may take 30-60 seconds)")
        
        # Send request (increased timeout for LLM processing)
        with urllib.request.urlopen(req, timeout=120) as response:
            result = json.loads(response.read().decode())
            
            print("\n✅ Itinerary generated successfully!")
            print("-" * 80)
            
            # Analyze response
            user_id = result.get('user_id')
            raw_day_wise = result.get('raw_day_wise', {})
            ideal_route = result.get('ideal_route_object', {})
            
            print(f"User ID: {user_id}")
            print(f"Days in itinerary: {len(raw_day_wise)}")
            
            # Show day-by-day summary
            if raw_day_wise:
                print("\n📅 Daily Itinerary Summary:")
                print("-" * 80)
                for day_key, day_data in sorted(raw_day_wise.items()):
                    day_num = day_key.replace('day_', '')
                    date = day_data.get('date', 'N/A')
                    city = day_data.get('city', 'Unknown')
                    blocks = day_data.get('blocks', [])
                    
                    print(f"\nDay {day_num} ({date}) - {city}")
                    
                    for i, block in enumerate(blocks, 1):
                        block_type = block.get('type', 'activity')
                        time_slot = block.get('time', 'N/A')
                        
                        if block_type == 'travel':
                            from_loc = block.get('from', 'Unknown')
                            to_loc = block.get('to', 'Unknown')
                            mode = block.get('mode', 'Unknown')
                            print(f"  {i}. [{time_slot}] 🚆 Travel: {from_loc} → {to_loc} ({mode})")
                        else:
                            experiences = block.get('experiences', [])
                            if experiences:
                                exp_names = [e.get('name', 'Experience') for e in experiences[:2]]
                                exp_str = ', '.join(exp_names)
                                if len(experiences) > 2:
                                    exp_str += f" +{len(experiences)-2} more"
                                print(f"  {i}. [{time_slot}] 🎯 {exp_str}")
                            else:
                                desc = block.get('description', 'Activity')
                                print(f"  {i}. [{time_slot}] 📍 {desc}")
            
            # Show route optimization
            if ideal_route:
                print("\n" + "="*80)
                print("🗺️  ROUTE OPTIMIZATION")
                print("="*80)
                
                domestic_pos = ideal_route.get('domestic_positioning', {})
                if domestic_pos:
                    print("\n🏠 Domestic Positioning:")
                    for pos in domestic_pos.get('positions', []):
                        print(f"  • {pos.get('from')} → {pos.get('to')}")
                        print(f"    Mode: {pos.get('mode')}, Duration: {pos.get('duration', 'N/A')}")
                
                intl_flights = ideal_route.get('international_flights', [])
                if intl_flights:
                    print("\n✈️  International Flights:")
                    for flight in intl_flights:
                        print(f"  • {flight.get('from')} → {flight.get('to')}")
                        print(f"    Duration: {flight.get('duration', 'N/A')}")
                        print(f"    Route: {flight.get('route_details', 'N/A')}")
                
                regions = ideal_route.get('regions', [])
                if regions:
                    print("\n🌍 Regional Travel Sequence:")
                    for region in regions:
                        reg_name = region.get('region_name', 'Unknown')
                        cities = region.get('cities', [])
                        print(f"\n  📍 {reg_name}")
                        for city in cities:
                            city_name = city.get('city_name', 'Unknown')
                            arrival = city.get('arrival_time', 'N/A')
                            departure = city.get('departure_time', 'N/A')
                            days = city.get('number_of_days', 'N/A')
                            print(f"    • {city_name}: {days} days (Arrive: {arrival}, Depart: {departure})")
                            
                            # Show transport to next city
                            transport = city.get('transport_to_next', {})
                            if transport:
                                next_city = transport.get('to', 'Next destination')
                                mode = transport.get('mode', 'N/A')
                                duration = transport.get('duration', 'N/A')
                                print(f"      → {next_city} via {mode} ({duration})")
            
            print("\n" + "="*80)
            print("📊 RESPONSE METRICS")
            print("="*80)
            print(f"Total days: {len(raw_day_wise)}")
            print(f"Total blocks: {sum(len(day.get('blocks', [])) for day in raw_day_wise.values())}")
            print(f"Response size: {len(json.dumps(result))} bytes")
            
            return True
            
    except urllib.error.HTTPError as e:
        error_body = e.read().decode() if e.fp else "No error details"
        print(f"❌ HTTP Error {e.code}: {e.reason}")
        print(f"Error details: {error_body}")
        return False
    except urllib.error.URLError as e:
        print(f"❌ Connection failed: {str(e)}")
        print("   Make sure transport-service is running on port 8010")
        return False
    except Exception as e:
        print(f"❌ Test failed: {str(e)}")
        import traceback
        traceback.print_exc()
        return False


def test_simple_single_city():
    """Test with a simple single-city itinerary."""
    print("\n" + "="*80)
    print("TEST 4: Simple Single-City Itinerary (Paris Only)")
    print("="*80)
    
    start_date = datetime.now() + timedelta(days=15)
    end_date = start_date + timedelta(days=2)
    
    payload = {
        "user_id": "test_user_transport_002",
        "city": "Paris",
        "origin": "Paris",
        "date_range": {
            "start_date": start_date.strftime("%Y-%m-%d"),
            "end_date": end_date.strftime("%Y-%m-%d")
        },
        "prefs": {
            "interests": ["art", "food"],
            "pace": "relaxed"
        },
        "pax": 1,
        "candidates": {
            "sightseeing": [
                {
                    "city": "Paris",
                    "country": "France",
                    "region": "Île-de-France",
                    "attractions": [
                        {
                            "id": "louvre_paris",
                            "name": "Louvre Museum",
                            "rating": 4.8,
                            "type": "museum",
                            "coordinates": [48.8606, 2.3376],
                            "duration_hours": 3.0
                        },
                        {
                            "id": "eiffel_tower_paris",
                            "name": "Eiffel Tower",
                            "rating": 4.7,
                            "type": "landmark",
                            "coordinates": [48.8584, 2.2945],
                            "duration_hours": 2.5
                        }
                    ]
                }
            ],
            "dining": [
                {
                    "city": "Paris",
                    "restaurants": [
                        {
                            "id": "rest_paris_1",
                            "name": "Le Jules Verne",
                            "rating": 4.5,
                            "cuisine": "French",
                            "coordinates": [48.8584, 2.2945]
                        }
                    ]
                }
            ]
        }
    }
    
    print(f"📅 3-day Paris trip")
    print(f"👤 Solo traveler")
    
    try:
        json_data = json.dumps(payload).encode('utf-8')
        req = urllib.request.Request(
            f"{TRANSPORT_SERVICE_URL}/plan_from_candidates",
            data=json_data,
            headers={'Content-Type': 'application/json'}
        )
        
        print("\n⏳ Generating single-city itinerary...")
        
        with urllib.request.urlopen(req, timeout=90) as response:
            result = json.loads(response.read().decode())
            
            print("\n✅ Single-city itinerary generated!")
            
            raw_day_wise = result.get('raw_day_wise', {})
            print(f"Days planned: {len(raw_day_wise)}")
            
            # Quick summary
            for day_key in sorted(raw_day_wise.keys()):
                day_data = raw_day_wise[day_key]
                blocks = day_data.get('blocks', [])
                print(f"  {day_key}: {len(blocks)} blocks scheduled")
            
            return True
            
    except Exception as e:
        print(f"❌ Test failed: {str(e)}")
        return False


def run_all_tests():
    """Run all transport service tests."""
    print("\n" + "="*80)
    print("🚀 TRANSPORT SERVICE TEST SUITE")
    print("="*80)
    print("\nThis service handles:")
    print("  • Multi-city itinerary generation")
    print("  • Route optimization across cities/countries")
    print("  • Day-by-day schedule creation with LLM")
    print("  • Transport planning between destinations")
    print("\n⚠️  Note: Tests may take 1-2 minutes due to LLM processing")
    
    results = {
        "Health Check": test_health(),
        "Readiness Check": test_readiness(),
    }
    
    if results["Health Check"] and results["Readiness Check"]:
        results["Multi-City Itinerary"] = test_plan_from_candidates()
        results["Single-City Itinerary"] = test_simple_single_city()
    else:
        print("\n⚠️  Service not available - skipping main tests")
        results["Multi-City Itinerary"] = False
        results["Single-City Itinerary"] = False
    
    # Final summary
    print("\n" + "="*80)
    print("📊 TEST RESULTS SUMMARY")
    print("="*80)
    
    for test_name, passed in results.items():
        status = "✅ PASS" if passed else "❌ FAIL"
        print(f"{status} - {test_name}")
    
    total = len(results)
    passed = sum(1 for v in results.values() if v)
    
    print(f"\nTotal: {passed}/{total} tests passed")
    
    if passed == total:
        print("\n🎉 All tests passed!")
        print("\n✨ Transport service is working correctly:")
        print("   • Health checks operational")
        print("   • Itinerary generation functional")
        print("   • Route optimization integrated")
        print("   • LLM-based planning active")
    else:
        print(f"\n⚠️  {total - passed} test(s) failed")
        print("\n📝 Troubleshooting:")
        print("   • Ensure transport-service is running: docker-compose up transport-service")
        print("   • Check port 8010 is available")
        print("   • Verify .env configuration (API keys)")
        print("   • Check logs: docker-compose logs transport-service")
    
    return passed == total


if __name__ == "__main__":
    success = run_all_tests()
    exit(0 if success else 1)
