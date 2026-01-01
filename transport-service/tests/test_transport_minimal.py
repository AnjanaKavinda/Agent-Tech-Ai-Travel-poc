"""
Simple Transport Service Test - Quick Validation

This is a minimal test to verify the transport service is working after LLM fix.
"""

import json
import urllib.request
import urllib.error
from datetime import datetime, timedelta

TRANSPORT_SERVICE_URL = "http://localhost:8010"

def test_minimal_single_city():
    """Test with absolute minimal data to isolate issues."""
    print("\n" + "="*80)
    print("MINIMAL TEST: Single City - Paris (2 days)")
    print("="*80)
    
    start_date = datetime.now() + timedelta(days=10)
    end_date = start_date + timedelta(days=1)
    
    # Ultra-minimal payload
    payload = {
        "user_id": "test_minimal_001",
        "city": "Paris",
        "origin": "Paris",
        "date_range": {
            "start_date": start_date.strftime("%Y-%m-%d"),
            "end_date": end_date.strftime("%Y-%m-%d")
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
                            "id": "eiffel_tower",
                            "name": "Eiffel Tower",
                            "rating": 4.7,
                            "type": "landmark",
                            "coordinates": [48.8584, 2.2945]
                        }
                    ]
                }
            ]
        }
    }
    
    print(f"📅 Dates: {start_date.strftime('%Y-%m-%d')} to {end_date.strftime('%Y-%m-%d')}")
    print(f"🏙️  City: Paris")
    print(f"🎯 Attractions: 1 (Eiffel Tower)")
    
    try:
        json_data = json.dumps(payload).encode('utf-8')
        req = urllib.request.Request(
            f"{TRANSPORT_SERVICE_URL}/plan_from_candidates",
            data=json_data,
            headers={'Content-Type': 'application/json'}
        )
        
        print("\n⏳ Sending request to transport service...")
        print(f"   Timeout: 120 seconds")
        
        with urllib.request.urlopen(req, timeout=120) as response:
            result = json.loads(response.read().decode())
            
            print("\n✅ SUCCESS! Itinerary generated!")
            print("-" * 80)
            
            # Show basic info
            user_id = result.get('user_id')
            raw_day_wise = result.get('raw_day_wise', {})
            
            print(f"User ID: {user_id}")
            print(f"Days generated: {len(raw_day_wise)}")
            
            # Show each day
            if raw_day_wise:
                print("\n📅 Itinerary:")
                for day_key in sorted(raw_day_wise.keys()):
                    day_data = raw_day_wise[day_key]
                    date = day_data.get('date', 'N/A')
                    city = day_data.get('city', 'Unknown')
                    blocks = day_data.get('blocks', [])
                    
                    print(f"\n  {day_key.upper()} ({date}) - {city}")
                    print(f"  Blocks: {len(blocks)}")
                    
                    for i, block in enumerate(blocks, 1):
                        time_slot = block.get('time', 'N/A')
                        block_type = block.get('type', 'activity')
                        
                        if block_type == 'travel':
                            print(f"    {i}. [{time_slot}] 🚆 Travel block")
                        else:
                            experiences = block.get('experiences', [])
                            if experiences:
                                print(f"    {i}. [{time_slot}] 🎯 {len(experiences)} experience(s)")
                                for exp in experiences:
                                    exp_name = exp.get('name', 'Unknown')
                                    print(f"         - {exp_name}")
                            else:
                                desc = block.get('description', 'Activity')
                                print(f"    {i}. [{time_slot}] 📍 {desc}")
            
            # Check for route optimization
            ideal_route = result.get('ideal_route_object', {})
            if ideal_route:
                print(f"\n🗺️  Route optimization data present: Yes")
                regions = ideal_route.get('regions', [])
                print(f"   Regions in route: {len(regions)}")
            else:
                print(f"\n🗺️  Route optimization data present: No")
            
            print("\n" + "="*80)
            print("✅ TEST PASSED - LLM is working!")
            print("="*80)
            return True
            
    except urllib.error.HTTPError as e:
        error_body = e.read().decode() if e.fp else "No error details"
        print(f"\n❌ HTTP Error {e.code}: {e.reason}")
        print(f"Error details: {error_body}")
        
        # Parse error details
        try:
            error_json = json.loads(error_body)
            print(f"\nParsed error:")
            print(json.dumps(error_json, indent=2))
        except:
            pass
        
        print("\n💡 Troubleshooting suggestions:")
        print("   1. Check if GEMINI_API_KEY is set in .env")
        print("   2. Restart the transport service")
        print("   3. Check service logs for detailed errors")
        print("   4. Verify API key has proper permissions")
        
        return False
        
    except urllib.error.URLError as e:
        print(f"\n❌ Connection Error: {str(e)}")
        print("   Transport service may not be running on port 8010")
        return False
        
    except Exception as e:
        print(f"\n❌ Unexpected Error: {str(e)}")
        import traceback
        traceback.print_exc()
        return False


if __name__ == "__main__":
    print("\n" + "="*80)
    print("🔬 TRANSPORT SERVICE - MINIMAL LLM TEST")
    print("="*80)
    print("\nThis test verifies:")
    print("  • LLM integration is working")
    print("  • Service can generate basic itineraries")
    print("  • /plan_from_candidates endpoint is functional")
    
    success = test_minimal_single_city()
    
    if success:
        print("\n🎉 LLM integration is working!")
        print("\n✨ Next steps:")
        print("   • Run full test suite: python test_transport_service.py")
        print("   • Test multi-city scenarios")
        print("   • Implement optimizations (duration, parallel, caching)")
    else:
        print("\n❌ LLM integration still has issues")
        print("   Please check the suggestions above")
    
    exit(0 if success else 1)
